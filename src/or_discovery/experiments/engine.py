"""Run, preserve, compare and independently recompute numerical experiments."""

from __future__ import annotations

import csv
from pathlib import Path
from uuid import uuid4

from ..agent_models import clone, identifier, now
from ..errors import ORDiscoveryError
from ..models import ResearchProject
from ..optimization.base import canonical, digest, model_hash
from ..optimization.dp import FiniteHorizonDP, SolverConfig
from ..optimization.inventory import MODEL_ID, MODEL_VERSION, create_inventory
from ..storage import write_json_new
from .models import ExperimentRecord, action_space, calculate_result_hash
from .provenance import capture_provenance
from .storage import ExperimentStore


class ReproductionMismatch(ORDiscoveryError):
    pass


def write_csv_new(path, rows, fields):
    with Path(path).open("x", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class ExperimentEngine:
    def __init__(self, store: ExperimentStore | None = None):
        self.store = store or ExperimentStore()

    def run(self, configuration, *, solver_config=None, project=None, random_seed=None, experiment_id=None, batch_id=None, grid_parameters=None, reproduction_of=None):
        experiment_id = identifier(experiment_id) if experiment_id is not None else str(uuid4())
        destination = self.store.path(experiment_id)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(17, "Refusing to overwrite an experiment", str(destination))
        if random_seed is not None and type(random_seed) is not int:
            raise ValueError("random_seed must be an integer or null.")
        model = create_inventory(configuration)
        config = solver_config or SolverConfig()
        if not isinstance(config, SolverConfig):
            raise ValueError("Expected a SolverConfig.")
        project_snapshot = ResearchProject.from_dict(project.to_dict()).to_dict() if project is not None else None
        provenance = capture_provenance()
        solution = FiniteHorizonDP(config).solve(model)
        description = model.describe()
        resolved = model.configuration()
        payload = dict(
            experiment_id=experiment_id, model_id=MODEL_ID, model_version=MODEL_VERSION,
            parameter_set={key: value for key, value in resolved.items() if key != "demand"}, demand_distribution=description["demand_distribution"], horizon=model.horizon,
            state_space=solution.state_space(), action_space=action_space(model), solver_config=config.to_dict(),
            objective_values={"initial_expected_cost": solution.initial_value, "value_function": solution.value_rows(), "transition_evaluations": solution.transition_evaluations},
            optimal_policy=solution.policy_rows(), model_hash=model_hash(model), code_revision=provenance["code_revision"], random_seed=random_seed,
            numerical_tolerance=config.numerical_tolerance, created_at=now(), configuration=resolved, input_configuration=clone(configuration),
            model_description=description, code_provenance=provenance, project_id=project_snapshot["id"] if project_snapshot else "unknown",
            project_snapshot=project_snapshot, batch_id=batch_id, grid_parameters=clone(grid_parameters or {}), reproduction_of=reproduction_of,
        )
        payload["result_hash"] = calculate_result_hash(payload)
        return self.store.save(ExperimentRecord(**payload))

    def reproduce(self, experiment_id, *, allow_code_change=False):
        original = self.store.load(experiment_id)
        current = capture_provenance()
        code_same = current["source_tree_hash"] == original.code_provenance["source_tree_hash"]
        if not code_same and not allow_code_change:
            raise ReproductionMismatch("Actual source fingerprints changed; use an explicit code-change override to compare under the new implementation.")
        project = ResearchProject.from_dict(original.project_snapshot) if original.project_snapshot else None
        repeated = self.run(original.configuration, solver_config=SolverConfig.from_dict(original.solver_config), project=project,
                            random_seed=original.random_seed, reproduction_of=original.experiment_id)
        first = {(row["period"], tuple(row["state"])): row["value"] for row in original.objective_values["value_function"]}
        second = {(row["period"], tuple(row["state"])): row["value"] for row in repeated.objective_values["value_function"]}
        states_same = set(first) == set(second)
        max_difference = max((abs(first[key] - second[key]) for key in first if key in second), default=0.0)
        policy_same = original.optimal_policy == repeated.optimal_policy
        result = {"original_experiment_id": original.experiment_id, "experiment_id": repeated.experiment_id,
                  "matches": states_same and max_difference <= original.numerical_tolerance and policy_same and original.model_hash == repeated.model_hash,
                  "same_reachable_states": states_same, "same_policy": policy_same, "max_absolute_value_difference": max_difference,
                  "numerical_tolerance": original.numerical_tolerance, "same_code_fingerprint": code_same, "code_change_override": bool(allow_code_change),
                  "formal_verification": False}
        write_json_new(self.store.safe(self.store.root / "reproductions" / (repeated.experiment_id + ".json")), result)
        return result

    def export(self, experiment_id, output):
        record = self.store.load(experiment_id)
        folder = Path(output).expanduser().resolve()
        folder.mkdir(parents=True, exist_ok=False)
        write_json_new(folder / "record.json", record.to_dict())
        values = [{"period": row["period"], "inventory_1": row["state"][0], "inventory_2": row["state"][1], "value": row["value"]} for row in record.objective_values["value_function"]]
        policies = [{"period": row["period"], "inventory_1": row["state"][0], "inventory_2": row["state"][1], "q1": row["action"][0], "q2": row["action"][1]} for row in record.optimal_policy]
        write_csv_new(folder / "values.csv", values, ("period", "inventory_1", "inventory_2", "value"))
        write_csv_new(folder / "policy.csv", policies, ("period", "inventory_1", "inventory_2", "q1", "q2"))
        return {"experiment_id": record.experiment_id, "output": str(folder), "value_rows": len(values), "policy_rows": len(policies)}

    def run_grid(self, base_configuration, axes, **kwargs):
        from .batch import run_batch
        return run_batch(self, base_configuration, axes, **kwargs)

    def reproduce_batch(self, batch_id, **kwargs):
        from .batch import reproduce_batch
        return reproduce_batch(self, batch_id, **kwargs)

    def compare(self, experiment_ids):
        if not isinstance(experiment_ids, (list, tuple)) or len(experiment_ids) > 1000:
            raise ValueError("Compare at most 1000 explicit experiment IDs.")
        rows = []
        for experiment_id in experiment_ids:
            record = self.store.load(experiment_id)
            p = record.parameter_set
            fixed = {key: value for key, value in p.items() if key != "capacity"}
            group = digest({"model_id": record.model_id, "model_version": record.model_version, "project_id": record.project_id, "fixed_parameters": fixed})
            laws = record.demand_distribution["products"]
            rows.append({"experiment_id": record.experiment_id, "project_id": record.project_id, "model_id": record.model_id,
                         "model_hash": record.model_hash, "capacity": p["capacity"], "horizon": record.horizon,
                         "initial_inventory_1": p["initial_inventory"][0], "initial_inventory_2": p["initial_inventory"][1],
                         "demand_1_family": laws[0]["specification"]["family"], "demand_2_family": laws[1]["specification"]["family"],
                         "demand_distribution": canonical(record.demand_distribution), "initial_expected_cost": record.objective_values["initial_expected_cost"],
                         "comparison_group": group, "code_source_hash": record.code_provenance["source_tree_hash"]})
        return {"count": len(rows), "rows": rows, "formal_verification": False,
                "scope": "Finite configured models; group fixes project, horizon, initial stock and cost coefficients while allowing capacity/demand comparisons."}

    def export_comparison(self, experiment_ids, output):
        comparison = self.compare(experiment_ids)
        folder = Path(output).expanduser().resolve()
        folder.mkdir(parents=True, exist_ok=False)
        self._write_comparison(folder, comparison)
        return {"output": str(folder), "count": comparison["count"]}

    @staticmethod
    def _write_comparison(folder, comparison):
        fields = ("experiment_id", "project_id", "model_id", "model_hash", "capacity", "horizon", "initial_inventory_1", "initial_inventory_2", "demand_1_family", "demand_2_family", "demand_distribution", "initial_expected_cost", "comparison_group", "code_source_hash")
        write_json_new(folder / "comparison.json", comparison)
        write_csv_new(folder / "comparison.csv", comparison["rows"], fields)

    def export_batch(self, batch_id, output):
        manifest = self.store.load_batch(batch_id)
        folder = Path(output).expanduser().resolve()
        folder.mkdir(parents=True, exist_ok=False)
        write_json_new(folder / "batch.json", manifest)
        ids = []
        for case in manifest["cases"]:
            if case["status"] == "completed":
                record = self.store.load(case["experiment_id"], project_id=manifest["project_id"])
                ids.append(record.experiment_id)
                self.export(record.experiment_id, folder / "experiments" / record.experiment_id)
        self._write_comparison(folder, self.compare(ids))
        return {"batch_id": batch_id, "output": str(folder), "completed_exports": len(ids), "failed_cases": manifest["failed_count"]}
