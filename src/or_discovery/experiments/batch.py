"""Append-only batch requests, per-case events and final manifests."""

from uuid import uuid4

from ..agent_models import clone, fingerprint, identifier, now
from ..errors import ORDiscoveryError
from ..models import ResearchProject
from ..optimization.base import model_hash
from ..optimization.dp import SolverConfig
from ..optimization.inventory import create_inventory
from ..storage import write_json_new
from .grid import generate_grid, value_at
from .provenance import capture_provenance


def run_batch(engine, base_configuration, axes, *, solver_config=None, project=None, random_seed=None, max_runs=100, batch_id=None):
    configurations = generate_grid(base_configuration, axes, max_runs=max_runs)
    config = solver_config or SolverConfig()
    if not isinstance(config, SolverConfig) or (random_seed is not None and type(random_seed) is not int):
        raise ValueError("Invalid batch solver configuration or random seed.")
    project_snapshot = ResearchProject.from_dict(project.to_dict()).to_dict() if project is not None else None
    batch_id = identifier(batch_id) if batch_id is not None else str(uuid4())
    folder = engine.store.batch_directory(batch_id)
    folder.mkdir(parents=True, exist_ok=False)
    request = {"schema_version": 1, "record_type": "optimization_batch_request", "batch_id": batch_id,
               "base_configuration": clone(base_configuration), "grid": clone(axes), "configurations": configurations,
               "solver_config": config.to_dict(), "random_seed": random_seed, "max_runs": max_runs,
               "project_snapshot": project_snapshot, "project_id": project_snapshot["id"] if project_snapshot else "unknown",
               "code_provenance": capture_provenance(), "created_at": now()}
    write_json_new(folder / "request.json", request)
    cases = []
    for index, configuration in enumerate(configurations):
        parameters = {path: clone(value_at(configuration, path)) for path in sorted(axes)}
        case = {"index": index, "configuration": configuration, "grid_parameters": parameters,
                "model_hash": model_hash(create_inventory(configuration)), "started_at": now()}
        try:
            record = engine.run(configuration, solver_config=config, project=project, random_seed=random_seed, batch_id=batch_id, grid_parameters=parameters)
            case.update(status="completed", experiment_id=record.experiment_id,
                        record_path=str(engine.store.path(record.experiment_id)), record_sha256=fingerprint(engine.store.path(record.experiment_id)),
                        initial_expected_cost=record.objective_values["initial_expected_cost"])
        except (ORDiscoveryError, ValueError, ArithmeticError, OSError) as exc:
            case.update(status="failed", error={"type": type(exc).__name__, "message": str(exc)}, experiment_id="unknown")
        case["completed_at"] = now()
        write_json_new(folder / "events" / f"{index:06d}.json", case)
        cases.append(case)
    completed = sum(case["status"] == "completed" for case in cases)
    manifest = {"schema_version": 1, "record_type": "optimization_batch", "batch_id": batch_id,
                "status": "completed" if completed == len(cases) else "partial" if completed else "failed",
                "project_id": request["project_id"], "request": request, "cases": cases,
                "completed_count": completed, "failed_count": len(cases) - completed, "completed_at": now(), "formal_verification": False}
    write_json_new(folder / "manifest.json", manifest)
    return manifest


def reproduce_batch(engine, batch_id, *, allow_code_change=False):
    from .engine import ReproductionMismatch
    original = engine.store.load_batch(batch_id)
    request = original["request"]
    same_code = capture_provenance()["source_tree_hash"] == request["code_provenance"]["source_tree_hash"]
    if not same_code and not allow_code_change:
        raise ReproductionMismatch("Batch source fingerprints changed; an explicit code-change override is required.")
    project = ResearchProject.from_dict(request["project_snapshot"]) if request["project_snapshot"] else None
    repeated = engine.run_grid(request["base_configuration"], request["grid"], solver_config=SolverConfig.from_dict(request["solver_config"]),
                               project=project, random_seed=request["random_seed"], max_runs=request["max_runs"])
    comparisons = []
    for first, second in zip(original["cases"], repeated["cases"]):
        match = first["status"] == second["status"] and first["model_hash"] == second["model_hash"]
        if match and first["status"] == "completed":
            old = engine.store.load(first["experiment_id"])
            new = engine.store.load(second["experiment_id"])
            # Individual reproduce uses the configured numerical tolerance;
            # batch replay records the stronger identical-result-hash check.
            match = old.result_hash == new.result_hash
        elif match:
            match = first["error"]["type"] == second["error"]["type"]
        comparisons.append({"index": first["index"], "matches": match, "status": second["status"]})
    result = {"original_batch_id": batch_id, "batch_id": repeated["batch_id"], "matches": len(original["cases"]) == len(repeated["cases"]) and all(row["matches"] for row in comparisons),
              "cases": comparisons, "same_code_fingerprint": same_code, "code_change_override": bool(allow_code_change), "formal_verification": False}
    write_json_new(engine.store.batch_directory(repeated["batch_id"]) / "reproduction.json", result)
    return result
