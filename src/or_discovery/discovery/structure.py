"""Set-valued policy checks, observed threshold brackets and connected regions."""

from collections import defaultdict

from ..agent_models import clone
from .actions import OptimalActionSetAnalyzer
from .detectors import _Detector, _coverage, observed_lines
from .reports import build_report


def policy_regions(rows):
    by_period = defaultdict(dict)
    for row in rows:
        by_period[row["period"]][tuple(row["state"])] = tuple(map(tuple, row["optimal_actions"]))
    regions, boundaries = [], []
    for period, layer in sorted(by_period.items()):
        unseen = set(layer)
        while unseen:
            start = min(unseen)
            unseen.remove(start)
            stack, states = [start], []
            while stack:
                state = stack.pop()
                states.append(list(state))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    neighbor = (state[0]+dx, state[1]+dy)
                    if neighbor in unseen and layer[neighbor] == layer[start]:
                        unseen.remove(neighbor)
                        stack.append(neighbor)
            regions.append({"period": period, "states": sorted(states), "state_count": len(states),
                            "optimal_actions": [list(a) for a in layer[start]], "unique_optimal": len(layer[start]) == 1})
        for state in sorted(layer):
            for neighbor in ((state[0]+1, state[1]), (state[0], state[1]+1)):
                if neighbor in layer and layer[neighbor] != layer[state]:
                    boundaries.append({"period": period, "states": [list(state), list(neighbor)],
                                       "action_sets": [[list(a) for a in layer[s]] for s in (state, neighbor)]})
    return regions, boundaries


class ThresholdStructureDetector(_Detector):
    def __init__(self, *, mode="order_threshold", **kwargs):
        super().__init__(**kwargs)
        if mode not in {"order_threshold", "own_order", "cross_substitution", "cross_complement"}:
            raise ValueError("Unknown policy structure mode.")
        self.mode = mode

    def detect(self, data, analysis=None):
        periods, tolerance = self._prepare(data)
        analysis = analysis or OptimalActionSetAnalyzer(tolerance=tolerance).analyze(data)
        analysis.assert_intact()
        if (analysis.experiment_id, analysis.model_hash, analysis.source_data_hash) != (data.experiment_id, data.model_hash, data.data_hash):
            raise ValueError("Action analysis belongs to another experiment or observation snapshot.")
        if analysis.tolerance != tolerance:
            raise ValueError("Policy report and action sets must use the same numerical tolerance.")
        selected = [row for row in analysis.rows if row["period"] in periods]
        lookup = {(row["period"], tuple(row["state"])): row for row in selected}
        if len(lookup) != len(selected):
            raise ValueError("Duplicate action observations.")
        response = 1-self.axis if self.mode.startswith("cross_") else self.axis
        decreasing = self.mode != "cross_substitution"
        rows, boundaries, selections = [], [], []
        ambiguous = 0
        for period in periods:
            layer = {state: row for (p, state), row in lookup.items() if p == period}
            expected = set(data.values[period]) if period < data.horizon else set()
            if set(layer) != expected:
                raise ValueError("Action coverage must match every actual decision state; terminal policy is not invented.")
            for line in observed_lines(layer, self.axis):
                choices = {state: sorted({a[response] for a in layer[state]["optimal_actions"]}) for state in line}
                line_key = {"period": period, "fixed_other_inventory": line[0][1-self.axis]}
                if self.mode == "order_threshold":
                    forced = []
                    yes, no = [], []
                    for state in line:
                        binary = {value > 0 for value in choices[state]}
                        if len(binary) > 1:
                            ambiguous += 1
                            self._append(rows, self._row(data, period, [state], layer, None, "inconclusive", "order/no-order is ambiguous within the numerical optimal set"))
                        else:
                            ordered = next(iter(binary))
                            forced.append((state, int(ordered)))
                            (yes if ordered else no).append(state)
                    for (left, a), (right, b) in zip(forced, forced[1:]):
                        self._append(rows, self._row(data, period, [left, right], layer, b-a,
                            "violated" if b > a else "holds_on_tested_domain", "forced order indicator at higher inventory <= indicator at lower inventory"))
                    boundaries.append({**line_key, "last_observed_order": list(yes[-1]) if yes else None,
                        "first_observed_no_order": list(no[0]) if no else None,
                        "ambiguous_states": [list(s) for s in line if 0 in choices[s] and max(choices[s]) > 0],
                        "boundary_kind": "observed bracket only; censored if an endpoint is absent; not a certified unique cutoff"})
                else:
                    selected_value = None
                    possible = True
                    for state in line:
                        allowed = [v for v in choices[state] if selected_value is None or (v <= selected_value if decreasing else v >= selected_value)]
                        if not allowed:
                            possible = False
                            break
                        selected_value = max(allowed) if decreasing else min(allowed)
                    selections.append({**line_key, "exists_on_observed_line": possible,
                                       "scope": "one response coordinate on this observed line; not a globally consistent two-dimensional policy"})
                    for left, right in zip(line, line[1:]):
                        lower = min(choices[right])-max(choices[left])
                        upper = max(choices[right])-min(choices[left])
                        difference = upper if decreasing else lower
                        violation = difference > 0 if decreasing else difference < 0
                        row = self._row(data, period, [left, right], layer, difference,
                            "violated" if violation else "holds_on_tested_domain",
                            "all numerical optimal response differences <= 0" if decreasing else "all numerical optimal response differences >= 0")
                        row["response_difference_range"] = [lower, upper]
                        self._append(rows, row)
        regions, region_boundaries = policy_regions(selected)
        expression = ("order/no-order is invariant across numerical optimal actions and nonincreasing along observed own-inventory lines"
                      if self.mode == "order_threshold" else
                      f"for all numerical optimal action selections, q_{response+1}(x+k e_{self.axis+1}) - q_{response+1}(x) {'<= 0' if decreasing else '>= 0'}")
        return build_report(data, "threshold_structure", expression, rows, _coverage(data, periods, rows, []), tolerance,
            metadata={"mode": self.mode, "axis": self.axis, "response_component": response, "action_analysis_id": analysis.analysis_id,
                      "action_analysis_hash": analysis.integrity_hash, "ambiguous_state_count": ambiguous,
                      "threshold_boundaries": boundaries, "monotone_selection_diagnostics": selections,
                      "policy_regions": regions, "policy_region_boundaries": region_boundaries},
            limitations=["Threshold brackets and policy regions contain observed states only; disconnected points are not joined.",
                         "Cross-inventory ordering response is an observed substitution/complement pattern, not a causal or universal economic conclusion.",
                         "Violation for all optimal selections does not disprove existence of one monotone selection; diagnostics are line-local only."])

    @staticmethod
    def _row(data, period, states, layer, difference, status, inequality):
        return {"experiment_id": data.experiment_id, "period": period, "states": [list(s) for s in states],
                "values": [data.values[period][s] for s in states], "difference": difference, "status": status,
                "inequality": inequality, "action_values": [clone(layer[s]) for s in states]}
