"""Explicit append-only links to the frozen Research Memory and graph APIs."""

from dataclasses import asdict
import json
from uuid import NAMESPACE_URL, uuid5

from ..agent_models import fingerprint, now
from ..knowledge_graph.models import GraphEdge, GraphNode, Provenance
from ..knowledge_graph.store import GraphConflict, GraphNotFound
from ..optimization.base import canonical, digest
from ..storage import write_json_new


def identity(*parts):
    return str(uuid5(NAMESPACE_URL, canonical(parts)))


def owned_record(engine, experiment_id):
    record = engine.store.load(experiment_id)
    if record.project_id == "unknown":
        raise ValueError("Specify the Research Project when running the numerical experiment before linking it.")
    path = engine.store.path(experiment_id)
    return record, path, fingerprint(path)


def receipt(engine, record, category, target, payload, source_hash):
    path = engine.store.safe(engine.store.root / "links" / record.experiment_id / (category + "-" + digest(target) + ".json"))
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing["source_artifact_sha256"] != source_hash:
            raise ValueError("Existing association refers to a different artifact; refusing to replace it.")
        return {**existing, "already_present": True}
    result = {"schema_version": 1, "record_type": "optimization_association", "experiment_id": record.experiment_id,
              "project_id": record.project_id, "source_artifact_sha256": source_hash, "created_at": now(),
              "formal_verification": False, "already_present": False, **payload}
    write_json_new(path, result)
    return result


def link_research_memory(engine, experiment_id, memory, session_id):
    record, path, source_hash = owned_record(engine, experiment_id)
    memory.load_session(session_id, project_id=record.project_id)
    parameters = {"optimization_experiment_id": record.experiment_id, "model_id": record.model_id, "model_hash": record.model_hash,
                  "artifact_path": str(path), "artifact_sha256": source_hash, "configuration": record.configuration,
                  "solver_config": record.solver_config, "code_revision": record.code_revision,
                  "code_source_hash": record.code_provenance["source_tree_hash"], "numerical_created_at": record.created_at}
    metrics = {"initial_expected_cost": record.objective_values["initial_expected_cost"], "reachable_value_rows": len(record.objective_values["value_function"])}
    existing = next((value for value in memory.experiments(session_id) if value.id == record.experiment_id), None)
    if existing is not None:
        if existing.parameters != parameters or existing.metrics != metrics or existing.seed != record.random_seed:
            raise FileExistsError("An existing research experiment has the same ID and different contents.")
        summary = existing
    else:
        summary = memory.save_experiment(
            session_id, experiment_id=record.experiment_id,
            hypothesis="Evaluate the explicitly configured finite inventory model; no universal claim is asserted.",
            method="Finite support probability enumeration and finite-horizon backward induction.", parameters=parameters, metrics=metrics,
            result=f"Configured minimum expected total cost: {metrics['initial_expected_cost']}; see the full value and policy artifact.",
            limitations=["Conditional on the saved integer, independent-demand, zero-lead-time lost-sales model.",
                         "Floating point enumeration on reachable states; not a mathematical theorem or formal proof.",
                         "random_seed is retained as metadata and is not used by this deterministic solver."], seed=record.random_seed,
        )
    return receipt(engine, record, "research", str(memory.root) + ":" + session_id,
                   {"session_id": session_id, "research_experiment_id": summary.id, "memory_root": str(memory.root)}, source_hash)


def link_graph(engine, experiment_id, graph):
    record, path, source_hash = owned_record(engine, experiment_id)
    source = Provenance(source_id="optimization-experiment:" + record.experiment_id, path=str(path), sha256=source_hash,
                        locator="optimization_experiment v1; model/configuration, code manifest, finite value function and policy")
    model_id = identity(record.project_id, "inventory-model", record.model_hash)
    algorithm_id = identity(record.project_id, "finite-dp", record.code_provenance["source_tree_hash"], record.solver_config["solver_version"])
    experiment_node_id = identity(record.project_id, "numerical-experiment", record.experiment_id)
    domain = ["inventory-management", "stochastic-optimization"]
    candidates = [
        GraphNode(project_id=record.project_id, id=model_id, node_type="MathematicalModel", title="Inventory finite model " + record.model_hash[:12],
                  content=canonical(record.model_description), sources=[source], evidence_level="source_declared", proof_status="not-applicable", domain=domain,
                  metadata={"model_hash": record.model_hash, "model_id": record.model_id, "model_version": record.model_version}),
        GraphNode(project_id=record.project_id, id=algorithm_id, node_type="Algorithm", title="Finite-horizon inventory backward induction",
                  content=canonical({"algorithm": record.solver_config["algorithm"], "version": record.solver_config["solver_version"],
                                     "description": "Enumerate finite reachable state layers and all feasible actions; minimize Bellman expectations.",
                                     "code_source_hash": record.code_provenance["source_tree_hash"]}),
                  sources=[source], evidence_level="source_declared", proof_status="not-applicable", domain=domain,
                  metadata={"code_source_hash": record.code_provenance["source_tree_hash"], "code_revision": record.code_revision}),
        GraphNode(project_id=record.project_id, id=experiment_node_id, node_type="Experiment", title="Inventory numerical experiment " + record.experiment_id,
                  content=canonical({"initial_expected_cost": record.objective_values["initial_expected_cost"], "capacity": record.parameter_set["capacity"], "horizon": record.horizon,
                                     "limitation": "Numerical result for the recorded finite model; not a mathematical theorem."}),
                  sources=[source], evidence_level="experimentally_observed", proof_status="not-applicable", domain=domain,
                  metadata={"optimization_experiment_id": record.experiment_id, "artifact_path": str(path), "artifact_sha256": source_hash,
                            "model_hash": record.model_hash, "code_source_hash": record.code_provenance["source_tree_hash"], "formal_verification": False}),
    ]
    nodes = []
    for candidate in candidates:
        try:
            existing = graph.get_node(record.project_id, candidate.id)
        except GraphNotFound:
            nodes.append(candidate)
            continue
        keys = {"MathematicalModel": ("model_hash",), "Algorithm": ("code_source_hash",), "Experiment": ("optimization_experiment_id", "artifact_sha256")}[candidate.node_type]
        if existing.node_type != candidate.node_type or any(existing.metadata.get(key) != candidate.metadata[key] for key in keys):
            raise GraphConflict("Association ID collides with different graph knowledge; refusing replacement.")
    edges = []
    for first in (model_id, algorithm_id):
        edge_id = identity(record.project_id, first, experiment_node_id, "tested_by")
        # Frozen graph schema has no get_edge method. Exact read-only lookup
        # avoids an unbounded neighbor scan when re-linking an old experiment.
        with graph._connect() as connection:
            existing = connection.execute("SELECT id FROM edges WHERE project_id=? AND id=?", (record.project_id, edge_id)).fetchone()
        if existing is None:
            edges.append(GraphEdge(project_id=record.project_id, id=edge_id, source_id=first, target_id=experiment_node_id, relation="tested_by",
                                   sources=[source], evidence_level="experimentally_observed",
                                   metadata={"optimization_experiment_id": record.experiment_id, "relationship_is_proof": False}))
    if nodes or edges:
        graph.add_bundle(nodes, edges)
    return receipt(engine, record, "graph", str(graph.path), {"graph_database": str(graph.path), "model_node_id": model_id,
                   "algorithm_node_id": algorithm_id, "experiment_node_id": experiment_node_id}, source_hash)
