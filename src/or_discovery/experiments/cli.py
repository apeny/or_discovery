"""Standalone numerical CLI; no modifications to the frozen root CLI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from ..errors import ORDiscoveryError
from ..knowledge_graph.store import GraphStore
from ..optimization.dp import SolverConfig
from ..research_memory import ResearchMemory
from ..storage import read_project
from .engine import ExperimentEngine
from .integration import link_graph, link_research_memory, owned_record
from .storage import ExperimentStore


def parser():
    root = argparse.ArgumentParser(prog="python -m or_discovery.experiments", description="M4 finite inventory DP and reproducible numerical experiments")
    root.add_argument("--root", type=Path, default=Path(".or-discovery/optimization-experiments"))
    commands = root.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="solve one explicit configuration and save a NEW numerical record")
    run.add_argument("--config", type=Path, required=True)
    run.add_argument("--experiment-id")
    batch = commands.add_parser("batch", help="validate and run a bounded Cartesian parameter grid")
    batch.add_argument("--base", type=Path, required=True)
    batch.add_argument("--grid", type=Path, required=True)
    batch.add_argument("--max-runs", type=int, default=100)
    batch.add_argument("--batch-id")
    for command in (run, batch):
        command.add_argument("--project", type=Path)
        command.add_argument("--solver-config", type=Path)
        command.add_argument("--seed", type=int)
    show = commands.add_parser("show")
    show.add_argument("experiment_id")
    show.add_argument("--project-id")
    listed = commands.add_parser("list")
    listed.add_argument("--project-id")
    listed.add_argument("--limit", type=int, default=100)
    batch_show = commands.add_parser("batch-show")
    batch_show.add_argument("batch_id")
    for name, key in (("reproduce", "experiment_id"), ("reproduce-batch", "batch_id")):
        command = commands.add_parser(name)
        command.add_argument(key)
        command.add_argument("--allow-code-change", action="store_true")
    for name, key in (("export", "experiment_id"), ("export-batch", "batch_id")):
        command = commands.add_parser(name)
        command.add_argument(key)
        command.add_argument("--output", type=Path, required=True)
    compare = commands.add_parser("compare")
    compare.add_argument("experiment_ids", nargs="+")
    compare.add_argument("--output", type=Path)
    link = commands.add_parser("link", help="explicitly append numerical evidence to Research Memory and/or a chosen graph")
    link.add_argument("experiment_id")
    link.add_argument("--memory", type=Path)
    link.add_argument("--session-id")
    link.add_argument("--graph-db", type=Path)
    for command in commands.choices.values():
        command.add_argument("--root", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    return root


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    engine = ExperimentEngine(ExperimentStore(args.root))
    try:
        command = args.command
        if command in {"run", "batch"}:
            config = SolverConfig.from_dict(read_json(args.solver_config)) if args.solver_config else SolverConfig()
            project = read_project(args.project) if args.project else None
            options = dict(solver_config=config, project=project, random_seed=args.seed)
            if command == "run":
                payload = engine.run(read_json(args.config), experiment_id=args.experiment_id, **options).to_dict()
            else:
                payload = engine.run_grid(read_json(args.base), read_json(args.grid), max_runs=args.max_runs, batch_id=args.batch_id, **options)
        elif command == "show":
            payload = engine.store.load(args.experiment_id, project_id=args.project_id).to_dict()
        elif command == "list":
            records = engine.store.list(project_id=args.project_id, limit=args.limit)
            payload = {"count": len(records), "experiments": [record.to_dict() for record in records]}
        elif command == "batch-show":
            payload = engine.store.load_batch(args.batch_id)
        elif command == "reproduce":
            payload = engine.reproduce(args.experiment_id, allow_code_change=args.allow_code_change)
        elif command == "reproduce-batch":
            payload = engine.reproduce_batch(args.batch_id, allow_code_change=args.allow_code_change)
        elif command == "export":
            payload = engine.export(args.experiment_id, args.output)
        elif command == "export-batch":
            payload = engine.export_batch(args.batch_id, args.output)
        elif command == "compare":
            payload = engine.compare(args.experiment_ids)
            if args.output:
                payload["export"] = engine.export_comparison(args.experiment_ids, args.output)
        elif command == "link":
            if bool(args.memory) != bool(args.session_id) or (not args.memory and not args.graph_db):
                raise ValueError("Choose --memory with --session-id, and/or an explicit --graph-db.")
            owned_record(engine, args.experiment_id)
            payload = {"experiment_id": args.experiment_id, "formal_verification": False}
            if args.memory:
                payload["research"] = link_research_memory(engine, args.experiment_id, ResearchMemory(args.memory), args.session_id)
            if args.graph_db:
                graph = GraphStore(args.graph_db)
                if not graph.path.exists():
                    graph.initialize()
                payload["graph"] = link_graph(engine, args.experiment_id, graph)
        else:
            raise ValueError("Unknown numerical command.")
        print(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))
        if command == "batch" and payload["status"] != "completed":
            print("error: batch contains failed cases; inspect the saved manifest.", file=sys.stderr)
            return 2
        if command in {"reproduce", "reproduce-batch"} and not payload["matches"]:
            return 2
        return 0
    except (ORDiscoveryError, OSError, ValueError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
