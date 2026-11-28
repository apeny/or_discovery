"""Versioned metadata; unknown facts never imply permission or execution."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any
from urllib.parse import urlsplit

RESOURCE_TYPES = ("unknown", "python", "lean", "paper", "algorithm-code")
REVIEW_STATUSES = ("unknown", "unreviewed", "reviewed", "execution-approved", "rejected")


@dataclass(frozen=True, slots=True)
class LibraryResource:
    name: str
    description: str = "unknown"
    repository_url: str = "unknown"
    domain: list[str] = field(default_factory=lambda: ["unknown"])
    resource_type: str = "unknown"
    programming_language: str = "unknown"
    runtime: str = "unknown"
    version: str = "unknown"
    commit_hash: str = "unknown"
    license: str = "unknown"
    capabilities: list[str] = field(default_factory=lambda: ["unknown"])
    dependencies: list[str] = field(default_factory=lambda: ["unknown"])
    integration_method: str = "unknown"
    local_path: str = "unknown"
    review_status: str = "unknown"
    security_notes: list[str] = field(default_factory=lambda: ["Execution is disabled by default."])
    license_verified: bool = False
    license_evidence: str = "unknown"
    reuse_permission: str = "unknown"

    def __post_init__(self) -> None:
        for key in ("name", "description", "repository_url", "resource_type", "programming_language", "runtime", "version", "commit_hash", "license", "integration_method", "local_path", "review_status", "license_evidence", "reuse_permission"):
            value = getattr(self, key)
            if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 for c in value):
                raise ValueError(f"{key} must be non-empty text without control characters.")
        if len(self.name) > 128 or self.name != self.name.strip() or self.name in {".", ".."} or any(c in self.name for c in '/\\:'):
            raise ValueError("Invalid resource name.")
        if self.resource_type not in RESOURCE_TYPES or self.review_status not in REVIEW_STATUSES:
            raise ValueError("Invalid resource type or review status.")
        if self.programming_language != "unknown" and self.resource_type in {"lean", "python"}:
            if not self.programming_language.casefold().startswith(self.resource_type):
                raise ValueError("Resource type and known programming language contradict each other.")
        if self.commit_hash != "unknown" and not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", self.commit_hash):
            raise ValueError("commit_hash must be a full lowercase Git hash or unknown.")
        for key in ("domain", "capabilities", "dependencies", "security_notes"):
            values = getattr(self, key)
            if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
                raise ValueError(f"{key} must be a list of non-empty strings.")
        if self.repository_url != "unknown":
            try:
                url = urlsplit(self.repository_url)
                valid = url.scheme in {"https", "http"} and bool(url.hostname) and url.username is None and url.password is None
                _ = url.port
            except ValueError:
                valid = False
            if not valid:
                raise ValueError("repository_url must be an HTTP(S) URL without credentials, or unknown.")
        if type(self.license_verified) is not bool or self.reuse_permission not in {"unknown", "conditional", "restricted"}:
            raise ValueError("Invalid license verification or reuse permission.")
        if self.license.casefold() == "unknown" and (self.license_verified or self.reuse_permission != "unknown"):
            raise ValueError("Unknown licenses cannot be verified or permit reuse.")
        if self.license_verified and self.license_evidence == "unknown":
            raise ValueError("Verified licenses require recorded evidence.")
        if self.reuse_permission == "conditional" and not self.license_verified:
            raise ValueError("Reuse cannot be permitted before license verification.")

    @property
    def reuse_permitted(self) -> bool:
        """Conditional reuse recorded by a reviewer, never unconditional clearance."""
        return self.license_verified and self.reuse_permission == "conditional"

    def to_dict(self) -> dict[str, Any]:
        return {"schema_version": 1, **asdict(self)}

    @classmethod
    def from_dict(cls, data: object) -> LibraryResource:
        try:
            if not isinstance(data, dict):
                raise ValueError("Resource metadata must be a JSON object.")
            payload = dict(data)
            version = payload.pop("schema_version", 1)
            if type(version) is not int or version != 1:
                raise ValueError("Unsupported resource schema.")
            return cls(**payload)
        except (TypeError, ValueError):
            raise ValueError("Invalid LibraryResource metadata or schema.") from None

