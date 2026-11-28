"""Validated data models and versioned JSON manifests, using only stdlib."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _text(value: object, label: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string.")


def _timestamp(value: datetime) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("created_at must be a timezone-aware datetime.")


def _manifest(data: object) -> dict[str, Any]:
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("Expected a JSON object with schema_version=1.")
    return data


@dataclass(slots=True)
class DatasetAsset:
    name: str
    path: str
    format: str
    size_bytes: int
    sha256: str
    id: str = field(default_factory=lambda: str(uuid4()))
    row_count: int | None = None
    columns: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_now)

    def __post_init__(self) -> None:
        for label in ("id", "name", "path"):
            _text(getattr(self, label), label)
        if self.format not in {"csv", "pdf", "parquet"}:
            raise ValueError("Dataset format must be csv, pdf or parquet.")
        if type(self.size_bytes) is not int or self.size_bytes < 0:
            raise ValueError("size_bytes must be a non-negative integer.")
        if self.row_count is not None and (type(self.row_count) is not int or self.row_count < 0):
            raise ValueError("row_count must be a non-negative integer or null.")
        if not isinstance(self.sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("sha256 must be a lowercase SHA-256 digest.")
        if not isinstance(self.columns, list) or any(not isinstance(c, str) or not c.strip() for c in self.columns):
            raise ValueError("columns must be a list of non-empty names.")
        if len(set(self.columns)) != len(self.columns):
            raise ValueError("Column names must be unique.")
        if not isinstance(self.metadata, dict):
            raise ValueError("metadata must be a JSON object.")
        try:
            json.dumps(self.metadata, allow_nan=False)
        except (TypeError, ValueError):
            raise ValueError("metadata must contain finite JSON-compatible values.") from None
        _timestamp(self.created_at)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "id": self.id,
            "name": self.name,
            "path": self.path,
            "format": self.format,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
            "row_count": self.row_count,
            "columns": list(self.columns),
            "metadata": dict(self.metadata),
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: object) -> DatasetAsset:
        data = _manifest(data)
        try:
            return cls(
                id=data["id"], name=data["name"], path=data["path"], format=data["format"],
                size_bytes=data["size_bytes"], sha256=data["sha256"],
                row_count=data.get("row_count"), columns=data.get("columns", []),
                metadata=data.get("metadata", {}), created_at=datetime.fromisoformat(data["created_at"]),
            )
        except (KeyError, TypeError, ValueError):
            raise ValueError("Invalid DatasetAsset manifest.") from None


@dataclass(slots=True)
class ResearchProject:
    name: str
    description: str = ""
    id: str = field(default_factory=lambda: str(uuid4()))
    datasets: list[DatasetAsset] = field(default_factory=list)
    created_at: datetime = field(default_factory=_now)

    def __post_init__(self) -> None:
        _text(self.id, "id")
        _text(self.name, "name")
        if not isinstance(self.description, str):
            raise ValueError("description must be a string.")
        _timestamp(self.created_at)
        if not isinstance(self.datasets, list) or any(not isinstance(a, DatasetAsset) for a in self.datasets):
            raise ValueError("datasets must be a list of DatasetAsset objects.")
        if len({a.id for a in self.datasets}) != len(self.datasets) or len({a.path for a in self.datasets}) != len(self.datasets):
            raise ValueError("Project contains duplicate datasets.")

    def add_dataset(self, asset: DatasetAsset) -> None:
        if not isinstance(asset, DatasetAsset):
            raise ValueError("Expected a DatasetAsset.")
        if any(existing.id == asset.id or existing.path == asset.path for existing in self.datasets):
            raise ValueError("This dataset is already attached to the project.")
        self.datasets.append(asset)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": 1, "id": self.id, "name": self.name,
            "description": self.description, "created_at": self.created_at.isoformat(),
            "datasets": [asset.to_dict() for asset in self.datasets],
        }

    @classmethod
    def from_dict(cls, data: object) -> ResearchProject:
        data = _manifest(data)
        try:
            if not isinstance(data["datasets"], list):
                raise ValueError("datasets must be a list.")
            return cls(
                id=data["id"], name=data["name"], description=data.get("description", ""),
                created_at=datetime.fromisoformat(data["created_at"]),
                datasets=[DatasetAsset.from_dict(item) for item in data["datasets"]],
            )
        except (KeyError, TypeError, ValueError):
            raise ValueError("Invalid ResearchProject manifest.") from None

