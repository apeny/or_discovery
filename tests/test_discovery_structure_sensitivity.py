import unittest

from discovery_helpers import surface
from or_discovery.discovery.actions import ActionSetAnalysis
from or_discovery.discovery.data import IncompatibleExperiments
from or_discovery.discovery.structure import ThresholdStructureDetector
from or_discovery.discovery.sensitivity import ParameterSensitivityAnalyzer


def action_fixture(choices, *, xs=range(3), ys=(0,)):
    data = surface(lambda x, y: 0, xs=xs, ys=ys)
    tables = {0: {state: {tuple(action): 0. for action in choices(*state)} for state in data.values[0]}}
    return data, ActionSetAnalysis.from_samples(data, tables)


class PolicyStructureTests(unittest.TestCase):
    def test_known_unique_threshold_and_boundary(self):
        data, actions = action_fixture(lambda x, y: [(max(1-x, 0), 0)])
        report = ThresholdStructureDetector().detect(data, actions)
        self.assertEqual(report.status, "holds_on_tested_domain")
        self.assertEqual(report.metadata["threshold_boundaries"][0]["last_observed_order"], [0, 0])
        self.assertEqual(report.metadata["threshold_boundaries"][0]["first_observed_no_order"], [1, 0])
        self.assertEqual(len(report.metadata["policy_regions"]), 2)

    def test_known_nonthreshold_policy_returns_full_action_witness(self):
        data, actions = action_fixture(lambda x, y: [(x % 2, 0)])
        report = ThresholdStructureDetector().detect(data, actions)
        self.assertEqual(report.status, "violated")
        self.assertEqual(report.counterexamples[0]["states"], [[0, 0], [1, 0]])
        self.assertIn("action_values", report.counterexamples[0])

    def test_order_no_order_tie_is_inconclusive(self):
        data, actions = action_fixture(lambda x, y: [(0, 0), (1, 0)])
        report = ThresholdStructureDetector().detect(data, actions)
        self.assertEqual(report.status, "inconclusive")
        self.assertEqual(report.metadata["ambiguous_state_count"], 3)

    def test_all_optimal_selections_and_existence_are_distinct(self):
        data, actions = action_fixture(lambda x, y: [(0, 0), (1, 0)], xs=(0, 1))
        report = ThresholdStructureDetector(mode="own_order").detect(data, actions)
        self.assertEqual(report.status, "violated")
        self.assertTrue(report.metadata["monotone_selection_diagnostics"][0]["exists_on_observed_line"])
        self.assertIn("all", report.mathematical_expression)

    def test_known_cross_substitution_and_complement_signs(self):
        data, actions = action_fixture(lambda x, y: [(0, x)])
        self.assertEqual(ThresholdStructureDetector(mode="cross_substitution").detect(data, actions).status, "holds_on_tested_domain")
        self.assertEqual(ThresholdStructureDetector(mode="cross_complement").detect(data, actions).status, "violated")
        data2, actions2 = action_fixture(lambda x, y: [(0, 2-x)])
        self.assertEqual(ThresholdStructureDetector(mode="cross_complement").detect(data2, actions2).status, "holds_on_tested_domain")

    def test_missing_policy_points_do_not_connect_regions(self):
        data, actions = action_fixture(lambda x, y: [(0, 0)], xs=(0, 2))
        report = ThresholdStructureDetector().detect(data, actions)
        self.assertEqual(len(report.metadata["policy_regions"]), 2)
        self.assertEqual(report.metadata["policy_region_boundaries"], [])

    def test_action_analysis_from_another_source_is_rejected(self):
        data, actions = action_fixture(lambda x, y: [(0, 0)])
        other = surface(lambda x, y: 0)
        with self.assertRaises(ValueError):
            ThresholdStructureDetector().detect(other, actions)

    def test_mutating_action_analysis_is_detected(self):
        data, actions = action_fixture(lambda x, y: [(0, 0)])
        actions.rows[0]["optimal_actions"] = [[999, 999]]
        with self.assertRaises(ValueError):
            ThresholdStructureDetector().detect(data, actions)


class KnownParameterSensitivityTests(unittest.TestCase):
    def test_finite_sample_status_boundary_does_not_claim_interval(self):
        datasets = [surface(lambda x, y, q=q: (q-1)*x, parameters={"capacity": q}) for q in (0, 1, 2, 4)]
        report = ParameterSensitivityAnalyzer(property_type="monotonicity", direction="nondecreasing").analyze(datasets, varying=("Q",))
        self.assertEqual(report.status, "violated")
        domain = report.tested_parameter_domain
        self.assertEqual(domain["sampled_axis_values"]["capacity"], [0, 1, 2, 4])
        self.assertFalse(domain["continuous_extrapolation"])
        self.assertEqual(len(report.metadata["failure_boundaries"]), 1)
        self.assertEqual(report.metadata["failure_boundaries"][0]["sample_values"], [0, 1])
        self.assertEqual(len(report.metadata["per_experiment_results"]), 4)

    def test_unlisted_cost_changes_are_incompatible(self):
        first = surface(lambda x, y: x, parameters={"capacity": 0})
        second = surface(lambda x, y: x, parameters={"capacity": 1, "holding_cost": [1, 0]})
        with self.assertRaises(IncompatibleExperiments):
            ParameterSensitivityAnalyzer().analyze([first, second], varying=("capacity",))

    def test_initial_inventory_and_cost_component_axes_are_explicit(self):
        first = surface(lambda x, y: x*x)
        second = surface(lambda x, y: x*x, parameters={"initial_inventory": [1, 0], "holding_cost": [1, 0]})
        report = ParameterSensitivityAnalyzer(property_type="convexity").analyze([first, second], varying=("initial_inventory.0", "holding_cost.0"))
        self.assertEqual(report.status, "holds_on_tested_domain")
        self.assertIn("holding_cost.0", report.tested_parameter_domain["sampled_axis_values"])

    def test_inconclusive_points_do_not_create_failure_boundary(self):
        datasets = [surface(lambda x, y: -x, parameters={"capacity": 0}),
                    surface(lambda x, y: x, xs=(0,), ys=(0,), parameters={"capacity": 1}),
                    surface(lambda x, y: x, parameters={"capacity": 2})]
        report = ParameterSensitivityAnalyzer(direction="nondecreasing").analyze(datasets, varying=("capacity",))
        self.assertEqual(report.metadata["failure_boundaries"], [])
        self.assertEqual(report.metadata["per_experiment_results"][1]["status"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
