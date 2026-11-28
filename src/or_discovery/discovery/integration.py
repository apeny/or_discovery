"""Explicit research links and human-reviewed, numerical-only graph append."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re

from ..agent_models import fingerprint, identifier, now, timestamp
from ..config import Settings
from ..experiments.integration import identity
from ..knowledge_graph.models import GraphEdge, GraphNode, Provenance
from ..knowledge_graph.store import GraphConflict, GraphNotFound
from ..optimization.base import canonical, digest
from ..research_agent import ResearchAgent
from ..storage import write_json_new


@dataclass(frozen=True, slots=True)
class HumanReview:
    reviewer: str
    decision: str
    reviewed_at: str
    report_sha256: str
    scope: str

    def __post_init__(self):
        if not isinstance(self.reviewer, str) or not self.reviewer.strip():
            raise ValueError("An explicit human reviewer is required.")
        if self.decision != "approved" or self.scope != "numerical_property_only":
            raise ValueError("Only explicit approval to append numerical evidence is accepted; this is not theorem verification.")
        timestamp(self.reviewed_at)
        if not isinstance(self.report_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", self.report_sha256):
            raise ValueError("Human review must bind the exact report file SHA256.")

    @classmethod
    def from_file(cls, path):
        path = Path(path)
        if path.stat().st_size > 16384:
            raise ValueError("Review file exceeds 16 KiB.")
        return cls(**json.loads(path.read_text(encoding="utf-8-sig")))


def owned_report(store, property_id):
    before = fingerprint(store.path(property_id))
    report = store.load(property_id)
    path = store.path(property_id)
    source_hash = fingerprint(path)
    if before != source_hash:
        raise ValueError("Report changed while loading its association snapshot.")
    project_id = report.metadata.get("project_id", "unknown")
    if project_id == "unknown":
        raise ValueError("A property of an unassociated experiment cannot invent Research Project ownership.")
    identifier(project_id)
    for source in report.tested_experiments:
        reference = source["source"]
        if reference["source_kind"] != "optimization_experiment" or reference["project_id"] != project_id:
            raise ValueError("Only actual, same-project optimization experiments can be associated.")
        if reference["record_path"] == "unknown" or reference["hash_kind"] != "file_sha256":
            raise ValueError("Persist the original experiment artifact before linking its property report.")
        if fingerprint(Path(reference["record_path"])) != reference["record_sha256"]:
            raise ValueError("Original experiment changed; association refused.")
    return report, path, source_hash, project_id


def _receipt(store, report, category, target, payload, source_hash):
    path = store.safe(store.root / "associations" / report.property_id / (category + "-" + digest(target) + ".json"))
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing["property_report_sha256"] != source_hash:
            raise ValueError("Existing association binds another report artifact.")
        return {**existing, "already_present": True}
    result = {"schema_version": 1, "record_type": "numerical_property_association", "property_id": report.property_id,
              "project_id": report.metadata["project_id"], "property_report_sha256": source_hash,
              "created_at": now(), "formal_verification": False, "already_present": False, **payload}
    write_json_new(path, result)
    return result


def link_research_memory(store, property_id, memory, session_id):
    report, path, source_hash, project_id = owned_report(store, property_id)
    memory.load_session(session_id, project_id=project_id)
    sources = [{"experiment_id": source["experiment_id"], "model_hash": source["model_hash"],
                "artifact_path": source["source"]["record_path"], "artifact_sha256": source["source"]["record_sha256"]}
               for source in report.tested_experiments]
    parameters = {"property_id": report.property_id, "property_type": report.property_type,
        "mathematical_expression": report.mathematical_expression, "property_report_path": str(path),
        "property_report_sha256": source_hash, "numerical_status": report.status,
        "evidence_level": report.evidence_level, "formal_verification": False, "tolerance": report.tolerance}
    previews = []
    for witness in report.counterexamples[:3]:
        preview = {key: witness[key] for key in ("experiment_id", "model_hash", "period", "state", "states", "values", "difference", "inequality", "tolerance")}
        preview["source_sha256"] = witness["source"]["record_sha256"]
        if "action_values" in witness:
            preview["optimal_action_sets"] = [{key: row[key] for key in ("state", "optimal_actions", "strict_optimal_actions", "minimum_q_value")} for row in witness["action_values"]]
        previews.append(preview)
    parameters["counterexample_previews"] = previews
    parameters["tested_domain"] = {"kind": "finite_samples_only", "tested_periods": report.tested_periods,
        "continuous_extrapolation": False, "experiment_points": [
            {"experiment_id": item["experiment_id"], "parameters": item["parameters"],
             "demand_specification": [product["specification"] for product in item["demand_distribution"]["products"]]}
            for item in report.tested_experiments]}
    parameters["source_experiments"] = sources
    parameters["model_hash"] = report.model_hash
    metrics = {"tested_state_count": report.tested_state_count, "checked_stencils": len(report.difference_values),
               "counterexample_count_saved": len(report.counterexamples)}
    existing = next((e for e in memory.experiments(session_id) if e.id == report.property_id), None)
    if existing is not None:
        if existing.parameters != parameters or existing.metrics != metrics:
            raise FileExistsError("Research experiment ID collides with another artifact; nothing is replaced.")
        summary = existing
    else:
        summary = memory.save_experiment(session_id, experiment_id=report.property_id,
            hypothesis=report.mathematical_expression, method="Deterministic actual-point numerical property checks; no LLM detection or proof.",
            parameters=parameters, metrics=metrics, result=f"Numerical status: {report.status}. See the source-bound full property report.",
            limitations=report.limitations)
    return _receipt(store, report, "research", str(memory.root)+":"+session_id,
                    {"memory_root": str(memory.root), "session_id": session_id, "research_experiment_id": summary.id}, source_hash)


def explain_report(store, property_id, memory, session_id, *, agent=None):
    link_research_memory(store, property_id, memory, session_id)
    # This explicit helper defaults to offline Mock regardless of private .env.
    agent = agent or ResearchAgent(memory, settings=Settings())
    if agent.memory.root != memory.root:
        raise ValueError("Explanation agent must use the linked Research Memory.")
    return agent.ask(session_id, "Explain numerical property report " + property_id +
        "; cite its sources, checked domain, uncertainty and counterexamples. Numerical checks and graph relations are not mathematical proofs.")


def link_graph(store, property_id, graph, *, review=None):
    if not isinstance(review, HumanReview):
        raise PermissionError("A human must review this concrete saved report before any Knowledge Graph append.")
    report, path, source_hash, project_id = owned_report(store, property_id)
    if review.report_sha256 != source_hash:
        raise PermissionError("Human review does not approve this exact report artifact SHA256.")
    source = Provenance(source_id="numerical-property:"+property_id, path=str(path), sha256=source_hash,
                        locator="numerical_property_report v1; tested stencils, counterexamples and finite parameter points")
    property_node_id = identity(project_id, "numerical-property", property_id)
    candidates = [GraphNode(project_id=project_id, id=property_node_id, node_type="Experiment",
        title="Numerical property " + report.property_type + " " + property_id,
        content=canonical({"expression": report.mathematical_expression, "status": report.status,
                           "tested_state_count": report.tested_state_count, "limitation": "Finite numerical evidence only; no theorem or formal proof."}),
        sources=[source], evidence_level="experimentally_observed", proof_status="not-applicable",
        domain=["inventory-management", "stochastic-optimization"],
        metadata={"property_report_id": property_id, "artifact_sha256": source_hash, "artifact_path": str(path),
                  "human_review": asdict(review), "formal_verification": False})]
    parent_ids = []
    for original in report.tested_experiments:
        experiment_id = original["experiment_id"]
        reference = original["source"]
        parent_id = identity(project_id, "numerical-experiment", experiment_id)
        parent_ids.append(parent_id)
        candidates.append(GraphNode(project_id=project_id, id=parent_id, node_type="Experiment",
            title="Inventory numerical experiment " + experiment_id,
            content=canonical({"experiment_id": experiment_id, "model_hash": original["model_hash"], "limitation": "Original finite numerical experiment, not a theorem."}),
            sources=[Provenance(source_id="optimization-experiment:"+experiment_id, path=reference["record_path"],
                                sha256=reference["record_sha256"], locator="original optimization_experiment v1")],
            evidence_level="experimentally_observed", proof_status="not-applicable", domain=["inventory-management", "stochastic-optimization"],
            metadata={"optimization_experiment_id": experiment_id, "artifact_sha256": reference["record_sha256"],
                      "model_hash": original["model_hash"], "formal_verification": False}))
    nodes, edges = [], []
    for candidate in candidates:
        try:
            existing = graph.get_node(project_id, candidate.id)
        except GraphNotFound:
            nodes.append(candidate)
            continue
        key = "property_report_id" if candidate.id == property_node_id else "optimization_experiment_id"
        if existing.node_type != "Experiment" or any(existing.metadata.get(k) != candidate.metadata[k] for k in (key, "artifact_sha256")):
            raise GraphConflict("Property association collides with different graph content.")
    for parent_id in parent_ids:
        edge_id = identity(project_id, property_node_id, parent_id, "references")
        with graph._connect() as connection:
            existing = connection.execute("SELECT id FROM edges WHERE project_id=? AND id=?", (project_id, edge_id)).fetchone()
        if existing is None:
            edges.append(GraphEdge(project_id=project_id, id=edge_id, source_id=property_node_id, target_id=parent_id,
                relation="references", sources=[source], evidence_level="experimentally_observed",
                metadata={"relationship_is_proof": False, "human_review": asdict(review)}))
    if nodes or edges:
        graph.add_bundle(nodes, edges)
    return _receipt(store, report, "graph", str(graph.path),
        {"graph_database": str(graph.path), "property_node_id": property_node_id, "source_experiment_node_ids": parent_ids,
         "human_review": asdict(review)}, source_hash)
