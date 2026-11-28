"""Actual-point first, second and cross differences with explicit finite coverage."""

from collections import defaultdict
import math

from ..optimization.base import number
from .reports import build_report


def observed_lines(layer, axis):
    lines = defaultdict(list)
    for state in layer:
        lines[state[1-axis]].append(state)
    return [sorted(line, key=lambda s: s[axis]) for _, line in sorted(lines.items())]


class _Detector:
    def __init__(self, *, axis=0, tolerance=None, periods=None, max_checks=100000):
        if type(axis) is not int or axis not in (0, 1):
            raise ValueError("Inventory axis must be 0 or 1.")
        self.axis = axis
        self.tolerance = None if tolerance is None else number(tolerance, "tolerance", 0)
        if self.tolerance is not None and self.tolerance > 0.01:
            raise ValueError("Tolerance must be <=0.01.")
        self.periods = None if periods is None else tuple(sorted(set(periods)))
        if self.periods is not None and (not self.periods or any(type(p) is not int or p < 0 for p in self.periods)):
            raise ValueError("Select explicit nonnegative integer periods.")
        if type(max_checks) is not int or not 1 <= max_checks <= 1000000:
            raise ValueError("Stencil work limit must be in [1,1000000].")
        self.max_checks = max_checks

    def _prepare(self, data):
        data.assert_intact()
        periods = sorted(p for p in data.values if p < data.horizon) if self.periods is None else list(self.periods)
        if set(periods) - set(data.values):
            raise ValueError("Requested period was not observed.")
        return periods, data.numerical_tolerance if self.tolerance is None else self.tolerance

    def _append(self, rows, row):
        if len(rows) >= self.max_checks:
            raise ValueError("Stencil work limit exceeded; no partial success is reported.")
        rows.append(row)


def difference_row(data, period, states, coefficients, tolerance, inequality, *, step=1):
    values = [data.values[period][state] for state in states]
    difference = number(math.fsum(coefficient * value for coefficient, value in zip(coefficients, values)), "difference")
    violated = difference > tolerance if inequality == "<= tolerance" else difference < -tolerance
    return {"experiment_id": data.experiment_id, "period": period, "states": [list(s) for s in states],
            "values": values, "coefficients": list(coefficients), "difference": difference, "step": step,
            "inequality": f"difference {inequality}", "status": "violated" if violated else "holds_on_tested_domain",
            "violation_margin": max(0., difference-tolerance if inequality == "<= tolerance" else -difference-tolerance)}


def _coverage(data, periods, rows, missing):
    return {"requested_periods": periods, "available_state_count": sum(len(data.values[p]) for p in periods),
            "checked_stencils": len(rows), "missing_stencils": len(missing), "missing_stencil_examples": missing[:20],
            "decision_checked_stencils": sum(row["period"] < data.horizon for row in rows),
            "terminal_checked_stencils": sum(row["period"] == data.horizon for row in rows),
            "terminal_policy": "terminal values are extracted in full but excluded from default discovery; select the terminal period explicitly to test them",
            "periods_without_checks": [p for p in periods if not any(row["period"] == p for row in rows)],
            "domain": "observed points participating in the listed comparisons; incomplete bounding boxes are not complete domains"}


class MonotonicityDetector(_Detector):
    def __init__(self, *, direction="nonincreasing", **kwargs):
        super().__init__(**kwargs)
        if direction not in {"nonincreasing", "nondecreasing"}:
            raise ValueError("Choose nonincreasing or nondecreasing.")
        self.direction = direction

    def detect(self, data):
        periods, tolerance = self._prepare(data)
        rows = []
        inequality = "<= tolerance" if self.direction == "nonincreasing" else ">= -tolerance"
        for period in periods:
            for line in observed_lines(data.values[period], self.axis):
                for left, right in zip(line, line[1:]):
                    self._append(rows, difference_row(data, period, [left, right], [-1, 1], tolerance, inequality, step=right[self.axis]-left[self.axis]))
        return build_report(data, "monotonicity", f"V_t(x+k e_{self.axis+1}) - V_t(x) {inequality}; k is the observed positive step",
            rows, _coverage(data, periods, rows, []), tolerance, metadata={"axis": self.axis, "direction": self.direction},
            limitations=["Adjacent observed coordinates are compared. A step greater than one is not a unit first difference."])


class DiscreteConvexityDetector(_Detector):
    def detect(self, data):
        periods, tolerance = self._prepare(data)
        rows, missing = [], []
        for period in periods:
            layer = data.values[period]
            maximum = max(s[self.axis] for s in layer)
            for state in sorted(layer):
                if state[self.axis] + 2 > maximum:
                    continue
                states = [tuple(s + k if i == self.axis else s for i, s in enumerate(state)) for k in (0, 1, 2)]
                absent = [list(s) for s in states if s not in layer]
                if absent:
                    missing.append({"period": period, "anchor": list(state), "absent": absent})
                    continue
                self._append(rows, difference_row(data, period, states, [1, -2, 1], tolerance, ">= -tolerance"))
        return build_report(data, "discrete_convexity", f"V_t(x+2 e_{self.axis+1}) - 2 V_t(x+e_{self.axis+1}) + V_t(x) >= -tolerance",
            rows, _coverage(data, periods, rows, missing), tolerance, metadata={"axis": self.axis},
            limitations=["Only coordinate convexity on present unit-spaced triplets is tested; joint, L-convex or M-convex structure is not established."])


class _CrossDetector(_Detector):
    sign = "<= tolerance"
    property_type = "submodularity"

    def detect(self, data):
        periods, tolerance = self._prepare(data)
        rows, missing = [], []
        for period in periods:
            layer = data.values[period]
            maximum = [max(s[i] for s in layer) for i in (0, 1)]
            for x, y in sorted(layer):
                if x + 1 > maximum[0] or y + 1 > maximum[1]:
                    continue
                states = [(x, y), (x+1, y), (x, y+1), (x+1, y+1)]
                absent = [list(s) for s in states if s not in layer]
                if absent:
                    missing.append({"period": period, "anchor": [x, y], "absent": absent})
                    continue
                self._append(rows, difference_row(data, period, states, [1, -1, -1, 1], tolerance, self.sign))
        return build_report(data, self.property_type, f"V_t(x+e1+e2) - V_t(x+e1) - V_t(x+e2) + V_t(x) {self.sign}",
            rows, _coverage(data, periods, rows, missing), tolerance,
            limitations=["Only present unit squares are checked; pairwise inequalities on absent or larger rectangles are not inferred."])


class SubmodularityDetector(_CrossDetector):
    pass


class SupermodularityDetector(_CrossDetector):
    sign = ">= -tolerance"
    property_type = "supermodularity"
