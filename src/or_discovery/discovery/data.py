"""Extract complete experiment tables and check explicitly varied conditions."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
from pathlib import Path
from uuid import uuid4

from ..agent_models import clone, fingerprint
from ..experiments.models import ExperimentRecord
from ..experiments.provenance import capture_provenance
from ..optimization.base import canonical, digest, number, vector
from ..optimization.inventory import create_inventory


class IncompatibleExperiments(ValueError):
    pass


def axis_path(path):
    if not isinstance(path, str):
        raise ValueError("Comparison axes must be strings.")
    path = {"Q": "capacity", "T": "horizon"}.get(path, path)
    regular = {"capacity", "horizon", "initial_inventory", "holding_cost", "lost_sales_cost", "order_cost", "terminal_inventory_cost"}
    parts = path.split(".") if isinstance(path, str) else []
    components = regular - {"capacity", "horizon"} | {"demand", "demand_mean", "demand_variance", "uniform_support_length"}
    if path in regular or (len(parts) == 2 and parts[1] in {"0", "1"} and parts[0] in components):
        return path
    raise ValueError("Unsupported comparison axis.")


@dataclass(frozen=True, slots=True)
class PropertyData:
    experiment_id: str
    model_id: str
    model_hash: str
    horizon: int
    values: dict
    policy: dict
    parameters: dict
    demand_distribution: dict
    state_space: dict
    action_space: dict
    numerical_tolerance: float
    code_provenance: dict
    source: dict
    configuration: dict
    record_json: str | None = None
    data_hash: str = field(init=False)

    def __post_init__(self):
        for period, layer in self.values.items():
            if type(period) is not int or period < 0 or not layer:
                raise ValueError("Observed value layers need nonnegative integer periods and at least one point.")
            for state, value in layer.items():
                vector(state, 2, "observed state")
                number(value, "observed value")
        if not self.values:
            raise ValueError("An empty value function is not a property domain.")
        if not 0 <= number(self.numerical_tolerance, "tolerance", 0) <= 0.01:
            raise ValueError("Tolerance must be in [0,0.01].")
        object.__setattr__(self, "data_hash", self._digest())

    def _digest(self):
        return digest({"experiment_id": self.experiment_id, "model_id": self.model_id, "model_hash": self.model_hash, "horizon": self.horizon,
                       "values": [[period, list(state), value] for period, layer in sorted(self.values.items()) for state, value in sorted(layer.items())],
                       "policy": [[period, list(state), list(action)] for period, layer in sorted(self.policy.items()) for state, action in sorted(layer.items())],
                       "parameters": self.parameters, "demand": self.demand_distribution, "source": self.source, "configuration": self.configuration,
                       "state_space": self.state_space, "action_space": self.action_space, "numerical_tolerance": self.numerical_tolerance,
                       "code_provenance": self.code_provenance, "record_json": self.record_json})

    def assert_intact(self):
        if self._digest() != self.data_hash:
            raise ValueError("Extracted data was mutated; re-extract the source instead of changing observations.")
        path = self.source["record_path"]
        if path != "unknown" and fingerprint(Path(path)) != self.source["record_sha256"]:
            raise ValueError("Original experiment artifact changed after extraction.")

    def demand_moments(self):
        result = []
        for product in self.demand_distribution["products"]:
            pmf = product["effective_pmf"]
            mass = math.fsum(row[1] for row in pmf)
            mean = math.fsum(value * probability / mass for value, probability in pmf)
            variance = math.fsum(probability / mass * (value - mean) ** 2 for value, probability in pmf)
            spec = product["specification"]
            result.append({"mean": mean, "variance": variance,
                           "uniform_support_length": spec["high"] - spec["low"] + 1 if spec["family"] == "uniform" else "unknown"})
        return result

    @classmethod
    def from_samples(cls, values, *, parameters=None, policy=None, tolerance=1e-9):
        """Explicit manual surfaces for independent math tests, never DP records."""
        horizon = max(values) + 1
        params = {"capacity": 1, "horizon": horizon, "initial_inventory": [0, 0], "order_cost": [0., 0.],
                  "holding_cost": [0., 0.], "lost_sales_cost": [0., 0.], "terminal_inventory_cost": [0., 0.], **clone(parameters or {})}
        for name in ("order_cost", "holding_cost", "lost_sales_cost", "terminal_inventory_cost"):
            params[name] = [number(value, name, 0) for value in params[name]]
        law = {"specification": {"family": "deterministic", "value": 0}, "effective_pmf": [[0, 1.]]}
        configuration = {**params, "demand": [law["specification"], law["specification"]]}
        source = {"source_kind": "manual_samples", "record_path": "unknown", "record_sha256": digest([[p, list(s), v] for p, layer in sorted(values.items()) for s, v in sorted(layer.items())]),
                  "hash_kind": "canonical_manual_table", "project_id": "unknown", "reachability_verified": False,
                  "assumptions": "explicit observed manual grid; not an optimization experiment"}
        return cls(str(uuid4()), "manual-samples", digest({"parameters": params, "table": source["record_sha256"]}), horizon,
                   {p: {tuple(s): float(v) for s, v in layer.items()} for p, layer in values.items()},
                   {p: {tuple(s): tuple(a) for s, a in layer.items()} for p, layer in (policy or {}).items()},
                   params, {"products": [clone(law), clone(law)]}, {}, {}, tolerance,
                   {"source_tree_hash": "unknown", "origin": "manual fixture, not computed DP"}, source, configuration)


def _condition(data, varying):
    config = clone(data.configuration)
    derived = {}
    moments = data.demand_moments()
    for path in varying:
        parts = path.split(".")
        if parts[0] in {"demand_mean", "demand_variance", "uniform_support_length"}:
            derived.setdefault(int(parts[1]), set()).add(parts[0])
        elif len(parts) == 1:
            config[path] = "<explicitly varied>"
        else:
            config[parts[0]][int(parts[1])] = "<explicitly varied>"
    for index, axes in derived.items():
        if f"demand.{index}" in varying:
            continue
        spec = data.configuration["demand"][index]
        family = spec["family"]
        if family not in {"deterministic", "uniform", "binomial"}:
            raise IncompatibleExperiments("Demand moments do not uniquely identify this family; explicitly vary the full demand distribution.")
        if "uniform_support_length" in axes and family != "uniform":
            raise IncompatibleExperiments("Uniform support length is unknown for a non-uniform family.")
        fixed = {"family": family}
        if family == "binomial":
            fixed["n"] = spec["n"]
        if "demand_mean" not in axes:
            fixed["fixed_mean"] = moments[index]["mean"]
        width_varied = family == "uniform" and bool(axes & {"demand_variance", "uniform_support_length"})
        if "demand_variance" not in axes and not width_varied:
            fixed["fixed_variance"] = moments[index]["variance"]
        if family == "uniform" and not width_varied:
            fixed["fixed_support_length"] = moments[index]["uniform_support_length"]
        config["demand"][index] = fixed
    return {"model_id": data.model_id, "project_id": data.source["project_id"], "configuration": config,
            "assumptions": data.source.get("assumptions"), "code_source_hash": data.code_provenance["source_tree_hash"],
            "numerical_tolerance": data.numerical_tolerance, "source_kind": data.source["source_kind"]}


class PropertyDataExtractor:
    def __init__(self, max_evaluations=1000000):
        if type(max_evaluations) is not int or not 1 <= max_evaluations <= 5000000:
            raise ValueError("Reachability audit limit must be in [1,5000000].")
        self.max_evaluations = max_evaluations

    def from_file(self, path):
        path = Path(path).expanduser().resolve()
        if path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("Experiment artifact exceeds the 64 MiB limit.")
        before = fingerprint(path)
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        if fingerprint(path) != before:
            raise ValueError("Experiment changed during extraction.")
        return self.from_record(ExperimentRecord.from_dict(payload), path=str(path), source_hash=before)

    def from_record(self, record, *, path="unknown", source_hash=None):
        record = ExperimentRecord.from_dict(record.to_dict())
        if capture_provenance()["source_tree_hash"] != record.code_provenance["source_tree_hash"]:
            raise ValueError("Frozen numerical source differs from the experiment; reachability cannot be certified with this implementation.")
        values, policy = {}, {}
        for row in record.objective_values["value_function"]:
            values.setdefault(row["period"], {})[tuple(row["state"])] = row["value"]
        for row in record.optimal_policy:
            policy.setdefault(row["period"], {})[tuple(row["state"])] = tuple(row["action"])
        model = create_inventory(record.configuration)
        reached, evaluations = {model.initial_state}, 0
        for period in range(model.horizon):
            if reached != set(values[period]):
                raise ValueError("Stored layer is not the actual reachable state set.")
            successors = set()
            for state in reached:
                for action in model.feasible_actions(period, state):
                    for outcome in model.outcomes(period, state, action):
                        evaluations += 1
                        if evaluations > self.max_evaluations:
                            raise ValueError("Reachability audit limit exceeded; no partial property data returned.")
                        successors.add(model.transition(period, state, action, outcome.demand))
            reached = successors
        if reached != set(values[model.horizon]) or evaluations != record.objective_values["transition_evaluations"]:
            raise ValueError("Terminal reachability or transition count does not match the original experiment.")
        payload = record.to_dict()
        source = {"source_kind": "optimization_experiment", "record_path": path, "record_sha256": source_hash or digest(payload),
                  "hash_kind": "file_sha256" if path != "unknown" else "canonical_record_json", "project_id": record.project_id,
                  "reachability_verified": True, "model_version": record.model_version,
                  "assumptions": record.model_description["assumptions"], "result_hash": record.result_hash}
        data = PropertyData(record.experiment_id, record.model_id, record.model_hash, record.horizon, values, policy,
                            clone(record.parameter_set), clone(record.demand_distribution), clone(record.state_space), clone(record.action_space),
                            record.numerical_tolerance, clone(record.code_provenance), source, clone(record.configuration), canonical(payload))
        data.assert_intact()
        return data

    @staticmethod
    def check_compatible(datasets, *, varying=()):
        if not datasets or len(datasets) > 100:
            raise ValueError("Compare 1..100 explicit experiments.")
        axes = tuple(dict.fromkeys(axis_path(path) for path in varying))
        first = None
        for data in datasets:
            data.assert_intact()
            condition = _condition(data, axes)
            if first is None:
                first = canonical(condition)
            elif canonical(condition) != first:
                raise IncompatibleExperiments("Experiments differ in conditions outside the explicitly varied axes (including costs, demand, project, code or precision).")
        return {"varying": list(axes), "fixed_condition_hash": digest(json.loads(first)), "fixed_moment_comparison": "exact saved float values; no rounding"}
