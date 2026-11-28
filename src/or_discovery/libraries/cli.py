"""The library command group, attached to the existing CLI with one branch."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import errno
import json
from pathlib import Path
from typing import Any

from ..storage import write_json_new
from .adapters import get_adapter
from .adapters.lean_adapter import LeanAdapter
from .discovery import discover_local
from .models import LibraryResource, RESOURCE_TYPES
from .registry import LibraryRegistry


def configure_parser(commands: Any) -> None:
    library = commands.add_parser("library", help="register, inspect and retrieve external research resources")
    library.add_argument("--registry", type=Path, default=Path(".or-discovery/library-registry"), help="local immutable registry directory")
    actions = library.add_subparsers(dest="library_action", required=True)
    parsers = [actions.add_parser("list", help="list registered resources")]
    show = actions.add_parser("show", help="show metadata and license review status")
    show.add_argument("name")
    parsers.append(show)
    search = actions.add_parser("search", help="filter resource metadata by domain and type")
    search.add_argument("--domain")
    search.add_argument("--type", dest="resource_type", choices=RESOURCE_TYPES)
    parsers.append(search)
    register = actions.add_parser("register", help="register an explicit JSON metadata file without installing code")
    register.add_argument("--file", type=Path, required=True)
    parsers.append(register)
    discover = actions.add_parser("discover", help="propose local metadata through static file inspection")
    discover.add_argument("path", type=Path)
    parsers.append(discover)
    retrieve = actions.add_parser("retrieve", help="retrieve local source/document excerpts by keyword")
    retrieve.add_argument("name")
    retrieve.add_argument("--query", required=True)
    retrieve.add_argument("--limit", type=int, default=10)
    retrieve.add_argument("--include-experimental", action="store_true")
    parsers.append(retrieve)
    index = actions.add_parser("index", help="export a NEW provenance-bearing source index JSON")
    index.add_argument("name")
    index.add_argument("--output", required=True, type=Path)
    index.add_argument("--include-experimental", action="store_true")
    parsers.append(index)
    for parser in parsers:
        parser.add_argument("--registry", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS)


def execute_library(args: argparse.Namespace) -> dict[str, Any]:
    registry = LibraryRegistry(args.registry)
    action = args.library_action
    if action in {"list", "search"}:
        resources = registry.list() if action == "list" else registry.search(domain=args.domain, resource_type=args.resource_type)
        return {"count": len(resources), "resources": [item.to_dict() for item in resources]}
    if action == "register":
        resource = LibraryResource.from_dict(json.loads(args.file.read_text(encoding="utf-8-sig")))
        return registry.register(resource).to_dict()
    if action == "show":
        return registry.get(args.name).to_dict()
    if action == "discover":
        return discover_local(args.path)
    resource = registry.get(args.name)
    adapter = get_adapter(resource)
    if args.include_experimental:
        if not isinstance(adapter, LeanAdapter):
            raise ValueError("Experimental Lean source selection only applies to LeanAdapter.")
        adapter = LeanAdapter(resource, include_experimental=True)
    if action == "retrieve":
        items = adapter.search(args.query, limit=args.limit)
        return {"resource": resource.name, "count": len(items), "adapter_capabilities": asdict(adapter.capabilities), "items": [item.to_dict() for item in items]}
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(errno.EEXIST, "Refusing to overwrite an existing index", str(args.output))
    items = adapter.index()
    write_json_new(args.output, {"schema_version": 1, "resource": resource.to_dict(), "adapter_capabilities": asdict(adapter.capabilities), "items": [item.to_dict() for item in items]})
    return {"resource": resource.name, "count": len(items), "output": str(args.output), "adapter_capabilities": asdict(adapter.capabilities)}

