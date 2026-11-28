import math

from discovery_helpers import surface
from or_discovery.discovery.actions import OptimalActionSetAnalyzer
from or_discovery.discovery.data import IncompatibleExperiments, PropertyDataExtractor, axis_path
from or_discovery.discovery.detectors import DiscreteConvexityDetector, MonotonicityDetector, SubmodularityDetector
from or_discovery.discovery.reports import PropertyReport
from or_discovery.discovery.sensitivity import ParameterSensitivityAnalyzer
from or_discovery.discovery.structure import ThresholdStructureDetector
from or_discovery.experiments.engine import ExperimentEngine
from or_discovery.experiments.storage import ExperimentStore
from tests.helpers import FileTestCase
from tests.optimization_helpers import inventory_spec


class DiscoverySafetyTests(FileTestCase):
    def data(self, **changes):
        engine = ExperimentEngine(ExperimentStore(self.root / "numeric"))
        record = engine.run(inventory_spec(**changes))
        return PropertyDataExtractor().from_file(engine.store.path(record.experiment_id))

    def test_provenance_mutation_invalidates_observation_snapshot(self):
        data = surface(lambda x, y: x+y)
        data.code_provenance["source_tree_hash"] = "0"*64
        with self.assertRaises(ValueError):
            MonotonicityDetector().detect(data)

    def test_false_holds_status_cannot_hide_violating_rows(self):
        payload = MonotonicityDetector().detect(surface(lambda x, y: x+y)).to_dict()
        payload["status"] = "holds_on_tested_domain"
        with self.assertRaises(ValueError):
            PropertyReport.from_dict(payload)

    def test_tested_state_count_cannot_inflate_coverage(self):
        payload = SubmodularityDetector().detect(surface(lambda x, y: -x*y)).to_dict()
        payload["tested_state_count"] = 100000
        with self.assertRaises(ValueError):
            PropertyReport.from_dict(payload)

    def test_mean_and_variance_axes_preserve_other_conditions(self):
        first = self.data(demand=[{"family": "binomial", "n": 1, "p": .25}, {"family": "deterministic", "value": 0}])
        second = self.data(demand=[{"family": "binomial", "n": 1, "p": .5}, {"family": "deterministic", "value": 0}])
        with self.assertRaises(IncompatibleExperiments):
            PropertyDataExtractor.check_compatible([first, second], varying=("demand_mean.0",))
        report = ParameterSensitivityAnalyzer(property_type="convexity").analyze([first, second], varying=("demand_mean.0", "demand_variance.0"))
        self.assertEqual(report.tested_parameter_domain["sampled_axis_values"]["demand_mean.0"], [.25, .5])
        self.assertEqual(report.tested_parameter_domain["sampled_axis_values"]["demand_variance.0"], [.1875, .25])

    def test_uniform_width_change_preserves_mean_and_records_variance(self):
        first = self.data(demand=[{"family": "uniform", "low": 1, "high": 1}, {"family": "deterministic", "value": 0}])
        second = self.data(demand=[{"family": "uniform", "low": 0, "high": 2}, {"family": "deterministic", "value": 0}])
        report = ParameterSensitivityAnalyzer().analyze([first, second], varying=("uniform_support_length.0",))
        self.assertEqual(report.tested_parameter_domain["sampled_axis_values"]["uniform_support_length.0"], [1, 3])
        self.assertAlmostEqual(second.demand_moments()[0]["variance"], 2/3)

    def test_uniform_width_is_not_assigned_to_binomial_distribution(self):
        data = self.data()
        with self.assertRaises(IncompatibleExperiments):
            ParameterSensitivityAnalyzer().analyze([data], varying=("uniform_support_length.0",))

    def test_categorical_moments_do_not_identify_a_distribution(self):
        data = self.data(demand=[{"family": "categorical", "pmf": [[0, .5], [2, .5]]}, {"family": "deterministic", "value": 0}])
        with self.assertRaises(IncompatibleExperiments):
            PropertyDataExtractor.check_compatible([data], varying=("demand_mean.0", "demand_variance.0"))
        self.assertEqual(PropertyDataExtractor.check_compatible([data], varying=("demand.0",))["varying"], ["demand.0"])

    def test_horizon_and_initial_stock_changes_require_explicit_axes(self):
        first = self.data()
        second = self.data(horizon=3, initial_inventory=[1, 0])
        with self.assertRaises(IncompatibleExperiments):
            PropertyDataExtractor.check_compatible([first, second], varying=("horizon",))
        report = ParameterSensitivityAnalyzer().analyze([first, second], varying=("T", "initial_inventory.0"))
        self.assertEqual(report.tested_parameter_domain["sampled_axis_values"]["horizon"], [2, 3])

    def test_distributions_have_no_artificial_ordered_failure_boundary(self):
        first = self.data(demand=[{"family": "deterministic", "value": 0}, {"family": "deterministic", "value": 0}])
        second = self.data(demand=[{"family": "deterministic", "value": 2}, {"family": "deterministic", "value": 0}])
        report = ParameterSensitivityAnalyzer().analyze([first, second], varying=("demand.0",))
        self.assertEqual(report.metadata["failure_boundaries"], [])

    def test_only_actual_nonterminal_states_have_action_sets(self):
        data = self.data()
        analysis = OptimalActionSetAnalyzer().analyze(data)
        self.assertEqual({r["period"] for r in analysis.rows}, {0, 1})
        terminal = ThresholdStructureDetector(periods=(2,)).detect(data, analysis)
        self.assertEqual(terminal.status, "inconclusive")
        self.assertEqual(terminal.tested_state_count, 0)

    def test_policy_and_action_set_tolerances_cannot_diverge(self):
        data = self.data()
        analysis = OptimalActionSetAnalyzer().analyze(data)
        with self.assertRaises(ValueError):
            ThresholdStructureDetector(tolerance=0).detect(data, analysis)

    def test_default_discovery_does_not_pass_from_terminal_zero_table_alone(self):
        data = self.data()
        report = DiscreteConvexityDetector().detect(data)
        self.assertEqual(report.status, "inconclusive")
        self.assertEqual(report.coverage["requested_periods"], [0, 1])
        self.assertEqual(report.coverage["terminal_checked_stencils"], 0)
        terminal = DiscreteConvexityDetector(periods=(2,)).detect(data)
        self.assertEqual(terminal.status, "holds_on_tested_domain")
        self.assertEqual(terminal.coverage["decision_checked_stencils"], 0)
        self.assertEqual(terminal.coverage["terminal_checked_stencils"], 1)

    def test_single_decision_state_is_inconclusive_even_with_large_terminal_grid(self):
        data = self.data(horizon=1, capacity=2)
        self.assertEqual(MonotonicityDetector().detect(data).status, "inconclusive")

    def test_invalid_axes_and_nonfinite_values_are_rejected(self):
        for axis in ("capacity.0", "horizon.1", "demand_mean.2", None):
            with self.assertRaises(ValueError):
                axis_path(axis)
        for value in (math.nan, math.inf):
            with self.assertRaises(ValueError):
                surface(lambda x, y: value)
        with self.assertRaises(ValueError):
            MonotonicityDetector(tolerance=.1)


if __name__ == "__main__":
    import unittest
    unittest.main()
