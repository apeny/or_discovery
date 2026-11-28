import csv
import json
from unittest.mock import patch
from uuid import uuid4

from or_discovery.experiments.engine import ExperimentEngine, ReproductionMismatch
from or_discovery.experiments.models import ExperimentRecord, calculate_result_hash
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.models import ResearchProject
from or_discovery.optimization.base import digest
from tests.helpers import FileTestCase
from tests.optimization_helpers import inventory_spec


class ExperimentRecordTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.store = ExperimentStore(self.root / "experiments")
        self.engine = ExperimentEngine(self.store)
        self.project = ResearchProject("numerical research")

    def run_case(self, **kwargs):
        return self.engine.run(inventory_spec(), project=self.project, **kwargs)

    def test_required_fields_and_full_configuration_are_saved(self):
        record = self.run_case()
        payload = record.to_dict()
        required = {"experiment_id", "model_id", "model_version", "parameter_set", "demand_distribution", "horizon", "state_space", "action_space", "solver_config", "objective_values", "optimal_policy", "model_hash", "code_revision", "random_seed", "numerical_tolerance", "created_at"}
        self.assertTrue(required.issubset(payload))
        self.assertAlmostEqual(record.objective_values["initial_expected_cost"], 2.95)
        self.assertEqual(record.project_id, self.project.id)
        self.assertFalse(payload["formal_verification"])

    def test_persisted_record_reopens_with_all_values_and_policies(self):
        record = self.run_case()
        loaded = ExperimentStore(self.store.root).load(record.experiment_id)
        self.assertEqual(loaded.to_dict(), record.to_dict())
        self.assertEqual(len(loaded.objective_values["value_function"]), 10)
        self.assertTrue(loaded.optimal_policy)

    def test_existing_experiment_is_not_overwritten_or_solved_again(self):
        record = self.run_case()
        before = self.store.path(record.experiment_id).read_bytes()
        with patch("or_discovery.experiments.engine.FiniteHorizonDP.solve", side_effect=AssertionError("must check collision first")):
            with self.assertRaises(FileExistsError):
                self.run_case(experiment_id=record.experiment_id)
        self.assertEqual(self.store.path(record.experiment_id).read_bytes(), before)

    def test_reproduction_recomputes_and_saves_an_independent_record(self):
        record = self.run_case(random_seed=7)
        replay = self.engine.reproduce(record.experiment_id)
        self.assertTrue(replay["matches"])
        self.assertNotEqual(replay["experiment_id"], record.experiment_id)
        repeated = self.store.load(replay["experiment_id"])
        self.assertEqual(repeated.reproduction_of, record.experiment_id)
        self.assertEqual(repeated.optimal_policy, record.optimal_policy)
        self.assertEqual(repeated.model_hash, record.model_hash)

    def test_code_changes_require_explicit_reproduction_override(self):
        record = self.run_case()
        import or_discovery.experiments.engine as engine_module
        current = engine_module.capture_provenance()
        first = next(iter(current["source_files"]))
        current["source_files"][first] = "0" * 64
        current["source_tree_hash"] = digest(current["source_files"])
        with patch.object(engine_module, "capture_provenance", return_value=current):
            with self.assertRaises(ReproductionMismatch):
                self.engine.reproduce(record.experiment_id)

    def test_model_hash_matches_across_experiment_ids_and_restart(self):
        first = self.run_case()
        second = ExperimentEngine(ExperimentStore(self.store.root)).run(inventory_spec(), project=self.project)
        self.assertNotEqual(first.experiment_id, second.experiment_id)
        self.assertEqual(first.model_hash, second.model_hash)
        self.assertEqual(first.result_hash, second.result_hash)

    def test_record_rejects_corrupt_model_hash_and_nonfinite_results(self):
        record = self.run_case()
        for changes in ({"model_hash": "0" * 64}, {"formal_verification": True}):
            payload = record.to_dict()
            payload.update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                ExperimentRecord.from_dict(payload)
        payload = record.to_dict()
        payload["objective_values"]["initial_expected_cost"] = float("nan")
        with self.assertRaises(ValueError):
            ExperimentRecord.from_dict(payload)

    def test_infeasible_policy_is_rejected_even_after_rehashing(self):
        payload = self.run_case().to_dict()
        payload["optimal_policy"][0]["action"] = [2, 2]
        payload["result_hash"] = calculate_result_hash(payload)
        with self.assertRaises(ValueError):
            ExperimentRecord.from_dict(payload)

    def test_csv_and_json_export_full_tables(self):
        record = self.run_case()
        exported = self.engine.export(record.experiment_id, self.root / "export")
        folder = exported["output"]
        from pathlib import Path
        folder = Path(folder)
        self.assertEqual(json.loads((folder / "record.json").read_text(encoding="utf-8")), record.to_dict())
        with (folder / "values.csv").open(encoding="utf-8-sig", newline="") as source:
            rows = list(csv.DictReader(source))
        self.assertEqual(len(rows), 10)
        self.assertTrue(any(row["period"] == "2" for row in rows))
        with (folder / "policy.csv").open(encoding="utf-8-sig", newline="") as source:
            self.assertEqual(len(list(csv.DictReader(source))), len(record.optimal_policy))

    def test_export_collision_preserves_existing_files(self):
        record = self.run_case()
        folder = self.root / "existing"
        folder.mkdir()
        sentinel = folder / "sentinel.txt"
        sentinel.write_text("preserve", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            self.engine.export(record.experiment_id, folder)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "preserve")

    def test_missing_git_revision_and_unused_random_seed_are_not_fabricated(self):
        with patch("or_discovery.experiments.provenance.read_git_revision", return_value=("unknown", "unknown")):
            record = self.run_case()
        self.assertEqual(record.code_revision, "unknown")
        self.assertIsNone(record.random_seed)
        self.assertFalse(record.solver_config["random_sampling"])
        self.assertTrue(record.code_provenance["source_files"])
        self.assertEqual(record.code_provenance["source_tree_hash"], digest(record.code_provenance["source_files"]))

    def test_project_filter_and_expected_project_guard(self):
        record = self.run_case()
        other = ResearchProject("other")
        self.engine.run(inventory_spec(), project=other)
        self.assertEqual([r.experiment_id for r in self.store.list(project_id=self.project.id)], [record.experiment_id])
        with self.assertRaises(ValueError):
            self.store.load(record.experiment_id, project_id=other.id)

    def test_input_configuration_is_detached_and_reproduction_needs_no_input_file(self):
        spec = inventory_spec()
        record = self.engine.run(spec)
        spec["order_cost"][0] = 999
        spec["demand"][0]["p"] = 0.9
        self.assertEqual(record.configuration["order_cost"][0], 0.1)
        self.assertTrue(self.engine.reproduce(record.experiment_id)["matches"])

    def test_categorical_input_and_effective_probabilities_survive_reproduction(self):
        spec = inventory_spec(demand=[{"family": "categorical", "pmf": [[2, 0.7], [0, 0.1], [1, 0.2]]}, {"family": "uniform", "low": 0, "high": 2}])
        record = self.engine.run(spec)
        self.assertTrue(self.engine.reproduce(record.experiment_id)["matches"])

    def test_completed_record_cannot_claim_violated_solver_limits(self):
        payload = self.run_case().to_dict()
        payload["solver_config"]["max_horizon"] = 1
        payload["result_hash"] = calculate_result_hash(payload)
        with self.assertRaises(ValueError):
            ExperimentRecord.from_dict(payload)
