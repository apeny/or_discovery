"""Versioned numerical evidence; passing a finite test never verifies a theorem."""

from dataclasses import asdict, dataclass, field
from uuid import uuid4

from ..agent_models import clone, identifier, now, timestamp
from ..optimization.base import number, vector
from .provenance import discovery_provenance


@dataclass(frozen=True, slots=True)
class PropertyReport:
    property_id: str
    property_type: str
    mathematical_expression: str
    model_id: str
    model_hash: str | list
    tested_experiments: list
    tested_parameter_domain: dict
    tested_state_count: int
    tested_periods: list
    difference_values: list
    tolerance: float
    status: str
    counterexamples: list
    limitations: list
    coverage: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    created_at: str = field(default_factory=now)
    evidence_level: str = "experimentally_observed"
    formal_verification: bool = False

    def __post_init__(self):
        identifier(self.property_id)
        timestamp(self.created_at)
        if self.formal_verification is not False or self.evidence_level != "experimentally_observed":
            raise ValueError("Property reports only contain numerical evidence, never formal verification.")
        if self.status not in {"holds_on_tested_domain", "violated", "inconclusive"}:
            raise ValueError("Unknown property status.")
        if not self.property_type or not self.mathematical_expression or not self.tested_experiments:
            raise ValueError("A report requires its property, expression and actual source experiments.")
        if type(self.tested_state_count) is not int or self.tested_state_count < 0:
            raise ValueError("Invalid tested state count.")
        if not 0 <= number(self.tolerance, "tolerance", 0) <= 0.01:
            raise ValueError("Tolerance must be in [0,0.01].")
        if self.tested_parameter_domain.get("kind") != "finite_samples_only":
            raise ValueError("Finite experiments must not be represented as a continuous domain.")
        experiments = [source["experiment_id"] for source in self.tested_experiments]
        if len(set(experiments)) != len(experiments):
            raise ValueError("Duplicate source experiments inflate the tested domain.")
        for experiment_id in experiments:
            identifier(experiment_id)
        statuses, points, periods = [], set(), set()
        for row in self.difference_values:
            if row["experiment_id"] not in experiments or row["status"] not in {"holds_on_tested_domain", "violated", "inconclusive"}:
                raise ValueError("Difference row has an unknown source or status.")
            if type(row["period"]) is not int or row["period"] < 0 or not row["states"]:
                raise ValueError("Difference row must identify its actual period and states.")
            for state in row["states"]:
                points.add((row["experiment_id"], row["period"], vector(state, 2, "checked state")))
            if row["difference"] is not None:
                number(row["difference"], "checked difference")
            elif row["status"] != "inconclusive":
                raise ValueError("A decisive inequality cannot have an unknown difference.")
            statuses.append(row["status"])
            periods.add(row["period"])
        if self.property_type == "parameter_sensitivity":
            statuses.extend(row["status"] for row in self.metadata["per_experiment_results"])
        expected = "violated" if "violated" in statuses else (
            "inconclusive" if not self.difference_values or "inconclusive" in statuses else "holds_on_tested_domain")
        if self.status != expected:
            raise ValueError("Report status is inconsistent with its actual checked rows/experiments.")
        if self.tested_state_count != len(points) or self.tested_periods != sorted(periods):
            raise ValueError("Report coverage must count exactly the participating observed states and periods.")
        clone(asdict(self))

    def to_dict(self):
        return clone({"schema_version": 1, "record_type": "numerical_property_report", **asdict(self)})

    @classmethod
    def from_dict(cls, payload):
        payload = clone(payload)
        if payload.pop("schema_version", None) != 1 or payload.pop("record_type", None) != "numerical_property_report":
            raise ValueError("Unsupported property report schema.")
        return cls(**payload)


def source_reference(data):
    return {"experiment_id": data.experiment_id, "model_hash": data.model_hash, "source": clone(data.source),
            "data_hash": data.data_hash, "code_provenance": clone(data.code_provenance),
            "parameters": clone(data.parameters), "demand_distribution": clone(data.demand_distribution),
            "horizon": data.horizon, "demand_moments": data.demand_moments()}


def build_report(data, property_type, expression, rows, coverage, tolerance, *, metadata=None, limitations=()):
    points = {(row["period"], tuple(state)) for row in rows for state in row["states"]}
    status = "violated" if any(row["status"] == "violated" for row in rows) else (
        "inconclusive" if not rows or any(row["status"] == "inconclusive" for row in rows) else "holds_on_tested_domain")
    source = source_reference(data)
    report = PropertyReport(str(uuid4()), property_type, expression, data.model_id, data.model_hash, [source],
        {"kind": "finite_samples_only", "points": [source], "continuous_extrapolation": False},
        len(points), sorted({row["period"] for row in rows}), rows, tolerance, status, [],
        ["Numerical observations on explicitly checked reachable stencils only; no universal or formal proof.",
         "Missing grid points are not interpolated. Passing checks does not establish the property outside these observations.",
         "Absolute float tolerance is a comparison convention, not a certified error bound.", *limitations],
        coverage, {"project_id": data.source["project_id"], "discovery_provenance": discovery_provenance(), **(metadata or {})})
    from .counterexamples import CounterexampleSearch
    payload = report.to_dict()
    payload["counterexamples"] = CounterexampleSearch().find(report, limit=20)
    return PropertyReport.from_dict(payload)
