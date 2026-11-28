import unittest

from discovery_helpers import surface
from or_discovery.discovery.data import PropertyData
from or_discovery.discovery.detectors import (
    MonotonicityDetector, DiscreteConvexityDetector,
    SubmodularityDetector, SupermodularityDetector,
)
from or_discovery.discovery.counterexamples import CounterexampleSearch
from or_discovery.discovery.reports import PropertyReport


class KnownFunctionDetectorTests(unittest.TestCase):
    def test_known_increasing_and_decreasing_functions(self):
        for axis in (0, 1):
            report = MonotonicityDetector(axis=axis, direction="nondecreasing").detect(surface(lambda x, y: 2*x+3*y))
            self.assertEqual(report.status, "holds_on_tested_domain")
            self.assertEqual(report.tested_state_count, 9)
            self.assertTrue(all(row["difference"] > 0 for row in report.difference_values))
        self.assertEqual(MonotonicityDetector().detect(surface(lambda x, y: -x-y)).status, "holds_on_tested_domain")

    def test_nonmonotone_function_has_minimal_actual_counterexample(self):
        data = surface(lambda x, y: (0, 2, 1)[x], ys=range(1))
        report = MonotonicityDetector(direction="nondecreasing").detect(data)
        self.assertEqual(report.status, "violated")
        witness = CounterexampleSearch().find(report)[0]
        self.assertEqual(witness["state"], [1, 0])
        self.assertEqual(witness["states"], [[1, 0], [2, 0]])
        self.assertEqual(witness["difference"], -1)
        self.assertEqual(witness["experiment_id"], data.experiment_id)
        self.assertEqual(witness["model_hash"], data.model_hash)
        self.assertIn("demand_distribution", witness)
        self.assertIn("inequality", witness)

    def test_coordinate_convex_quadratic_has_second_difference_two(self):
        for axis in (0, 1):
            report = DiscreteConvexityDetector(axis=axis).detect(surface(lambda x, y: x*x+y*y))
            self.assertEqual(report.status, "holds_on_tested_domain")
            self.assertEqual([row["difference"] for row in report.difference_values], [2., 2., 2.])

    def test_negative_quadratic_violates_convexity(self):
        report = DiscreteConvexityDetector().detect(surface(lambda x, y: -x*x))
        self.assertEqual(report.status, "violated")
        self.assertEqual(report.counterexamples[0]["difference"], -2)

    def test_product_cross_differences_have_known_sub_super_signs(self):
        positive = surface(lambda x, y: x*y)
        negative = surface(lambda x, y: -x*y)
        self.assertEqual(SubmodularityDetector().detect(negative).status, "holds_on_tested_domain")
        self.assertEqual(SupermodularityDetector().detect(positive).status, "holds_on_tested_domain")
        self.assertEqual(SubmodularityDetector().detect(positive).status, "violated")
        self.assertEqual(SupermodularityDetector().detect(negative).status, "violated")
        self.assertEqual([r["difference"] for r in SupermodularityDetector().detect(positive).difference_values], [1., 1., 1., 1.])

    def test_missing_unit_points_are_never_interpolated(self):
        data = surface(lambda x, y: x*x, xs=(0, 2), ys=(0,))
        convexity = DiscreteConvexityDetector().detect(data)
        self.assertEqual(convexity.status, "inconclusive")
        self.assertEqual(convexity.tested_state_count, 0)
        self.assertEqual(convexity.coverage["missing_stencils"], 1)
        monotonicity = MonotonicityDetector(direction="nondecreasing").detect(data)
        self.assertEqual(monotonicity.status, "holds_on_tested_domain")
        self.assertEqual(monotonicity.difference_values[0]["step"], 2)
        square = PropertyData.from_samples({0: {(0, 0): 0, (1, 0): 1, (0, 1): 1}})
        self.assertEqual(SubmodularityDetector().detect(square).status, "inconclusive")

    def test_float_tolerance_changes_only_numerical_inequality(self):
        data = surface(lambda x, y: -x*1e-10, xs=(0, 1), ys=(0,))
        self.assertEqual(MonotonicityDetector(direction="nondecreasing").detect(data).status, "holds_on_tested_domain")
        self.assertEqual(MonotonicityDetector(direction="nondecreasing", tolerance=0).detect(data).status, "violated")

    def test_empty_requested_period_and_single_point_are_inconclusive(self):
        data = surface(lambda x, y: x, xs=(0,), ys=(0,))
        self.assertEqual(MonotonicityDetector().detect(data).status, "inconclusive")
        with self.assertRaises(ValueError):
            MonotonicityDetector(periods=(5,)).detect(data)

    def test_report_round_trip_and_no_formal_promotion(self):
        report = SubmodularityDetector().detect(surface(lambda x, y: -x*y))
        payload = report.to_dict()
        self.assertEqual(PropertyReport.from_dict(payload).to_dict(), payload)
        self.assertFalse(payload["formal_verification"])
        self.assertEqual(payload["evidence_level"], "experimentally_observed")
        payload["formal_verification"] = True
        with self.assertRaises(ValueError):
            PropertyReport.from_dict(payload)

    def test_counterexample_shrinking_uses_only_checked_witnesses(self):
        data = surface(lambda x, y: -x*x, xs=range(5), ys=range(2))
        report = DiscreteConvexityDetector().detect(data)
        witness = CounterexampleSearch().shrink([report])
        self.assertEqual(witness["state"], [0, 0])
        self.assertIn("checked", witness["minimality_scope"])
        self.assertEqual(witness["states"], [[0, 0], [1, 0], [2, 0]])

    def test_resource_limit_is_not_a_partial_success(self):
        with self.assertRaises(ValueError):
            MonotonicityDetector(max_checks=1).detect(surface(lambda x, y: x+y))

    def test_mutated_extracted_surface_is_rejected(self):
        data = surface(lambda x, y: x+y)
        data.values[0][(0, 0)] = 999
        with self.assertRaises(ValueError):
            SubmodularityDetector().detect(data)


if __name__ == "__main__":
    unittest.main()
