"""One immutable JSON record per normalized resource name; no silent updates."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unicodedata

from ..errors import ORDiscoveryError
from ..storage import write_json_new
from .models import LibraryResource, RESOURCE_TYPES


class ResourceNotFound(ORDiscoveryError):
    pass


def _key(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Resource name must be non-empty text.")
    normalized = unicodedata.normalize("NFC", name).casefold()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class LibraryRegistry:
    def __init__(self, directory: str | Path = ".or-discovery/library-registry") -> None:
        self.directory = Path(directory).expanduser()

    def register(self, resource: LibraryResource) -> LibraryResource:
        # Revalidate mutable list fields and detach the persisted snapshot.
        snapshot = LibraryResource.from_dict(resource.to_dict())
        write_json_new(self.directory / (_key(snapshot.name) + ".json"), snapshot.to_dict())
        return snapshot

    def _read(self, path: Path) -> LibraryResource:
        if path.is_symlink():
            raise ValueError("Registry records must not be symbolic links.")
        item = LibraryResource.from_dict(json.loads(path.read_text(encoding="utf-8-sig")))
        if path.stem != _key(item.name):
            raise ValueError("Registry filename does not match its resource name.")
        return item

    def get(self, name: str) -> LibraryResource:
        path = self.directory / (_key(name) + ".json")
        if not path.is_file():
            raise ResourceNotFound(f"Resource is not registered: {name}")
        return self._read(path)

    def list(self) -> list[LibraryResource]:
        if not self.directory.exists():
            return []
        return sorted((self._read(path) for path in self.directory.glob("*.json")), key=lambda r: r.name.casefold())

    def search(self, *, domain: str | None = None, resource_type: str | None = None) -> list[LibraryResource]:
        if resource_type is not None and resource_type not in RESOURCE_TYPES:
            raise ValueError("Unknown resource type filter.")
        return [item for item in self.list() if
                (domain is None or domain.casefold() in {tag.casefold() for tag in item.domain})
                and (resource_type is None or item.resource_type == resource_type)]

