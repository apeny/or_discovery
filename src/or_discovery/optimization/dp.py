"""Enumerate exact reachable layers, then solve the finite Bellman equations."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math

from ..errors import ORDiscoveryError
from .base import FiniteHorizonModel, PROBABILITY_TOLERANCE, integer, number, vector

SOLVER_VERSION = "1.0.0"


class SolverLimitExceeded(ORDiscoveryError):
    """The declared model was NOT solved; no truncated solution is returned."""


@dataclass(frozen=True, slots=True)
class SolverConfig:
    numerical_tolerance: float = 1e-9
    max_horizon: int = 30
    max_states_per_period: int = 5000
    max_total_states: int = 20000
    max_actions_per_state: int = 1000
    max_outcomes_per_action: int = 256
    max_transition_evaluations: int = 200000

    def __post_init__(self):
        tolerance = number(self.numerical_tolerance, "numerical_tolerance", 0)
        if tolerance > 0.01:
            raise ValueError("numerical_tolerance must be <=0.01.")
        object.__setattr__(self, "numerical_tolerance", tolerance)
        for name in self.__dataclass_fields__:
            if name != "numerical_tolerance":
                integer(getattr(self, name), name, 1)

    def to_dict(self):
        return {**asdict(self), "algorithm": "finite-horizon-backward-induction", "solver_version": SOLVER_VERSION,
                "tie_break": "lexicographic-strict-minimum", "random_sampling": False,
                "probability_roundoff_normalization_tolerance": PROBABILITY_TOLERANCE}

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Solver configuration must be an object.")
        fixed = {key: value for key, value in cls().to_dict().items() if key not in cls.__dataclass_fields__}
        if any(key in data and data[key] != value for key, value in fixed.items()) or set(data) - set(cls().to_dict()):
            raise ValueError("Unsupported solver algorithm, tie rule or configuration field.")
        return cls(**{key: value for key, value in data.items() if key in cls.__dataclass_fields__})


@dataclass(slots=True)
class DPSolution:
    initial_state: tuple[int, ...]
    values: dict
    policy: dict
    transition_evaluations: int

    @property
    def initial_value(self):
        return self.values[0][self.initial_state]

    def value_rows(self):
        return [{"period": period, "state": list(state), "value": value} for period, layer in sorted(self.values.items()) for state, value in sorted(layer.items())]

    def policy_rows(self):
        return [{"period": period, "state": list(state), "action": list(action)} for period, layer in sorted(self.policy.items()) for state, action in sorted(layer.items())]

    def state_space(self):
        return {"representation": "exact_reachable_under_all_feasible_policies", "initial_state": list(self.initial_state),
                "states_by_period": [{"period": period, "states": [list(state) for state in sorted(layer)]} for period, layer in sorted(self.values.items())]}


def _bounded_items(values, maximum, label):
    result = []
    for index, value in enumerate(values):
        if index >= maximum:
            raise SolverLimitExceeded(label + " limit exceeded; the model was not approximated or solved.")
        result.append(value)
    return result


class FiniteHorizonDP:
    def __init__(self, config: SolverConfig | None = None):
        self.config = config or SolverConfig()

    def solve(self, model: FiniteHorizonModel) -> DPSolution:
        cfg = self.config
        horizon = integer(model.horizon, "horizon", 1)
        if horizon > cfg.max_horizon:
            raise SolverLimitExceeded("Horizon limit exceeded.")
        dimensions = len(model.state_variables)
        action_dimensions = len(model.decision_variables)

        def state_key(state):
            key = vector(state, dimensions, "state")
            for component, variable in zip(key, model.state_variables):
                if (variable.lower is not None and component < variable.lower) or (variable.upper is not None and component > variable.upper):
                    raise ValueError("A transition violates the declared state domain.")
            return key

        initial = state_key(model.initial_state)
        states = [{initial}]
        kernels, evaluations, total_states = [], 0, 1
        for period in range(horizon):
            layer, next_states = {}, set()
            for state in sorted(states[period]):
                actions = [vector(action, action_dimensions, "action") for action in _bounded_items(model.feasible_actions(period, state), cfg.max_actions_per_state, "Action")]
                if not actions or len(set(actions)) != len(actions):
                    raise ValueError("Each state needs a nonempty set of unique feasible actions.")
                action_kernels = {}
                for action in sorted(actions):
                    outcomes = _bounded_items(model.outcomes(period, state, action), cfg.max_outcomes_per_action, "Outcome")
                    probabilities = [number(outcome.probability, "probability", 0) for outcome in outcomes]
                    total = math.fsum(probabilities)
                    if not math.isclose(total, 1.0, rel_tol=0, abs_tol=PROBABILITY_TOLERANCE):
                        raise ValueError("Model outcome probabilities must sum to one.")
                    rows = []
                    for outcome, probability in zip(outcomes, probabilities):
                        if probability == 0:
                            continue
                        evaluations += 1
                        if evaluations > cfg.max_transition_evaluations:
                            raise SolverLimitExceeded("Transition evaluation limit exceeded; no solution returned.")
                        successor = state_key(model.transition(period, state, action, outcome.demand))
                        cost = number(model.stage_cost(period, state, action, outcome.demand), "stage cost")
                        rows.append((probability / total, successor, cost))
                        next_states.add(successor)
                        if len(next_states) > cfg.max_states_per_period:
                            raise SolverLimitExceeded("Reachable state limit exceeded; no state clipping was performed.")
                    action_kernels[action] = rows
                layer[state] = action_kernels
            total_states += len(next_states)
            if total_states > cfg.max_total_states:
                raise SolverLimitExceeded("Total reachable state limit exceeded.")
            kernels.append(layer)
            states.append(next_states)
        values = {horizon: {state: number(model.terminal_cost(state), "terminal cost") for state in sorted(states[-1])}}
        policy = {}
        for period in range(horizon - 1, -1, -1):
            values[period], policy[period] = {}, {}
            for state in sorted(states[period]):
                best_value, best_action = None, None
                for action, rows in kernels[period][state].items():
                    candidate = number(math.fsum(probability * (cost + values[period + 1][successor]) for probability, successor, cost in rows), "Bellman value")
                    # Strict comparison: tolerance never makes a worse action optimal.
                    if best_value is None or candidate < best_value:
                        best_value, best_action = candidate, action
                values[period][state], policy[period][state] = best_value, best_action
        return DPSolution(initial, values, policy, evaluations)
