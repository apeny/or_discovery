"""Thin graph commands; the original agent and library CLIs stay unchanged."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..agent_models import ContextBudget
from ..config import Settings
from ..libraries.registry import LibraryRegistry
from ..research_agent import ResearchAgent
from ..research_memory import ResearchMemory
from ..storage import read_project
from .integration import GraphContextBuilder, GraphResearchCritic
from .library_import import LibraryGraphImporter
from .models import GraphEdge, GraphNode, NODE_TYPES, RELATION_TYPES
from .retrieval import RetrievalConfig
from .store import GraphStore


def configure_parser(commands):
    graph = commands.add_parser("graph", help="project-scoped SQLite research evidence graph; edges are not proofs")
    graph.add_argument("--db", type=Path, default=Path(".or-discovery/knowledge.sqlite3"))
    actions = graph.add_subparsers(dest="graph_action", required=True)
    parsers = []

    def action(name, help, *, scoped=True):
        parser = actions.add_parser(name, help=help)
        if scoped:
            parser.add_argument("--project-id", required=True)
        parsers.append(parser)
        return parser

    action("init", "create a NEW graph database", scoped=False)
    action("stats", "count records and evidence categories for one project")
    for name in ("list", "search"):
        parser = action(name, "list or filter bounded node results")
        parser.add_argument("--type", dest="node_type", choices=NODE_TYPES)
        parser.add_argument("--domain")
        parser.add_argument("--limit", type=int, default=20)
        parser.add_argument("--offset", type=int, default=0)
        if name == "search":
            parser.add_argument("--keyword", "--query", dest="keyword")
    show = action("show", "show a node, optionally query its explicit typed links")
    show.add_argument("node_id")
    show.add_argument("--related", choices=("definitions", "papers", "conjectures"))
    show.add_argument("--limit", type=int, default=20)
    neighbors = action("neighbors", "bounded sourced relationships and adjacent nodes")
    neighbors.add_argument("node_id")
    neighbors.add_argument("--relation", choices=RELATION_TYPES)
    neighbors.add_argument("--direction", choices=("in", "out", "both"), default="both")
    neighbors.add_argument("--type", dest="node_type", choices=NODE_TYPES)
    neighbors.add_argument("--limit", type=int, default=20)
    path = action("path", "bounded simple paths; associations do not prove conclusions")
    path.add_argument("start_id")
    path.add_argument("end_id")
    path.add_argument("--max-depth", type=int, default=3)
    path.add_argument("--max-visited", type=int, default=500)
    path.add_argument("--limit", type=int, default=3)
    path.add_argument("--direction", choices=("in", "out", "both"), default="both")
    imported = action("import-library", "pin an actual Lean index and link it to a project", scoped=False)
    imported.add_argument("name")
    imported.add_argument("--project", required=True, type=Path)
    imported.add_argument("--registry", type=Path, default=Path(".or-discovery/library-registry"))
    imported.add_argument("--index-file", type=Path)
    snapshots = action("snapshots", "inspect immutable project/resource versions")
    snapshots.add_argument("--library-id")
    snapshots.add_argument("--limit", type=int, default=20)
    state = action("check-snapshot", "check pinned source hashes, index and registry metadata")
    state.add_argument("snapshot_id")
    state.add_argument("--registry", type=Path)
    for name in ("add-node", "add-edge"):
        parser = action(name, "append explicit sourced JSON; no automatic evidence promotion")
        parser.add_argument("--file", required=True, type=Path)
    ask = action("ask", "use the frozen ResearchAgent with optional graph context and critic", scoped=False)
    ask.add_argument("session_id")
    ask.add_argument("--memory", type=Path, default=Path(".or-discovery/research-memory"))
    ask.add_argument("--question", required=True)
    ask.add_argument("--project-id")
    ask.add_argument("--max-context-chars", type=int, default=24000)
    ask.add_argument("--max-source-chars", type=int, default=6000)
    ask.add_argument("--max-history-turns", type=int, default=8)
    ask.add_argument("--graph-limit", type=int, default=8)
    ask.add_argument("--graph-depth", type=int, default=1)
    ask.add_argument("--graph-max-edges", type=int, default=16)
    ask.add_argument("--domain")
    ask.add_argument("--snapshot", action="append", default=[])
    ask.add_argument("--no-graph", action="store_true")
    for parser in parsers:
        parser.add_argument("--db", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS)


def serializable(value):
    if isinstance(value, (GraphNode, GraphEdge)):
        return value.to_dict()
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(item) for item in value]
    return value


def execute_graph(args):
    store = GraphStore(args.db)
    action = args.graph_action
    if action == "init":
        store.initialize()
        return {"db": str(store.path), "schema_version": 1, "created": True}
    if action == "import-library":
        project = read_project(args.project)
        registry = LibraryRegistry(args.registry)
        registry.get(args.name)  # Reject an unknown resource before creating a DB.
        if not store.path.exists():
            store.initialize()
        return LibraryGraphImporter(store, registry).import_library(project, args.name, index_file=args.index_file)
    if action == "ask":
        config = RetrievalConfig(enabled=not args.no_graph, max_nodes=args.graph_limit, max_edges=args.graph_max_edges,
                                 max_depth=args.graph_depth, domain=args.domain, snapshot_ids=tuple(args.snapshot))
        budget = ContextBudget(args.max_context_chars, args.max_source_chars, args.max_history_turns)
        agent = ResearchAgent(ResearchMemory(args.memory), settings=Settings.from_env(args.env_file),
                              context_builder=GraphContextBuilder(store, budget, config=config), critic=GraphResearchCritic())
        return agent.ask(args.session_id, args.question, project_id=args.project_id).to_dict()
    project_id = args.project_id
    if action == "stats":
        return store.stats(project_id)
    if action in {"list", "search"}:
        nodes = store.search(project_id, keyword=getattr(args, "keyword", None), node_type=args.node_type, domain=args.domain, limit=args.limit, offset=args.offset)
        return {"project_id": project_id, "count": len(nodes), "nodes": serializable(nodes), "limit": args.limit, "offset": args.offset}
    if action == "show":
        node = store.get_node(project_id, args.node_id)
        related = []
        if args.related:
            query = {"definitions": store.definitions_for_theorem, "papers": store.papers_for_algorithm, "conjectures": store.conjectures_for_question}[args.related]
            related = query(project_id, args.node_id, limit=args.limit)
        return {"node": node.to_dict(), "related": serializable(related), "formal_verification": False}
    if action == "neighbors":
        return serializable(store.neighbors(project_id, args.node_id, relation=args.relation, direction=args.direction, node_type=args.node_type, limit=args.limit))
    if action == "path":
        return store.find_paths(project_id, args.start_id, args.end_id, max_depth=args.max_depth, limit=args.limit, direction=args.direction, max_visited=args.max_visited)
    if action == "snapshots":
        snapshots = store.snapshots(project_id, library_id=args.library_id, limit=args.limit)
        return {"project_id": project_id, "count": len(snapshots), "snapshots": snapshots}
    if action == "check-snapshot":
        return LibraryGraphImporter(store, LibraryRegistry(args.registry) if args.registry else None).check_snapshot(project_id, args.snapshot_id)
    if action in {"add-node", "add-edge"}:
        payload = json.loads(args.file.read_text(encoding="utf-8-sig"))
        record = GraphNode.from_dict(payload) if action == "add-node" else GraphEdge.from_dict(payload)
        if record.project_id != project_id:
            raise ValueError("JSON record does not belong to the requested project.")
        (store.add_node if action == "add-node" else store.add_edge)(record)
        return record.to_dict()
    raise ValueError("Unknown graph action.")
