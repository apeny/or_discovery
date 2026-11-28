"""Self-contained, versioned research records with exclusive JSON saving."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from . import __version__
from .llm import ChatMessage, LLMResponse
from .models import ResearchProject
from .storage import write_json_new

WORKFLOW_VERSION = "csv-research-v1"
LIMITATIONS = [
    "Mock replies are deterministic echoes, not independently generated research conclusions.",
    "Descriptive statistics do not establish causality or solve an optimization problem.",
]


def _aware(value: datetime) -> bool:
    return isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None


@dataclass(slots=True)
class ResearchRecord:
    project: ResearchProject
    dataset_id: str
    question: str
    analysis: dict[str, Any]
    messages: list[ChatMessage]
    response: LLMResponse
    started_at: datetime
    completed_at: datetime
    steps: list[dict[str, str]]
    id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        UUID(self.id)
        if not isinstance(self.question, str) or not self.question.strip():
            raise ValueError("Research question must be non-empty text.")
        if not _aware(self.started_at) or not _aware(self.completed_at) or self.completed_at < self.started_at:
            raise ValueError("Research timestamps must be timezone-aware and ordered.")
        if not isinstance(self.project, ResearchProject):
            raise ValueError("Research record requires a ResearchProject.")
        selected = [asset for asset in self.project.datasets if asset.id == self.dataset_id]
        if len(selected) != 1 or not isinstance(self.analysis, dict):
            raise ValueError("Research record must reference one project dataset and its analysis.")
        asset = selected[0]
        if (
            self.analysis.get("dataset_id") != asset.id
            or self.analysis.get("source_sha256") != asset.sha256
            or self.analysis.get("row_count") != asset.row_count
            or self.analysis.get("column_count") != len(asset.columns)
            or not isinstance(self.analysis.get("columns"), dict)
            or set(self.analysis["columns"]) != set(asset.columns)
        ):
            raise ValueError("Analysis provenance does not match the selected dataset.")
        for key in ("row_count", "column_count", "missing_cells", "invalid_numeric_cells"):
            if type(self.analysis.get(key)) is not int or self.analysis[key] < 0:
                raise ValueError("Analysis counts must be non-negative integers.")
        if (
            not isinstance(self.messages, list) or len(self.messages) != 2
            or any(not isinstance(message, ChatMessage) for message in self.messages)
            or [message.role for message in self.messages] != ["system", "user"]
        ):
            raise ValueError("Research record requires the exact system and user messages.")
        if (
            not isinstance(self.response, LLMResponse) or self.response.provider != "mock"
            or not isinstance(self.response.content, str) or not self.response.content.strip()
            or not isinstance(self.response.model, str) or not self.response.model.strip()
            or not isinstance(self.response.usage, dict)
        ):
            raise ValueError("This research record requires a valid Mock LLM response.")
        if (
            not isinstance(self.steps, list) or any(not isinstance(step, dict) for step in self.steps)
            or [step.get("stage") for step in self.steps] != ["import", "analysis", "llm"]
        ):
            raise ValueError("Research steps must be import, analysis and llm, in order.")
        previous = self.started_at
        for step in self.steps:
            timestamp = datetime.fromisoformat(step["completed_at"])
            if not _aware(timestamp) or not previous <= timestamp <= self.completed_at:
                raise ValueError("Research step timestamps must be ordered and timezone-aware.")
            previous = timestamp
        json.dumps({"analysis": self.analysis, "response": self.response.to_dict()}, allow_nan=False)

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "schema_version": 1, "record_type": "research_run",
            "workflow_version": WORKFLOW_VERSION, "application_version": __version__,
            "id": self.id, "status": "completed", "question": self.question,
            "started_at": self.started_at.isoformat(), "completed_at": self.completed_at.isoformat(),
            "project": self.project.to_dict(), "dataset_id": self.dataset_id,
            "analysis": self.analysis,
            "interaction": {
                "messages": [{"role": message.role, "content": message.content} for message in self.messages],
                "response": self.response.to_dict(),
            },
            "steps": self.steps, "limitations": list(LIMITATIONS),
        }
        # A record snapshot must not share mutable lists/dicts with its caller.
        return json.loads(json.dumps(payload, ensure_ascii=False, allow_nan=False))

    @classmethod
    def from_dict(cls, data: object) -> ResearchRecord:
        try:
            if (
                not isinstance(data, dict) or type(data.get("schema_version")) is not int
                or data["schema_version"] != 1 or data.get("record_type") != "research_run"
                or data.get("workflow_version") != WORKFLOW_VERSION or data.get("status") != "completed"
            ):
                raise ValueError("Unsupported research record schema.")
            interaction = data["interaction"]
            response = interaction["response"]
            return cls(
                id=data["id"], project=ResearchProject.from_dict(data["project"]),
                dataset_id=data["dataset_id"], question=data["question"], analysis=data["analysis"],
                messages=[ChatMessage(item["role"], item["content"]) for item in interaction["messages"]],
                response=LLMResponse(content=response["content"], model=response["model"], provider=response["provider"], usage=response.get("usage", {})),
                started_at=datetime.fromisoformat(data["started_at"]),
                completed_at=datetime.fromisoformat(data["completed_at"]), steps=data["steps"],
            )
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ValueError("Invalid or unsupported research record.") from None


def save_record(path: str | Path, record: ResearchRecord) -> Path:
    payload = record.to_dict()
    ResearchRecord.from_dict(payload)  # Recheck mutable values before persistence.
    return write_json_new(path, payload)


def read_record(path: str | Path) -> ResearchRecord:
    return ResearchRecord.from_dict(json.loads(Path(path).expanduser().read_text(encoding="utf-8-sig")))

