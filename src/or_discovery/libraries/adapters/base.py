"""Read-only resource access and an explicit, optional execution capability."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
import hashlib
import os
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

from ...errors import ORDiscoveryError
from ..models import LibraryResource


class UnsupportedCapability(ORDiscoveryError):
    pass


@dataclass(frozen=True, slots=True)
class AdapterCapabilities:
    can_read: bool = True
    can_search: bool = True
    can_execute: bool = False
    can_verify: bool = False


@dataclass(frozen=True, slots=True)
class KnowledgeItem:
    resource_name: str
    kind: str
    name: str
    path: str
    line_start: int
    line_end: int
    text: str
    signature: str
    source_sha256: str
    commit_hash: str
    license: str
    source_url: str
    proof_status: str = "not-applicable"
    surface: str = "unknown"
    truncated: bool = False
    context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ResourceAdapter(ABC):
    suffixes: set[str] = set()
    MAX_FILE_BYTES = 2 * 1024 * 1024
    MAX_ITEM_CHARS = 12000
    SKIP_DIRECTORIES = {".git", ".lake", ".venv", "node_modules", "__pycache__", "build", "dist"}

    def __init__(self, resource: LibraryResource) -> None:
        self.resource = LibraryResource.from_dict(resource.to_dict())

    @property
    def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities()

    def describe(self) -> dict[str, Any]:
        return {"adapter": type(self).__name__, "resource": self.resource.to_dict(), "capabilities": asdict(self.capabilities)}

    def _location(self) -> tuple[Path, Path | None]:
        if self.resource.local_path == "unknown":
            raise ValueError("Resource local_path is unknown; no local source can be read.")
        location = Path(self.resource.local_path).expanduser()
        if not location.exists():
            raise ValueError("Registered local source is unavailable.")
        location = location.resolve()
        return (location, None) if location.is_dir() else (location.parent, location)

    def _path(self, relative: str) -> Path:
        path = Path(relative)
        if path.is_absolute() or path.drive or ".." in path.parts or not path.parts:
            raise ValueError("Source paths must stay inside the registered resource.")
        root, single = self._location()
        candidate = root / path
        for component in [candidate, *candidate.parents]:
            if component == root:
                break
            if component.is_symlink():
                raise ValueError("Symbolic links are not followed in source access.")
        resolved = candidate.resolve(strict=True)
        if not resolved.is_relative_to(root) or (single is not None and resolved != single):
            raise ValueError("Source path escapes the registered resource.")
        if not resolved.is_file():
            raise ValueError("Source path is not a file.")
        return resolved

    def _paths(self) -> list[Path]:
        root, single = self._location()
        if single is not None:
            return [single] if single.suffix.lower() in self.suffixes else []
        paths = []
        for directory, names, files in os.walk(root, followlinks=False):
            names[:] = [name for name in names if name not in self.SKIP_DIRECTORIES and not (Path(directory) / name).is_symlink()]
            for name in files:
                path = Path(directory) / name
                if path.suffix.lower() in self.suffixes and not path.is_symlink():
                    paths.append(path)
        return sorted(paths)

    def _read(self, path: Path) -> str:
        if path.stat().st_size > self.MAX_FILE_BYTES:
            raise ValueError("Source file exceeds the static reader's 2 MiB size limit.")
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            return source.read(self.MAX_FILE_BYTES + 1)

    def read_source(self, relative_path: str) -> str:
        path = self._path(relative_path)
        if path.suffix.lower() not in self.suffixes:
            raise UnsupportedCapability("This adapter does not read that source type.")
        return self._read(path)

    def _item(self, path: Path, *, name: str, kind: str, line_start: int, line_end: int, text: str, signature: str = "", proof_status: str = "not-applicable", surface: str = "unknown", context: dict[str, Any] | None = None, digest: str | None = None) -> KnowledgeItem:
        root, _ = self._location()
        relative = path.relative_to(root).as_posix()
        url = "unknown"
        if self.resource.commit_hash != "unknown" and urlsplit(self.resource.repository_url).hostname == "github.com":
            url = self.resource.repository_url.rstrip("/") + "/blob/" + self.resource.commit_hash + "/" + quote(relative) + f"#L{line_start}"
        return KnowledgeItem(
            resource_name=self.resource.name, kind=kind, name=name, path=relative,
            line_start=line_start, line_end=line_end, text=text[:self.MAX_ITEM_CHARS], signature=signature[:4000],
            source_sha256=digest or hashlib.sha256(path.read_bytes()).hexdigest(),
            commit_hash=self.resource.commit_hash, license=self.resource.license, source_url=url,
            proof_status=proof_status, surface=surface, truncated=len(text) > self.MAX_ITEM_CHARS, context=context or {},
        )

    @abstractmethod
    def index(self) -> list[KnowledgeItem]:
        ...

    def search(self, query: str, *, limit: int = 10) -> list[KnowledgeItem]:
        if not isinstance(query, str) or not query.strip() or type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Search needs non-empty text and a limit between 1 and 100.")
        terms = query.casefold().split()
        ranked = []
        for item in self.index():
            name, signature, text = item.name.casefold(), item.signature.casefold(), item.text.casefold()
            corpus = name + " " + signature + " " + text
            if all(term in corpus for term in terms):
                score = sum(20 * (term in name) + 5 * (term in signature) + (term in text) for term in terms)
                ranked.append((-score, item.path, item.line_start, item))
        return [item for _, _, _, item in sorted(ranked, key=lambda row: row[:3])[:limit]]

    def execute(self, operation: str, *args: Any, **kwargs: Any) -> Any:
        raise UnsupportedCapability(f"{type(self).__name__} does not execute resource code.")


class SourceAdapter(ResourceAdapter):
    """Generic algorithm source, with no language runtime or callable loader."""
    suffixes = {".py", ".lean", ".c", ".cpp", ".h", ".rs", ".jl", ".m", ".md", ".txt"}

    def index(self) -> list[KnowledgeItem]:
        return [self._item(path, name=path.stem, kind="code", line_start=1, line_end=max(1, len((text := self._read(path)).splitlines())), text=text) for path in self._paths()]

