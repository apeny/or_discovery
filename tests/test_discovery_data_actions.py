from unittest.mock import patch

from or_discovery.agent_models import fingerprint
from or_discovery.discovery.actions import OptimalActionSetAnalyzer
from or_discovery.discovery.data import IncompatibleExperiments, PropertyDataExtractor
from or_discovery.experiments.engine import ExperimentEngine
from or_discovery.experiments.storage import ExperimentStore
from tests.helpers import FileTestCase
from tests.optimization_helpers import inventory_spec


class DiscoveryDataActionTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.engine = ExperimentEngine(ExperimentStore(self.root / "runs"))
        self.record = self.engine.run(inventory_spec())
        self.path = self.engine.store.path(self.record.experiment_id)

    def test_extractor_reads_full_tables_and_all_model_metadata(self):
        data = PropertyDataExtractor().from_file(self.path)
        self.assertEqual(sum(len(layer) for layer in data.values.values()), 10)
        self.assertEqual(sum(len(layer) for layer in data.policy.values()), 4)
        self.assertEqual(data.parameters["capacity"], 1)
        self.assertEqual(data.horizon, 2)
        self.assertEqual(data.model_hash, self.record.model_hash)
        self.assertEqual(data.source["record_sha256"], fingerprint(self.path))
        self.assertEqual(data.code_provenance, self.record.code_provenance)
        self.assertTrue(data.source["reachability_verified"])

    def test_extraction_does_not_alias_or_overwrite_saved_record(self):
        before = self.path.read_bytes()
        data = PropertyDataExtractor().from_file(self.path)
        payload = self.record.to_dict()
        payload["objective_values"]["value_function"][0]["value"] = 999
        self.assertAlmostEqual(data.values[0][(0, 0)], 2.95)
        self.assertEqual(self.path.read_bytes(), before)

    def test_default_comparison_requires_equal_model_conditions(self):
        first = PropertyDataExtractor().from_file(self.path)
        other = self.engine.run(inventory_spec(capacity=2))
        second = PropertyDataExtractor().from_file(self.engine.store.path(other.experiment_id))
        with self.assertRaises(IncompatibleExperiments):
            PropertyDataExtractor.check_compatible([first, second])
        PropertyDataExtractor.check_compatible([first, second], varying=("capacity",))

    def test_unapproved_cost_change_is_not_hidden_by_capacity_comparison(self):
        first = PropertyDataExtractor().from_file(self.path)
        other = self.engine.run(inventory_spec(capacity=2, holding_cost=[2, 1]))
        second = PropertyDataExtractor().from_file(self.engine.store.path(other.experiment_id))
        with self.assertRaises(IncompatibleExperiments):
            PropertyDataExtractor.check_compatible([first, second], varying=("capacity",))

    def test_recomputation_uses_all_actions_and_matches_hand_q_values(self):
        data = PropertyDataExtractor().from_file(self.path)
        analysis = OptimalActionSetAnalyzer().analyze(data)
        row = analysis.at(0, (0, 0))
        values = {tuple(entry["action"]): entry["q_value"] for entry in row["q_values"]}
        self.assertAlmostEqual(values[(0, 0)], 4.6)
        self.assertAlmostEqual(values[(0, 1)], 3.95)
        self.assertAlmostEqual(values[(1, 0)], 2.95)
        self.assertEqual(row["optimal_actions"], [[1, 0]])
        self.assertTrue(row["unique_optimal"])
        self.assertAlmostEqual(row["runner_up_gap"], 1)

    def test_all_exact_ties_are_saved_without_changing_lexicographic_policy(self):
        record = self.engine.run(inventory_spec(horizon=1, order_cost=[0, 0], holding_cost=[0, 0], lost_sales_cost=[0, 0], demand=[{"family":"deterministic","value":0}] * 2))
        path = self.engine.store.path(record.experiment_id)
        before = path.read_bytes()
        row = OptimalActionSetAnalyzer().analyze(PropertyDataExtractor().from_file(path)).at(0, (0, 0))
        self.assertEqual(row["optimal_actions"], [[0, 0], [0, 1], [1, 0]])
        self.assertEqual(row["strict_optimal_actions"], row["optimal_actions"])
        self.assertFalse(row["unique_optimal"])
        self.assertEqual(row["runner_up_gap"], 0)
        self.assertIsNone(row["next_distinct_gap"])
        self.assertEqual(record.optimal_policy[0]["action"], [0, 0])
        self.assertEqual(path.read_bytes(), before)

    def test_numerical_ties_are_distinguished_from_exact_minima(self):
        record = self.engine.run(inventory_spec(horizon=1, order_cost=[0, 1e-10], holding_cost=[0, 0], lost_sales_cost=[0, 0], demand=[{"family":"deterministic","value":0}] * 2))
        data = PropertyDataExtractor().from_file(self.engine.store.path(record.experiment_id))
        row = OptimalActionSetAnalyzer().analyze(data).at(0, (0, 0))
        self.assertEqual(len(row["strict_optimal_actions"]), 2)
        self.assertEqual(row["optimal_action_count"], 3)
        self.assertTrue(row["numerical_tie"])
        self.assertAlmostEqual(row["next_distinct_gap"], 1e-10)
        exact = OptimalActionSetAnalyzer(tolerance=0).analyze(data).at(0, (0, 0))
        self.assertEqual(exact["optimal_action_count"], 2)

    def test_source_code_mismatch_blocks_recomputation(self):
        data = PropertyDataExtractor().from_file(self.path)
        import or_discovery.discovery.actions as module
        with patch.object(module, "capture_provenance", return_value={"source_tree_hash":"0" * 64}):
            with self.assertRaises(ValueError):
                OptimalActionSetAnalyzer().analyze(data)

    def test_analysis_resource_limit_is_not_reported_as_success(self):
        data = PropertyDataExtractor().from_file(self.path)
        with self.assertRaises(ValueError):
            OptimalActionSetAnalyzer(max_evaluations=1).analyze(data)

    def test_demand_moments_come_from_effective_pmf(self):
        data = PropertyDataExtractor().from_file(self.path)
        moments = data.demand_moments()
        self.assertEqual(moments[0]["mean"], 0.5)
        self.assertEqual(moments[0]["variance"], 0.25)
        self.assertEqual(moments[0]["uniform_support_length"], "unknown")
