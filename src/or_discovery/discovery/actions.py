"""Recompute all Q-values without changing the frozen DP or its tie-break."""

from dataclasses import asdict, dataclass, field
import math
import sys
from uuid import uuid4

from ..agent_models import clone
from ..experiments.provenance import capture_provenance
from ..optimization.base import digest, number
from ..optimization.inventory import create_inventory
from .provenance import discovery_provenance


def action_row(period, state, q_values, tolerance, source_tolerance, stored_value, saved_action):
    ranked = sorted(q_values.items(), key=lambda item: (item[1], item[0]))
    minimum = ranked[0][1]
    strict = sorted(action for action, value in ranked if value == minimum)
    approximate = sorted(action for action, value in ranked if value - minimum <= tolerance)
    distinct = [value - minimum for _, value in ranked if value > minimum]
    outside = [value - minimum for _, value in ranked if value - minimum > tolerance]
    return {"period": period, "state": list(state), "q_values": [{"action": list(action), "q_value": value} for action, value in sorted(q_values.items())],
            "minimum_q_value": minimum, "strict_optimal_actions": [list(action) for action in strict],
            "optimal_actions": [list(action) for action in approximate], "optimal_action_count": len(approximate),
            "unique_optimal": len(approximate) == 1, "strict_unique_optimal": len(strict) == 1, "numerical_tie": len(approximate) > 1,
            "runner_up_gap": ranked[1][1] - minimum if len(ranked) > 1 else None,
            "next_distinct_gap": min(distinct) if distinct else None, "numerical_suboptimal_gap": min(outside) if outside else None,
            "stored_value": stored_value, "stored_action": list(saved_action) if saved_action is not None else None,
            "bellman_residual": abs(minimum - stored_value),
            "precision": {"absolute_tolerance": tolerance, "source_numerical_tolerance": source_tolerance, "float_mantissa_bits": sys.float_info.mant_dig}}


@dataclass(frozen=True, slots=True)
class ActionSetAnalysis:
    analysis_id: str
    experiment_id: str
    model_hash: str
    source_data_hash: str
    tolerance: float
    rows: list
    provenance: dict
    integrity_hash: str = field(init=False)

    def __post_init__(self):
        object.__setattr__(self, "integrity_hash", self._digest())

    def _digest(self):
        return digest({"experiment_id": self.experiment_id, "model_hash": self.model_hash,
                       "source_data_hash": self.source_data_hash, "tolerance": self.tolerance,
                       "rows": self.rows, "provenance": self.provenance})

    def assert_intact(self):
        if self._digest() != self.integrity_hash:
            raise ValueError("Action analysis was mutated; recompute instead of editing optimal actions.")

    def at(self, period, state):
        return next(row for row in self.rows if row["period"] == period and row["state"] == list(state))

    def to_dict(self):
        return clone({"schema_version": 1, "record_type": "optimal_action_set_analysis", "formal_verification": False, **asdict(self)})

    @classmethod
    def from_samples(cls, data, q_tables, *, tolerance=None):
        data.assert_intact()
        if data.source["source_kind"] != "manual_samples":
            raise ValueError("Manual action fixtures cannot replace real experiment Q-values.")
        tol = data.numerical_tolerance if tolerance is None else number(tolerance, "tolerance", 0)
        if tol > 0.01:
            raise ValueError("Tolerance must be <=0.01.")
        rows = []
        for period, layer in sorted(data.values.items()):
            for state, value in sorted(layer.items()):
                table = q_tables[period][state]
                if not table:
                    raise ValueError("Action tables must be nonempty.")
                rows.append(action_row(period, state, {tuple(action): number(q, "Q-value") for action, q in table.items()}, tol, data.numerical_tolerance, value, None))
        return cls(str(uuid4()), data.experiment_id, data.model_hash, data.data_hash, tol, rows, {"origin": "manual known-action fixture; not a DP recomputation"})


class OptimalActionSetAnalyzer:
    def __init__(self, *, tolerance=None, max_evaluations=1000000):
        self.tolerance = None if tolerance is None else number(tolerance, "tolerance", 0)
        if self.tolerance is not None and self.tolerance > 0.01:
            raise ValueError("Tolerance must be <=0.01.")
        if type(max_evaluations) is not int or not 1 <= max_evaluations <= 5000000:
            raise ValueError("Action analysis work limit must be in [1,5000000].")
        self.max_evaluations = max_evaluations

    def analyze(self, data):
        data.assert_intact()
        if data.record_json is None or data.source["source_kind"] != "optimization_experiment":
            raise ValueError("Real Q-value recomputation requires a validated original ExperimentRecord.")
        if capture_provenance()["source_tree_hash"] != data.code_provenance["source_tree_hash"]:
            raise ValueError("Model code changed; Q-values cannot be attributed to the old experiment.")
        model = create_inventory(data.configuration)
        tolerance = data.numerical_tolerance if self.tolerance is None else self.tolerance
        rows, evaluations = [], 0
        for period in range(model.horizon):
            for state in sorted(data.values[period]):
                q_values = {}
                for action in model.feasible_actions(period, state):
                    outcomes = list(model.outcomes(period, state, action))
                    mass = math.fsum(outcome.probability for outcome in outcomes)
                    terms = []
                    for outcome in outcomes:
                        evaluations += 1
                        if evaluations > self.max_evaluations:
                            raise ValueError("Q-value work limit exceeded; no partial optimal-action result returned.")
                        successor = model.transition(period, state, action, outcome.demand)
                        if successor not in data.values[period + 1]:
                            raise ValueError("Required successor value is absent; interpolation is forbidden.")
                        terms.append(outcome.probability / mass * (model.stage_cost(period, state, action, outcome.demand) + data.values[period + 1][successor]))
                    q_values[action] = number(math.fsum(terms), "Q-value")
                row = action_row(period, state, q_values, tolerance, data.numerical_tolerance, data.values[period][state], data.policy[period][state])
                if row["bellman_residual"] > data.numerical_tolerance or q_values[data.policy[period][state]] - row["minimum_q_value"] > data.numerical_tolerance:
                    raise ValueError("Saved values/policy fail the original Bellman tolerance; property detection cannot silently repair them.")
                rows.append(row)
        provenance = {"origin": "recomputed_all_feasible_Q_values", "original_source": clone(data.source),
                      "original_code_provenance": clone(data.code_provenance), "discovery": discovery_provenance(), "transition_evaluations": evaluations}
        return ActionSetAnalysis(str(uuid4()), data.experiment_id, data.model_hash, data.data_hash, tolerance, rows, provenance)
