"""Explicit provenance and evidence categories, with no trust promotion path."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any
from uuid import uuid4

from ..agent_models import clone, identifier, now, text, timestamp

NODE_TYPES = ("ResearchQuestion", "MathematicalModel", "Definition", "Theorem", "Algorithm", "Paper", "Library", "Experiment", "Conjecture")
RELATION_TYPES = ("contains", "imports", "references", "cites", "related_to", "tested_by", "supports")
EVIDENCE_LEVELS = ("source_declared", "static_indexed", "experimentally_observed", "literature_reported", "human_asserted", "formally_verified")


class EvidencePolicyError(ValueError):
    pass


def bounded(value: int, label: str, minimum: int = 1, maximum: int = 100) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{label} must be an integer in [{minimum}, {maximum}].")
    return value


def evidence(value: str) -> None:
    if value not in EVIDENCE_LEVELS:
        raise ValueError("Unknown evidence category.")
    if value == "formally_verified":
        raise EvidencePolicyError("No trusted formal verifier is configured in this milestone; formally_verified is reserved and cannot be asserted.")


@dataclass(frozen=True, slots=True)
class Provenance:
    source_id: str
    path: str = "unknown"
    sha256: str = "unknown"
    repository_url: str = "unknown"
    commit_hash: str = "unknown"
    locator: str = "unknown"
    license: str = "unknown"
    source_url: str = "unknown"

    def __post_init__(self):
        for label in self.__dataclass_fields__:
            text(getattr(self, label), label)
        if self.source_id == "unknown" or (self.locator == self.path == self.source_url == "unknown"):
            raise ValueError("Provenance needs an identified source and a path, citation or locator.")
        if self.sha256 != "unknown" and not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("Invalid source SHA-256.")
        if self.commit_hash != "unknown" and not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", self.commit_hash):
            raise ValueError("Invalid source commit hash.")


def common(record) -> None:
    identifier(record.id)
    identifier(record.project_id)
    timestamp(record.created_at)
    evidence(record.evidence_level)
    if not isinstance(record.sources, list) or not record.sources or any(not isinstance(source, Provenance) for source in record.sources):
        raise ValueError("Every graph record needs explicit provenance.")
    if not isinstance(record.metadata, dict):
        raise ValueError("Graph metadata must be an object.")
    clone(record.metadata)
    if any(record.metadata.get(key) is True for key in ("formal_verification", "relationship_is_proof", "relationships_are_proofs")):
        raise EvidencePolicyError("Graph metadata cannot assert proof verification or turn relationships into proofs.")
    if "evidence_level" in record.metadata and record.metadata["evidence_level"] != record.evidence_level:
        raise ValueError("Metadata cannot override the explicit evidence category.")


@dataclass(frozen=True, slots=True)
class GraphNode:
    project_id: str
    node_type: str
    title: str
    sources: list[Provenance]
    evidence_level: str
    content: str = ""
    domain: list[str] = field(default_factory=lambda: ["unknown"])
    proof_status: str = "unknown"
    snapshot_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=now)

    def __post_init__(self):
        common(self)
        if self.node_type not in NODE_TYPES:
            raise ValueError("Unknown graph node type.")
        text(self.title, "node title")
        if not isinstance(self.content, str) or len(self.content) > 100000:
            raise ValueError("Node content must be text of at most 100000 characters.")
        if not isinstance(self.domain, list) or not self.domain or any(not isinstance(v, str) or not v.strip() for v in self.domain):
            raise ValueError("Node domains must be a non-empty list of text tags.")
        if self.proof_status == "verified" or self.metadata.get("formal_verification") is True:
            raise EvidencePolicyError("Unverified material cannot enter formal theorem knowledge.")
        if self.proof_status not in {"unknown", "not-applicable", "not-checked", "contains-placeholder", "axiom"}:
            raise ValueError("Unknown proof status.")
        if "proof_status" in self.metadata and self.metadata["proof_status"] != self.proof_status:
            raise ValueError("Metadata cannot override the explicit proof status.")
        if self.snapshot_id is not None:
            identifier(self.snapshot_id)

    def to_dict(self):
        return clone({"schema_version": 1, "record_type": "graph_node", **asdict(self)})

    @classmethod
    def from_dict(cls, value):
        try:
            data = dict(value)
            if type(data.pop("schema_version")) is not int or value["schema_version"] != 1 or data.pop("record_type") != "graph_node":
                raise ValueError("Invalid graph node schema.")
            data["sources"] = [Provenance(**source) for source in data["sources"]]
            return cls(**data)
        except (TypeError, KeyError, ValueError) as exc:
            raise ValueError("Invalid graph node: " + str(exc)) from None


@dataclass(frozen=True, slots=True)
class GraphEdge:
    project_id: str
    source_id: str
    target_id: str
    relation: str
    sources: list[Provenance]
    evidence_level: str
    metadata: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=now)

    def __post_init__(self):
        common(self)
        identifier(self.source_id)
        identifier(self.target_id)
        if self.relation not in RELATION_TYPES:
            raise ValueError("Unknown graph relation type.")

    def to_dict(self):
        return clone({"schema_version": 1, "record_type": "graph_edge", **asdict(self)})

    @classmethod
    def from_dict(cls, value):
        try:
            data = dict(value)
            if type(data.pop("schema_version")) is not int or value["schema_version"] != 1 or data.pop("record_type") != "graph_edge":
                raise ValueError("Invalid graph edge schema.")
            data["sources"] = [Provenance(**source) for source in data["sources"]]
            return cls(**data)
        except (TypeError, KeyError, ValueError) as exc:
            raise ValueError("Invalid graph edge: " + str(exc)) from None
