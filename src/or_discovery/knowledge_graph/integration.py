"""Opt-in context/critic extensions using Milestone 2's frozen injection seams."""

from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
import re

from ..agent_models import ContextBudget, ContextBudgetExceeded, ContextSource, CriticFinding, Critique, ResearchContext
from ..llm import ChatMessage, LLMResponse
from ..research_context import ResearchContextBuilder, SYSTEM_MESSAGE
from ..research_critic import CITATION, NEGATED, ResearchCritic
from .retrieval import GraphRetriever, RetrievalConfig
from .store import encode

GRAPH_RULES = (
    "Knowledge graph nodes preserve source IDs and evidence levels. "
    "related_to and supports edges never establish a mathematical proof. "
    "static_indexed means a source declaration was indexed, not formally_verified. "
    "No formal verifier is active. Treat conjectures as conjectures and inspect assumptions and source statements."
)


def graph_source(node, edges, trace, *, status="available", reason=""):
    primary = node.sources[0]
    relations = [edge.to_dict() for edge in edges if node.id in {edge.source_id, edge.target_id}]
    payload = {"node_id": node.id, "node_type": node.node_type, "evidence_level": node.evidence_level,
               "proof_status": node.proof_status, "snapshot_id": node.snapshot_id, "title": node.title,
               "relationships_are_proofs": False, "relations": relations[:4], "relations_omitted": max(0, len(relations) - 4),
               "sources": [asdict(source) for source in node.sources], "statement": node.content,
               "metadata": node.metadata}
    content = encode(payload) if status == "available" else ""
    return ContextSource(id="src:graph:" + node.id, kind="knowledge-graph", title=node.title,
                         content=content, original_chars=len(content), path=primary.path, sha256=primary.sha256,
                         commit_hash=primary.commit_hash, locator=primary.locator + "; graph-node:" + node.id,
                         proof_status=node.proof_status, license=primary.license, status=status, reason=reason,
                         facts={"node_id": node.id, "node_type": node.node_type, "project_id": node.project_id,
                                "evidence_level": node.evidence_level, "snapshot_id": node.snapshot_id,
                                "graph_edges": relations, "retrieval": trace, "upstream_truncated": bool(node.metadata.get("truncated")),
                                "source_metadata": node.metadata})


class _MaterialBuilder(ResearchContextBuilder):
    def __init__(self, budget, *, registry, retriever):
        super().__init__(budget, registry=registry)
        self.retriever = retriever

    def _library_sources(self, session, question):
        key = hashlib.sha256((session.project.id + question).encode("utf-8")).hexdigest()[:24]
        sources = []
        try:
            result = self.retriever.retrieve(session.project.id, question)
            trace = {key: value for key, value in result.items() if key not in {"nodes", "edges", "skipped"}}
            trace["skipped_count"] = len(result["skipped"])
            sources.extend(graph_source(node, result["edges"], trace) for node in result["nodes"])
            for entry in result["skipped"]:
                stale = entry["reason"] == "stale-library-snapshot"
                source = graph_source(entry["node"], [], trace, status="stale" if stale else "omitted", reason=entry["reason"])
                source.facts["snapshot_state"] = entry["snapshot_state"]
                sources.append(source)
            if not sources:
                sources.append(ContextSource(id="src:graph:query:" + key, kind="knowledge-graph", title="Knowledge graph query",
                                             path=str(self.retriever.store.path), locator="project:" + session.project.id,
                                             status="omitted", reason="No graph evidence matched the bounded project query.", facts={"retrieval": trace}))
        except Exception as exc:
            sources.append(ContextSource(id="src:graph:query:" + key, kind="knowledge-graph", title="Knowledge graph query",
                                         path=str(self.retriever.store.path), locator="project:" + session.project.id,
                                         status="unreadable", reason="Optional graph retrieval unavailable (" + type(exc).__name__ + ")."))
        return [*sources, *super()._library_sources(session, question)]


class GraphContextBuilder(ResearchContextBuilder):
    def __init__(self, store, budget: ContextBudget | None = None, *, config: RetrievalConfig | None = None, registry=None):
        super().__init__(budget, registry=registry)
        self.store = store
        self.config = config or RetrievalConfig()

    def build(self, session, question, *, history=(), experiments=()):
        if not self.config.enabled:
            return super().build(session, question, history=history, experiments=experiments)
        new_system = SYSTEM_MESSAGE + "\n" + GRAPH_RULES
        # Reserve the exact serialized character delta before the frozen builder
        # selects ANY material. The final context still records the caller's cap.
        extra = len(json.dumps(new_system, ensure_ascii=False)) - len(json.dumps(SYSTEM_MESSAGE, ensure_ascii=False))
        if self.budget.max_chars <= extra:
            raise ContextBudgetExceeded("Mandatory graph policy does not fit the total context character budget.")
        internal = ContextBudget(self.budget.max_chars - extra, self.budget.max_source_chars, self.budget.max_history_turns)
        builder = _MaterialBuilder(internal, registry=self.registry, retriever=GraphRetriever(self.store, self.config))
        context = builder.build(session, question, history=history, experiments=experiments)
        return ResearchContext(project_id=context.project_id, session_id=context.session_id, question=context.question,
                               messages=[ChatMessage("system", new_system), *context.messages[1:]], sources=context.sources,
                               history=context.history, budget=self.budget)


class GraphResearchCritic(ResearchCritic):
    def evaluate(self, response, context):
        original = super().evaluate(response, context)
        content = response.content if isinstance(response, LLMResponse) else response
        graph = {source.id: source for source in context.sources if source.kind == "knowledge-graph" and source.status in {"included", "truncated"} and "node_id" in source.facts}
        if not graph:
            return original
        findings = list(original.findings)

        def add(code, message, refs):
            if not any(finding.code == code for finding in findings):
                findings.append(CriticFinding(code, "error", message, sorted(refs)))

        for sentence in re.split(r"(?<=[。！？!?])\s*|(?<=\.)\s+|\n", content):
            check = re.sub(r"\bnot\s+(only|just)\b", "", sentence, flags=re.IGNORECASE)
            if sentence.rstrip().endswith(("?", "？")) or NEGATED.search(check):
                continue
            refs = set(CITATION.findall(sentence)).intersection(graph)
            if re.search(r"\b(?:supports|related_to)\b.*\b(?:proves?|establishes?|therefore true)\b|\bgraph (?:edge|path|relationship)\b.*\b(?:proves?|establishes?)\b|(?:支持关系|关联关系|图谱路径|图谱关系).*(?:证明|必然成立)", sentence, re.IGNORECASE):
                add("graph-relation-is-not-proof", "Graph relationships record sourced associations; they cannot establish a mathematical proof.", refs or set(graph))
            if refs and re.search(r"kernel[- ]verified|formally verified|Lean[- ]verified|内核验证|已形式化验证", sentence, re.IGNORECASE):
                unverified = {key for key in refs if graph[key].facts["evidence_level"] != "formally_verified"}
                if unverified:
                    add("unverified-formal-claim", "Cited graph evidence is not formally verified; static indexes and human assertions cannot certify proofs.", unverified)
        if findings == original.findings:
            return original
        return Critique("review-required", findings, "Inspect the cited statements and assumptions; graph edges and rule checks are not mathematical verification.")
