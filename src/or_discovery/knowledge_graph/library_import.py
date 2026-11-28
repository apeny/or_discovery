"""Pin Library Hub's real Lean index, without executing or verifying Lean."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
from uuid import NAMESPACE_URL, uuid5

from ..agent_models import fingerprint, now
from ..libraries.adapters import get_adapter
from ..libraries.adapters.lean_adapter import IMPORTS, LeanAdapter, mask_lean
from ..libraries.models import LibraryResource
from ..libraries.registry import LibraryRegistry, _key
from .models import GraphEdge, GraphNode, Provenance
from .store import GraphConflict, GraphNotFound, GraphStore, encode


def digest(value):
    return hashlib.sha256(encode(value).encode("utf-8")).hexdigest()


def identity(*parts):
    return str(uuid5(NAMESPACE_URL, encode(parts)))


METADATA_FILES = {"LICENSE", "NOTICE", "lean-toolchain", "lakefile.toml", "lake-manifest.json", "CITATION.cff"}


def read_snapshot_file(adapter, relative):
    if relative in METADATA_FILES:
        # Reuse the frozen Hub's guarded path and bounded text reader. Its Lean
        # public read_source intentionally accepts only .lean source files.
        return adapter._read(adapter._path(relative))
    return adapter.read_source(relative)


class LibraryGraphImporter:
    def __init__(self, store: GraphStore, registry: LibraryRegistry | None = None):
        self.store = store
        self.registry = registry

    def import_library(self, project, name, *, index_file=None):
        registry = self.registry or LibraryRegistry()
        resource = registry.get(name)
        if resource.review_status == "rejected":
            raise ValueError("Rejected resources cannot be imported.")
        adapter = get_adapter(resource)
        if not isinstance(adapter, LeanAdapter):
            raise ValueError("This milestone's library graph importer accepts Lean static indexes only; no resource code is executed.")
        items = adapter.index()
        if any(item.proof_status not in {"not-checked", "contains-placeholder", "axiom"} for item in items):
            raise ValueError("A static Lean index cannot assert formal verification.")
        exported_items = [item.to_dict() for item in items]
        index_path, index_file_hash = "unknown", "unknown"
        if index_file is not None:
            path = Path(index_file).expanduser().resolve()
            if path.stat().st_size > 64 * 1024 * 1024:
                raise ValueError("Saved index exceeds the 64 MiB import limit.")
            index_file_hash = fingerprint(path)
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(payload, dict) or payload.get("schema_version") != 1 or payload.get("resource") != resource.to_dict() or payload.get("items") != exported_items:
                raise ValueError("Saved index does not match the real current Library Hub metadata and static source index.")
            if fingerprint(path) != index_file_hash:
                raise ValueError("Index file changed during import.")
            index_path = str(path)

        location = Path(resource.local_path).expanduser().resolve()
        root = location if location.is_dir() else location.parent
        paths = {path.relative_to(root).as_posix() for path in adapter.stable_files()}
        paths.update(item.path for item in items)
        for filename in METADATA_FILES:
            if (root / filename).is_file():
                paths.add(filename)
        manifest, texts = {}, {}
        for relative in sorted(paths):
            raw = read_snapshot_file(adapter, relative)
            manifest[relative] = fingerprint(root / relative)
            if relative.endswith(".lean"):
                texts[relative] = raw
        if any(item.source_sha256 != manifest[item.path] or item.commit_hash != resource.commit_hash or item.license != resource.license for item in items):
            raise ValueError("Source changed while indexing or index provenance contradicts the registry.")

        library_id = "library:" + _key(resource.name)
        version_hash = digest({"resource": resource.to_dict(), "manifest": manifest, "index": exported_items})
        snapshot_id = identity(project.id, library_id, version_hash)
        try:
            existing = self.store.get_snapshot(project.id, snapshot_id)
        except GraphNotFound:
            existing = None
        if existing is not None:
            return self._result(existing, already_present=True)

        created = now()
        library_node_id = identity(project.id, snapshot_id, "library")
        registry_file = registry.directory.resolve() / (_key(resource.name) + ".json")
        snapshot = {
            "schema_version": 1, "id": snapshot_id, "project_id": project.id, "project": project.to_dict(),
            "library_id": library_id, "library_node_id": library_node_id, "resource": resource.to_dict(),
            "registry_path": str(registry.directory.resolve()), "registry_metadata_hash": digest(resource.to_dict()),
            "version_hash": version_hash, "source_manifest": manifest, "index_hash": digest(exported_items),
            "index_path": index_path, "index_file_hash": index_file_hash, "declarations": len(items),
            "created_at": created, "evidence_level": "static_indexed", "formal_verification": False,
            "commit_binding": "Registry-declared commit plus pinned local file hashes; not Git or kernel verification.",
        }
        registry_source = Provenance(source_id=library_id, path=str(registry_file), sha256=fingerprint(registry_file),
                                     repository_url=resource.repository_url, commit_hash=resource.commit_hash,
                                     locator="Library Hub immutable registry record", license=resource.license)

        def source(relative, locator):
            return Provenance(source_id=library_id, path=str(root / relative), sha256=manifest[relative],
                              repository_url=resource.repository_url, commit_hash=resource.commit_hash,
                              locator=locator, license=resource.license)

        nodes = [GraphNode(project_id=project.id, id=library_node_id, node_type="Library", title=resource.name,
                           content=resource.description, domain=list(resource.domain), sources=[registry_source],
                           evidence_level="static_indexed", proof_status="not-checked", snapshot_id=snapshot_id,
                           metadata={"library_id": library_id, "entity_kind": "resource-version", "resource": resource.to_dict()}, created_at=created)]
        edges = []

        def link(first, second, relation, sources, **metadata):
            edges.append(GraphEdge(project_id=project.id, id=identity(snapshot_id, first, second, relation), source_id=first, target_id=second,
                                   relation=relation, sources=sources, evidence_level="static_indexed", created_at=created,
                                   metadata={"snapshot_id": snapshot_id, "relationship_is_proof": False, **metadata}))

        modules = {relative[:-5].replace("/", "."): identity(snapshot_id, "module", relative) for relative in texts}
        for relative, raw in texts.items():
            module_name = relative[:-5].replace("/", ".")
            imports = [name for match in IMPORTS.finditer(mask_lean(raw)) for name in match[1].split()]
            module_source = source(relative, relative + ":module")
            node_id = modules[module_name]
            nodes.append(GraphNode(project_id=project.id, id=node_id, node_type="Library", title=module_name,
                                   content="Source module " + module_name, domain=list(resource.domain), sources=[module_source],
                                   evidence_level="static_indexed", proof_status="not-checked", snapshot_id=snapshot_id, created_at=created,
                                   metadata={"entity_kind": "module", "module_name": module_name, "source_file": relative,
                                             "library_id": library_id, "imports": imports, "unresolved_imports": [name for name in imports if name not in modules]}))
            link(library_node_id, node_id, "contains", [module_source], basis="stable local import closure")
            for match in IMPORTS.finditer(mask_lean(raw)):
                line = raw.count("\n", 0, match.start()) + 1
                for imported in match[1].split():
                    if imported in modules:
                        link(node_id, modules[imported], "imports", [source(relative, f"{relative}:L{line}")], imported_module=imported)

        declarations = []
        for item in items:
            kind = "Theorem" if item.kind in {"theorem", "lemma"} else "Definition"
            declaration_id = identity(snapshot_id, item.path, item.line_start, item.name, item.kind)
            provenance = source(item.path, f"{item.path}:L{item.line_start}-L{item.line_end}")
            metadata = {"library_id": library_id, "declaration_name": item.name, "module_name": item.path[:-5].replace("/", "."),
                        "source_file": item.path, "line_range": [item.line_start, item.line_end], "repository_url": resource.repository_url,
                        "commit_hash": item.commit_hash, "license": item.license, "proof_status": item.proof_status,
                        "evidence_level": "static_indexed", "source_hash": item.source_sha256, "source_url": item.source_url,
                        "kind": item.kind, "signature": item.signature, "scope_context": item.context, "surface": item.surface,
                        "truncated": item.truncated, "knowledge_status": "unverified-source-declaration"}
            node = GraphNode(project_id=project.id, id=declaration_id, node_type=kind, title=item.name,
                             content=item.text, domain=list(resource.domain), sources=[provenance], evidence_level="static_indexed",
                             proof_status=item.proof_status, snapshot_id=snapshot_id, metadata=metadata, created_at=created)
            nodes.append(node)
            declarations.append((node, item))
            link(modules[metadata["module_name"]], node.id, "contains", node.sources, basis="source declaration location")

        # A lexical candidate reference is not an elaborated Lean dependency.
        qualified, local_names = defaultdict(list), defaultdict(list)
        for node, item in declarations:
            if node.node_type == "Definition":
                qualified[item.name].append(node)
                local_names[(item.path, item.name.rsplit(".", 1)[-1])].append(node)
        for node, item in declarations:
            targets = {}
            for token in set(re.findall(r"[^\W\d][\w'.]*", mask_lean(item.signature))):
                candidates = qualified.get(token, []) or local_names.get((item.path, token), [])
                if not candidates:
                    # Same lexical namespace, including definitions in imports.
                    prefix = item.context.get("namespace", "")
                    candidates = qualified.get(prefix + "." + token, []) if prefix else []
                if len(candidates) == 1 and candidates[0].id != node.id:
                    targets[candidates[0].id] = candidates[0]
            for target in list(targets.values())[:50]:
                link(node.id, target.id, "references", node.sources, resolution="lexical-candidate; not Lean elaboration")
        # Recheck all files before the atomic database append.
        if any(fingerprint(root / relative) != expected for relative, expected in manifest.items()):
            raise ValueError("Source files changed before snapshot persistence.")
        try:
            self.store.add_bundle(nodes, edges, snapshot=snapshot)
        except GraphConflict:
            # Concurrent identical imports may reuse the committed version.
            existing = self.store.get_snapshot(project.id, snapshot_id)
            return self._result(existing, already_present=True)
        return self._result(snapshot, already_present=False)

    @staticmethod
    def _result(snapshot, *, already_present):
        return {key: snapshot[key] for key in ("project_id", "library_id", "library_node_id", "declarations")} | {
            "snapshot_id": snapshot["id"], "already_present": already_present, "evidence_level": "static_indexed", "formal_verification": False,
        }

    def check_snapshot(self, project_id, snapshot_id):
        snapshot = self.store.get_snapshot(project_id, snapshot_id)
        resource = LibraryResource.from_dict(snapshot["resource"])
        changes = []
        registry = self.registry or LibraryRegistry(snapshot["registry_path"])
        try:
            current = registry.get(resource.name)
            if digest(current.to_dict()) != snapshot["registry_metadata_hash"]:
                changes.append({"path": str(registry.directory), "reason": "registry-metadata-changed"})
        except Exception as exc:
            changes.append({"path": str(registry.directory), "reason": "registry-unavailable", "error_type": type(exc).__name__})
        adapter = LeanAdapter(resource)
        location = Path(resource.local_path).expanduser().resolve()
        root = location if location.is_dir() else location.parent
        try:
            selected = {path.relative_to(root).as_posix() for path in adapter.stable_files()}
            selected.update(filename for filename in METADATA_FILES if (root / filename).is_file())
            expected_files = set(snapshot["source_manifest"])
            if selected != expected_files:
                changes.append({"path": str(root), "reason": "source-set-changed", "added": sorted(selected - expected_files), "removed": sorted(expected_files - selected)})
        except Exception as exc:
            changes.append({"path": str(root), "reason": "source-selection-unreadable", "error_type": type(exc).__name__})
        for relative, expected in snapshot["source_manifest"].items():
            path = root / relative
            try:
                if not path.is_file():
                    changes.append({"path": relative, "reason": "source-missing"})
                    continue
                read_snapshot_file(adapter, relative)  # Preserve Hub's path/symlink/size guards.
                observed = fingerprint(path)
                if observed != expected:
                    changes.append({"path": relative, "reason": "source-hash-changed", "expected": expected, "observed": observed})
            except Exception as exc:
                changes.append({"path": relative, "reason": "source-unreadable", "error_type": type(exc).__name__})
        if snapshot["index_path"] != "unknown":
            path = Path(snapshot["index_path"])
            try:
                if not path.is_file() or fingerprint(path) != snapshot["index_file_hash"]:
                    changes.append({"path": str(path), "reason": "saved-index-changed-or-missing"})
            except OSError:
                changes.append({"path": str(path), "reason": "saved-index-unreadable"})
        return {"project_id": project_id, "snapshot_id": snapshot_id, "status": "stale" if changes else "current", "changes": changes,
                "evidence_level": "static_indexed", "formal_verification": False}
