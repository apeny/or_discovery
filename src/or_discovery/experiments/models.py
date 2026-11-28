"""One complete versioned numerical record for every successful optimization run."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import math
import re

from ..agent_models import clone, identifier, timestamp
from ..models import ResearchProject
from ..optimization.base import digest, integer, model_hash as hash_model, number, vector
from ..optimization.dp import SolverConfig
from ..optimization.inventory import MODEL_ID, MODEL_VERSION, create_inventory


def action_space(model):
    capacity = model.parameters.capacity
    return {"representation": "nonnegative_integer_pairs", "variables": [asdict(variable) for variable in model.decision_variables],
            "constraint": "q1 + q2 <= capacity", "capacity": capacity, "action_count": (capacity + 1) * (capacity + 2) // 2}


def calculate_result_hash(payload):
    return digest({key: payload[key] for key in ("model_hash", "state_space", "action_space", "solver_config", "objective_values", "optimal_policy")})


@dataclass(frozen=True, slots=True)
class ExperimentRecord:
    experiment_id: str
    model_id: str
    model_version: str
    parameter_set: dict
    demand_distribution: dict
    horizon: int
    state_space: dict
    action_space: dict
    solver_config: dict
    objective_values: dict
    optimal_policy: list
    model_hash: str
    code_revision: str
    random_seed: int | None
    numerical_tolerance: float
    created_at: str
    configuration: dict
    input_configuration: dict
    model_description: dict
    code_provenance: dict
    result_hash: str
    project_id: str = "unknown"
    project_snapshot: dict | None = None
    batch_id: str | None = None
    grid_parameters: dict = field(default_factory=dict)
    reproduction_of: str | None = None
    evidence_level: str = "experimentally_observed"
    formal_verification: bool = False

    def __post_init__(self):
        clone(asdict(self))
        identifier(self.experiment_id)
        timestamp(self.created_at)
        for value in (self.batch_id, self.reproduction_of):
            if value is not None:
                identifier(value)
        if self.random_seed is not None and type(self.random_seed) is not int:
            raise ValueError("random_seed is an integer or null; enumeration does not use it.")
        if self.formal_verification is not False or self.evidence_level != "experimentally_observed":
            raise ValueError("Numerical experiments cannot assert formal verification or become mathematical theorems.")
        if self.project_id == "unknown":
            if self.project_snapshot is not None:
                raise ValueError("Unknown project cannot have an invented project snapshot.")
        elif ResearchProject.from_dict(self.project_snapshot).id != identifier(self.project_id):
            raise ValueError("Project snapshot does not match experiment ownership.")
        if self.model_id != MODEL_ID or self.model_version != MODEL_VERSION:
            raise ValueError("Unsupported model/version; it must not be reinterpreted silently.")
        model = create_inventory(self.configuration)
        description = model.describe()
        if self.model_hash != hash_model(model) or self.model_description != description:
            raise ValueError("Model hash/description contradicts the saved configuration.")
        if self.horizon != model.horizon or type(self.horizon) is not int or self.parameter_set != {key: value for key, value in model.configuration().items() if key != "demand"} or self.demand_distribution != description["demand_distribution"]:
            raise ValueError("Experiment parameter fields contradict the complete model configuration.")
        config = SolverConfig.from_dict(self.solver_config)
        if config.to_dict() != self.solver_config or number(self.numerical_tolerance, "numerical_tolerance", 0) != config.numerical_tolerance:
            raise ValueError("Inconsistent solver configuration or tolerance.")
        if self.horizon > config.max_horizon or self.action_space["action_count"] > config.max_actions_per_state:
            raise ValueError("A completed record cannot violate its saved horizon/action solver limits.")
        if len(model.demand[0].pmf) * len(model.demand[1].pmf) > config.max_outcomes_per_action:
            raise ValueError("A completed record cannot violate its outcome limit.")
        if self.code_revision != "unknown" and not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", self.code_revision):
            raise ValueError("Code revision must be an actual Git hash or unknown.")
        provenance = self.code_provenance
        if provenance["code_revision"] != self.code_revision or not provenance["source_files"] or provenance["source_tree_hash"] != digest(provenance["source_files"]) or any(not re.fullmatch(r"[0-9a-f]{64}", value) for value in provenance["source_files"].values()):
            raise ValueError("Invalid code provenance manifest.")
        if not isinstance(self.input_configuration, dict) or not isinstance(self.grid_parameters, dict):
            raise ValueError("Input configuration/grid parameters must be objects.")
        if self.action_space != action_space(model):
            raise ValueError("Saved action space contradicts the shared-capacity model.")
        self._tables(model, config)
        if self.result_hash != calculate_result_hash(asdict(self)):
            raise ValueError("Numerical result hash mismatch.")

    def _tables(self, model, config):
        tolerance = config.numerical_tolerance
        space = self.state_space
        if space["representation"] != "exact_reachable_under_all_feasible_policies" or space["initial_state"] != list(model.initial_state):
            raise ValueError("Unsupported state representation or initial condition.")
        layers = {}
        for layer in space["states_by_period"]:
            period = integer(layer["period"], "period")
            states = [vector(state, 2, "state", 0) for state in layer["states"]]
            if period in layers or period > self.horizon or not states or len(states) != len(set(states)):
                raise ValueError("Invalid or duplicate state-space layer.")
            if len(states) > config.max_states_per_period:
                raise ValueError("A completed record violates its per-period state limit.")
            layers[period] = set(states)
        if len(layers) != self.horizon + 1 or 0 not in layers or layers[0] != {model.initial_state}:
            raise ValueError("Missing state layers or incorrect initial layer.")
        if sum(len(states) for states in layers.values()) > config.max_total_states:
            raise ValueError("A completed record violates its total-state limit.")
        expected = {(period, state) for period, states in layers.items() for state in states}
        values = {}
        for row in self.objective_values["value_function"]:
            key = (integer(row["period"], "period"), vector(row["state"], 2, "state", 0))
            if key in values:
                raise ValueError("Duplicate value-function row.")
            values[key] = number(row["value"], "value function")
        if set(values) != expected:
            raise ValueError("Value function must cover every saved reachable state, including the terminal layer.")
        for state in layers[self.horizon]:
            if not math.isclose(values[(self.horizon, state)], model.terminal_cost(state), rel_tol=0, abs_tol=tolerance):
                raise ValueError("Terminal value boundary is inconsistent.")
        policies = set()
        for row in self.optimal_policy:
            key = (integer(row["period"], "period"), vector(row["state"], 2, "state", 0))
            if key in policies or not model.is_feasible_action(key[0], key[1], vector(row["action"], 2, "action", 0)):
                raise ValueError("Duplicate or infeasible optimal-policy row.")
            policies.add(key)
        if policies != {key for key in expected if key[0] < self.horizon}:
            raise ValueError("Policy must cover every nonterminal state exactly once.")
        initial = number(self.objective_values["initial_expected_cost"], "initial_expected_cost")
        if initial != values[(0, model.initial_state)]:
            raise ValueError("Initial objective is not the initial-state value function.")
        integer(self.objective_values["transition_evaluations"], "transition_evaluations", 1)
        if self.objective_values["transition_evaluations"] > config.max_transition_evaluations:
            raise ValueError("A completed record violates its transition evaluation limit.")

    def to_dict(self):
        return clone({"schema_version": 1, "record_type": "optimization_experiment", "status": "completed", **asdict(self)})

    @classmethod
    def from_dict(cls, value):
        try:
            data = clone(value)
            if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data.pop("schema_version") != 1 or data.pop("record_type") != "optimization_experiment" or data.pop("status") != "completed":
                raise ValueError("Invalid numerical experiment schema.")
            return cls(**data)
        except (TypeError, KeyError, ValueError, AttributeError, OverflowError) as exc:
            raise ValueError("Invalid optimization ExperimentRecord: " + str(exc)) from None
