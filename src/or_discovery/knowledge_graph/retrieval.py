"""Small deterministic topic queries and bounded evidence-neighborhood expansion."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import asdict, dataclass
import re

from ..agent_models import identifier, text
from .library_import import LibraryGraphImporter
from .models import bounded
from .store import GraphStore

PRIORITY = ("Theorem", "Definition", "Paper", "Algorithm", "ResearchQuestion", "Conjecture", "MathematicalModel", "Experiment", "Library")
STOP_WORDS = {"a", "an", "and", "are", "as", "at", "be", "by", "can", "could", "define", "definition", "definitions", "discuss", "does", "find", "for", "from", "how", "in", "is", "it", "of", "on", "or", "paper", "papers", "please", "related", "research", "show", "the", "theorem", "theorems", "this", "to", "what", "which", "with", "algorithm", "algorithms"}


def analyze_topics(question):
    text(question, "research question")
    words = [word.casefold() for word in re.findall(r"[A-Za-z][A-Za-z0-9_.]*", question) if word.casefold() not in STOP_WORDS]
    domains = []
    for chinese, keyword, domain in (("纳什", "nash", "game-theory"), ("博弈", "game", "game-theory"), ("均衡", "equilibrium", "game-theory"), ("匹配", "matching", "matching"), ("拍卖", "auction", "mechanism-design"), ("库存", "inventory", "inventory-management"), ("随机优化", "stochastic", "stochastic-optimization")):
        if chinese in question or keyword in question.casefold():
            if chinese in question:
                words.append(keyword)
            domains.append(domain)
    if not words:
        words = [word for word in re.findall(r"[\u4e00-\u9fff]{2,20}", question)][:6]
    return {"keywords": list(dict.fromkeys(word[:100] for word in words))[:6], "domains": list(dict.fromkeys(domains)),
            "method": "deterministic tokens and small bilingual vocabulary; no semantic or LLM classification"}


@dataclass(frozen=True, slots=True)
class RetrievalConfig:
    enabled: bool = True
    max_nodes: int = 8
    max_edges: int = 16
    max_depth: int = 1
    domain: str | None = None
    snapshot_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if type(self.enabled) is not bool:
            raise ValueError("enabled must be boolean.")
        bounded(self.max_nodes, "max_nodes", 1, 30)
        bounded(self.max_edges, "max_edges", 1, 60)
        bounded(self.max_depth, "max_depth", 0, 2)
        if self.domain is not None:
            text(self.domain, "domain")
        if not isinstance(self.snapshot_ids, tuple) or len(self.snapshot_ids) > 20:
            raise ValueError("Select at most 20 snapshot IDs as a tuple.")
        for value in self.snapshot_ids:
            identifier(value)


class GraphRetriever:
    def __init__(self, store: GraphStore, config: RetrievalConfig | None = None):
        self.store = store
        self.config = config or RetrievalConfig()

    def retrieve(self, project_id, question):
        identifier(project_id)
        topics = analyze_topics(question)
        result = {"status": "disabled" if not self.config.enabled else "no-matches", "nodes": [], "edges": [], "skipped": [],
                  "topics": topics, "limits": asdict(self.config), "truncated": False, "relationships_are_proofs": False}
        if not self.config.enabled:
            return result
        candidates = {}
        for keyword in topics["keywords"]:
            # At most six keywords x nine types x two candidates, independent
            # of corpus size. A large theorem pool cannot starve papers/code.
            for kind in PRIORITY:
                per_type = min(2, self.config.max_nodes)
                matches = self.store.search(project_id, keyword=keyword, node_type=kind, domain=self.config.domain, limit=per_type)
                result["truncated"] |= len(matches) == per_type
                candidates.update((node.id, node) for node in matches)
        snapshot_states, inspected = {}, {}

        def admit(node):
            if node.id in inspected:
                return inspected[node.id]
            reason, state = None, None
            if node.snapshot_id is not None:
                if self.config.snapshot_ids and node.snapshot_id not in self.config.snapshot_ids:
                    reason = "snapshot-not-selected"
                else:
                    if node.snapshot_id not in snapshot_states:
                        snapshot_states[node.snapshot_id] = LibraryGraphImporter(self.store).check_snapshot(project_id, node.snapshot_id)
                    state = snapshot_states[node.snapshot_id]
                    if state["status"] != "current":
                        reason = "stale-library-snapshot"
            inspected[node.id] = reason is None
            if reason:
                result["skipped"].append({"node": node, "reason": reason, "snapshot_state": state})
            return reason is None

        grouped = defaultdict(deque)
        for node in candidates.values():
            if admit(node):
                grouped[node.node_type].append(node)
        selected = {}
        seed_limit = max(1, self.config.max_nodes // 2) if self.config.max_depth else self.config.max_nodes
        while len(selected) < seed_limit:
            before = len(selected)
            for kind in PRIORITY:
                if grouped[kind] and len(selected) < seed_limit:
                    node = grouped[kind].popleft()
                    selected[node.id] = node
            if len(selected) == before:
                break
        queue = deque((node, 0) for node in selected.values())
        edges = {}
        while queue:
            node, depth = queue.popleft()
            if depth >= self.config.max_depth or len(edges) >= self.config.max_edges:
                continue
            neighborhood = self.store.neighbors(project_id, node.id, limit=self.config.max_nodes)
            result["truncated"] |= neighborhood["truncated"]
            neighbor_nodes = {neighbor.id: neighbor for neighbor in neighborhood["nodes"]}
            for edge in neighborhood["edges"]:
                other_id = edge.target_id if edge.source_id == node.id else edge.source_id
                other = neighbor_nodes[other_id]
                if self.config.domain is not None and self.config.domain.casefold() not in {tag.casefold() for tag in other.domain}:
                    continue
                if not admit(other):
                    continue
                if other_id not in selected:
                    if len(selected) >= self.config.max_nodes:
                        result["truncated"] = True
                        continue
                    selected[other_id] = other
                    queue.append((other, depth + 1))
                if len(edges) < self.config.max_edges:
                    edges[edge.id] = edge
                else:
                    result["truncated"] = True
        # Fill remaining capacity with independent topic matches.
        for kind in PRIORITY:
            for node in grouped[kind]:
                if len(selected) >= self.config.max_nodes:
                    result["truncated"] = True
                    break
                selected[node.id] = node
        result.update(status="matched" if selected else "no-matches", nodes=list(selected.values()), edges=list(edges.values()))
        return result
