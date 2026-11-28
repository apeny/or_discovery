"""Independent session/turn schemas. Legacy CSV ResearchRecord v1 stays intact."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any
from uuid import UUID, uuid4

from .errors import ORDiscoveryError
from .llm import ChatMessage, LLMResponse
from .models import ResearchProject


class ContextBudgetExceeded(ORDiscoveryError):
    """Mandatory messages cannot fit; the model must not be called."""


class AgentTurnFailed(ORDiscoveryError):
    """A failed turn was persisted; the exception does not expose provider data."""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def identifier(value: str) -> str:
    if not isinstance(value, str) or str(UUID(value)) != value:
        raise ValueError("Expected a canonical UUID.")
    return value


def timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone.")
    return parsed


def text(value: str, label: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be non-empty text.")


def clone(value: Any) -> Any:
    return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))


def fingerprint(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def message_chars(messages: list[ChatMessage]) -> int:
    """Hard budget counts serialized message roles, content and JSON overhead."""
    return len(json.dumps([{"role": m.role, "content": m.content} for m in messages], ensure_ascii=False))


def _object(data: object, kind: str) -> dict[str, Any]:
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1 or data.get("record_type") != kind:
        raise ValueError(f"Invalid {kind} schema.")
    return data


def validate_response(response: LLMResponse) -> None:
    if not isinstance(response, LLMResponse) or not isinstance(response.usage, dict):
        raise ValueError("Expected an LLMResponse with JSON usage metadata.")
    for label in ("content", "model", "provider"):
        text(getattr(response, label), label)
    clone(response.to_dict())


@dataclass(frozen=True, slots=True)
class ContextBudget:
    max_chars: int = 24000
    max_source_chars: int = 6000
    max_history_turns: int = 8

    def __post_init__(self) -> None:
        for label in ("max_chars", "max_source_chars", "max_history_turns"):
            value = getattr(self, label)
            if type(value) is not int or value < (0 if label == "max_history_turns" else 1):
                raise ValueError("Invalid context budget.")


@dataclass(frozen=True, slots=True)
class FileReference:
    path: str
    sha256: str = "unknown"

    def __post_init__(self) -> None:
        text(self.path, "reference path")
        if self.sha256 != "unknown" and not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("Invalid reference SHA-256.")

    @classmethod
    def from_path(cls, path: str | Path) -> FileReference:
        if not isinstance(path, (str, Path)):
            raise ValueError("Reference path must be text or a Path.")
        source = Path(path).expanduser().resolve()
        try:
            digest = fingerprint(source) if source.is_file() else "unknown"
        except OSError:
            digest = "unknown"
        return cls(str(source), digest)


@dataclass(frozen=True, slots=True)
class LibraryReference:
    name: str
    query: str = ""

    def __post_init__(self) -> None:
        text(self.name, "library name")
        if not isinstance(self.query, str):
            raise ValueError("Library query must be text.")


@dataclass(slots=True)
class ResearchSession:
    project: ResearchProject
    papers: list[FileReference] = field(default_factory=list)
    research_records: list[FileReference] = field(default_factory=list)
    libraries: list[LibraryReference] = field(default_factory=list)
    registry_path: str = "unknown"
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=now)

    def __post_init__(self) -> None:
        identifier(self.id)
        timestamp(self.created_at)
        if not isinstance(self.project, ResearchProject):
            raise ValueError("Session requires a ResearchProject snapshot.")
        for values, expected in ((self.papers, FileReference), (self.research_records, FileReference), (self.libraries, LibraryReference)):
            if not isinstance(values, list) or any(not isinstance(v, expected) for v in values):
                raise ValueError("Invalid session associations.")
        text(self.registry_path, "registry path")

    def to_dict(self) -> dict[str, Any]:
        return clone({"schema_version": 1, "record_type": "research_session", "id": self.id,
                      "created_at": self.created_at, "project": self.project.to_dict(),
                      "papers": [asdict(r) for r in self.papers], "research_records": [asdict(r) for r in self.research_records],
                      "libraries": [asdict(r) for r in self.libraries], "registry_path": self.registry_path})

    @classmethod
    def from_dict(cls, data: object) -> ResearchSession:
        try:
            data = _object(data, "research_session")
            return cls(project=ResearchProject.from_dict(data["project"]), id=data["id"], created_at=data["created_at"],
                       papers=[FileReference(**r) for r in data["papers"]], research_records=[FileReference(**r) for r in data["research_records"]],
                       libraries=[LibraryReference(**r) for r in data["libraries"]], registry_path=data["registry_path"])
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ValueError("Invalid research session.") from None


@dataclass(slots=True)
class ContextSource:
    id: str
    kind: str
    title: str
    content: str = ""
    path: str = "unknown"
    sha256: str = "unknown"
    commit_hash: str = "unknown"
    locator: str = "unknown"
    proof_status: str = "not-applicable"
    license: str = "unknown"
    status: str = "available"
    reason: str = ""
    original_chars: int = 0
    facts: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not re.fullmatch(r"src:[A-Za-z0-9_.:-]+", self.id):
            raise ValueError("Invalid source citation ID.")
        if self.status not in {"available", "included", "truncated", "omitted", "missing", "unreadable", "stale"}:
            raise ValueError("Invalid context source status.")
        if type(self.original_chars) is not int or self.original_chars < 0 or not isinstance(self.content, str):
            raise ValueError("Invalid source content size.")
        clone(self.facts)

    @property
    def used_chars(self) -> int:
        return len(self.content)


@dataclass(slots=True)
class ResearchContext:
    project_id: str
    session_id: str
    question: str
    messages: list[ChatMessage]
    sources: list[ContextSource]
    history: list[dict[str, Any]]
    budget: ContextBudget

    def __post_init__(self) -> None:
        text(self.project_id, "project_id")
        identifier(self.session_id)
        text(self.question, "question")
        if not self.messages or any(not isinstance(m, ChatMessage) for m in self.messages) or self.messages[0].role != "system" or self.messages[-1] != ChatMessage("user", self.question):
            raise ValueError("Invalid research request messages.")
        if any(not isinstance(s, ContextSource) or s.status == "available" for s in self.sources):
            raise ValueError("Context sources must have final selection status.")
        if len({s.id for s in self.sources}) != len(self.sources):
            raise ValueError("Duplicate context source IDs.")
        if self.used_chars > self.budget.max_chars:
            raise ContextBudgetExceeded("Final serialized messages exceed the context character budget.")

    @property
    def used_chars(self) -> int:
        return message_chars(self.messages)

    def to_dict(self) -> dict[str, Any]:
        return clone({"project_id": self.project_id, "session_id": self.session_id, "question": self.question,
                      "messages": [{"role": m.role, "content": m.content} for m in self.messages],
                      "sources": [asdict(s) for s in self.sources], "history": self.history,
                      "budget": asdict(self.budget), "used_chars": self.used_chars,
                      "estimated_tokens": math.ceil(self.used_chars / 4), "token_estimate_is_approximate": True,
                      "token_estimation_method": "ceil(serialized_message_chars/4); heuristic, not a tokenizer"})

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ResearchContext:
        try:
            result = cls(project_id=data["project_id"], session_id=data["session_id"], question=data["question"],
                         messages=[ChatMessage(**m) for m in data["messages"]], sources=[ContextSource(**s) for s in data["sources"]],
                         history=data["history"], budget=ContextBudget(**data["budget"]))
            if data["used_chars"] != result.used_chars or data["token_estimate_is_approximate"] is not True:
                raise ValueError("Invalid context accounting.")
            return result
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ValueError("Invalid research context.") from None


@dataclass(frozen=True, slots=True)
class CriticFinding:
    code: str
    severity: str
    message: str
    reference_ids: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.severity not in {"info", "warning", "error"}:
            raise ValueError("Invalid finding severity.")
        text(self.code, "finding code")
        text(self.message, "finding message")


@dataclass(slots=True)
class Critique:
    verdict: str
    findings: list[CriticFinding]
    recommendation: str

    def __post_init__(self) -> None:
        if self.verdict not in {"pass", "warn", "review-required"} or any(not isinstance(f, CriticFinding) for f in self.findings):
            raise ValueError("Invalid critique.")
        text(self.recommendation, "recommendation")

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "formal_verification": False, "method": "deterministic evidence and answer checks; not a proof checker"}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Critique:
        if data.get("formal_verification") is not False:
            raise ValueError("Rule-based critique is not formal verification.")
        return cls(data["verdict"], [CriticFinding(**f) for f in data["findings"]], data["recommendation"])


@dataclass(slots=True)
class ResearchTurn:
    session_id: str
    project_id: str
    sequence: int
    question: str
    status: str
    started_at: str
    completed_at: str
    id: str = field(default_factory=lambda: str(uuid4()))
    parent_turn_id: str | None = None
    context: ResearchContext | None = None
    response: LLMResponse | None = None
    critique: Critique | None = None
    error: dict[str, Any] | None = None
    path: str = "unknown"
    requested_budget: ContextBudget | None = None

    def __post_init__(self) -> None:
        identifier(self.id)
        identifier(self.session_id)
        if self.parent_turn_id is not None:
            identifier(self.parent_turn_id)
        text(self.project_id, "project_id")
        text(self.question, "question")
        if type(self.sequence) is not int or self.sequence < 1 or timestamp(self.completed_at) < timestamp(self.started_at):
            raise ValueError("Invalid turn sequence or timestamps.")
        if self.context is not None and (self.context.session_id != self.session_id or self.context.project_id != self.project_id or self.context.question != self.question):
            raise ValueError("Context belongs to a different turn or project.")
        if self.requested_budget is None and self.context is not None:
            self.requested_budget = self.context.budget
        if self.requested_budget is not None and not isinstance(self.requested_budget, ContextBudget):
            raise ValueError("Invalid requested context budget.")
        if self.context is not None and self.requested_budget != self.context.budget:
            raise ValueError("Requested and applied context budgets differ.")
        if self.response is not None:
            validate_response(self.response)
        if self.status == "completed":
            if self.context is None or self.response is None or self.critique is None or self.error is not None:
                raise ValueError("Completed turns require context, response and critique.")
        elif self.status != "failed" or not isinstance(self.error, dict):
            raise ValueError("Invalid turn status or failure metadata.")

    def to_dict(self) -> dict[str, Any]:
        return clone({"schema_version": 1, "record_type": "agent_turn", "id": self.id,
                      "session_id": self.session_id, "project_id": self.project_id, "sequence": self.sequence,
                      "parent_turn_id": self.parent_turn_id, "question": self.question, "status": self.status,
                      "started_at": self.started_at, "completed_at": self.completed_at, "path": self.path,
                      "requested_budget": asdict(self.requested_budget) if self.requested_budget else None,
                      "context": self.context.to_dict() if self.context else None,
                      "response": self.response.to_dict() if self.response else None,
                      "critique": self.critique.to_dict() if self.critique else None, "error": self.error})

    @classmethod
    def from_dict(cls, data: object) -> ResearchTurn:
        try:
            d = _object(data, "agent_turn")
            return cls(id=d["id"], session_id=d["session_id"], project_id=d["project_id"], sequence=d["sequence"],
                       question=d["question"], status=d["status"], started_at=d["started_at"], completed_at=d["completed_at"],
                       parent_turn_id=d["parent_turn_id"], path=d["path"], error=d["error"],
                       requested_budget=ContextBudget(**d["requested_budget"]) if d.get("requested_budget") else None,
                       context=ResearchContext.from_dict(d["context"]) if d["context"] else None,
                       response=LLMResponse(**d["response"]) if d["response"] else None,
                       critique=Critique.from_dict(d["critique"]) if d["critique"] else None)
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ValueError("Invalid research turn.") from None


@dataclass(slots=True)
class ExperimentRecord:
    session_id: str
    project_id: str
    hypothesis: str
    method: str
    parameters: dict[str, Any]
    metrics: dict[str, Any]
    result: str
    limitations: list[str]
    seed: int | None = None
    research_record: FileReference | None = None
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=now)

    def __post_init__(self) -> None:
        identifier(self.id)
        identifier(self.session_id)
        timestamp(self.created_at)
        for label in ("project_id", "hypothesis", "method", "result"):
            text(getattr(self, label), label)
        if not isinstance(self.parameters, dict) or not isinstance(self.metrics, dict) or not isinstance(self.limitations, list) or any(not isinstance(v, str) for v in self.limitations):
            raise ValueError("Invalid experiment values.")
        if self.seed is not None and type(self.seed) is not int:
            raise ValueError("Experiment seed must be an integer or null.")
        clone({"parameters": self.parameters, "metrics": self.metrics})

    def to_dict(self) -> dict[str, Any]:
        return clone({"schema_version": 1, "record_type": "research_experiment", **asdict(self)})

    @classmethod
    def from_dict(cls, data: object) -> ExperimentRecord:
        try:
            payload = dict(_object(data, "research_experiment"))
            payload.pop("schema_version")
            payload.pop("record_type")
            if payload["research_record"] is not None:
                payload["research_record"] = FileReference(**payload["research_record"])
            return cls(**payload)
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ValueError("Invalid experiment record.") from None

