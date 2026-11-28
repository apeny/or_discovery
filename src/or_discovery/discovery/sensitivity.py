"""Compare explicitly varied finite parameter points without continuous extrapolation."""

from collections import defaultdict
import json
from uuid import uuid4

from ..agent_models import clone
from ..optimization.base import canonical
from .data import PropertyDataExtractor, axis_path
from .detectors import MonotonicityDetector, DiscreteConvexityDetector, SubmodularityDetector, SupermodularityDetector
from .reports import PropertyReport, source_reference
from .structure import ThresholdStructureDetector
from .counterexamples import CounterexampleSearch
from .provenance import discovery_provenance


def parameter_value(data, path):
    parts = axis_path(path).split(".")
    if parts[0] in {"demand_mean", "demand_variance", "uniform_support_length"}:
        key = {"demand_mean": "mean", "demand_variance": "variance", "uniform_support_length": "uniform_support_length"}[parts[0]]
        value = data.demand_moments()[int(parts[1])][key]
    else:
        value = data.configuration[parts[0]]
        if len(parts) == 2:
            value = value[int(parts[1])]
    if value == "unknown":
        raise ValueError("An unknown parameter cannot be treated as a tested numerical coordinate.")
    return clone(value)


def make_detector(property_type, **options):
    classes = {"monotonicity": MonotonicityDetector, "convexity": DiscreteConvexityDetector,
               "discrete_convexity": DiscreteConvexityDetector, "submodularity": SubmodularityDetector,
               "supermodularity": SupermodularityDetector, "threshold": ThresholdStructureDetector,
               "threshold_structure": ThresholdStructureDetector}
    if property_type not in classes:
        raise ValueError("Unknown numerical property type.")
    return classes[property_type](**options)


class ParameterSensitivityAnalyzer:
    def __init__(self, *, property_type="monotonicity", **detector_options):
        self.property_type = property_type
        self.detector_options = detector_options
        make_detector(property_type, **detector_options)

    def analyze(self, datasets, *, varying):
        datasets = list(datasets)
        axes = tuple(dict.fromkeys(axis_path(path) for path in varying))
        if not axes or len(axes) > 12:
            raise ValueError("Select 1..12 explicit comparison axes.")
        if len({d.experiment_id for d in datasets}) != len(datasets):
            raise ValueError("The same experiment is not multiple independent parameter points.")
        compatibility = PropertyDataExtractor.check_compatible(datasets, varying=axes)
        reports = [make_detector(self.property_type, **self.detector_options).detect(data) for data in datasets]
        coordinates = [{axis: parameter_value(data, axis) for axis in axes} for data in datasets]
        results = [{"experiment_id": data.experiment_id, "property_id": report.property_id, "status": report.status,
                    "coordinates": point, "checked_stencils": len(report.difference_values),
                    "tested_state_count": report.tested_state_count, "tested_periods": report.tested_periods,
                    "coverage": report.coverage} for data, report, point in zip(datasets, reports, coordinates)]
        boundaries = []
        for axis in axes:
            groups = defaultdict(list)
            for result in results:
                fixed = {key: value for key, value in result["coordinates"].items() if key != axis}
                groups[canonical(fixed)].append(result)
            for fixed, group in sorted(groups.items()):
                by_value = defaultdict(list)
                for result in group:
                    by_value[canonical(result["coordinates"][axis])].append(result)
                if any(not isinstance(values[0]["coordinates"][axis], (int, float)) for values in by_value.values()):
                    continue  # Distributions/vectors have no scalar ordered failure boundary.
                def sort_key(key):
                    value = by_value[key][0]["coordinates"][axis]
                    return (0, value) if isinstance(value, (int, float)) else (1, canonical(value))
                ordered = [by_value[key] for key in sorted(by_value, key=sort_key)]
                for lower, upper in zip(ordered, ordered[1:]):
                    lower_status = {r["status"] for r in lower}
                    upper_status = {r["status"] for r in upper}
                    if len(lower_status) == len(upper_status) == 1 and lower_status | upper_status == {"holds_on_tested_domain", "violated"}:
                        boundaries.append({"axis": axis, "fixed_sampled_coordinates": json.loads(fixed),
                            "sample_values": [lower[0]["coordinates"][axis], upper[0]["coordinates"][axis]],
                            "sample_statuses": [lower[0]["status"], upper[0]["status"]],
                            "experiment_ids": [[r["experiment_id"] for r in side] for side in (lower, upper)],
                            "interpretation": "adjacent tested parameter points only; no transition location or untested interval is inferred"})
        sources = [source_reference(data) for data in datasets]
        differences = [clone(row) for report in reports for row in report.difference_values]
        status = "violated" if any(r.status == "violated" for r in reports) else (
            "inconclusive" if any(r.status == "inconclusive" for r in reports) else "holds_on_tested_domain")
        sampled = {}
        for axis in axes:
            unique = {canonical(point[axis]): point[axis] for point in coordinates}
            sampled[axis] = sorted(unique.values(), key=lambda value: (0, value) if isinstance(value, (int, float)) else (1, canonical(value)))
        report = PropertyReport(str(uuid4()), "parameter_sensitivity", reports[0].mathematical_expression,
            datasets[0].model_id, [data.model_hash for data in datasets], sources,
            {"kind": "finite_samples_only", "points": sources, "varying_axes": list(axes), "sampled_axis_values": sampled,
             "continuous_extrapolation": False, "compatibility": compatibility},
            sum(r.tested_state_count for r in reports), sorted({p for r in reports for p in r.tested_periods}),
            differences, reports[0].tolerance, status, [],
            ["Only the listed finite parameter points were tested. Min/max values are not an established continuous range.",
             "Different capacities, horizons and initial inventories may yield different reachable stencil domains; status comparisons retain per-experiment coverage.",
             "Failure boundaries compare adjacent tested coordinates with other explicitly varied coordinates held fixed.",
             "Derived demand moment comparisons preserve family and unvaried saved float moments exactly; they do not certify exact rational moment equality.",
             "Categorical distributions and vector axes have no invented scalar ordering or failure boundary; use scalar components for ordered comparisons."],
            {"experiment_count": len(datasets), "checked_stencils": len(differences)},
            {"project_id": datasets[0].source["project_id"], "underlying_property": self.property_type,
             "detector_options": clone(self.detector_options), "per_experiment_results": results,
             "failure_boundaries": boundaries, "discovery_provenance": discovery_provenance()})
        payload = report.to_dict()
        payload["counterexamples"] = CounterexampleSearch().find(report, limit=20)
        return PropertyReport.from_dict(payload)
