"""Command-line entry point. Output is JSON except for help and errors."""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import sys
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .config import Settings
from .errors import ORDiscoveryError
from .ingest import import_dataset
from .llm import ChatMessage, create_adapter
from .models import ResearchProject
from .storage import read_project, write_json_new
from .libraries.cli import configure_parser, execute_library
from .agent_cli import configure_parser as configure_agent_parser, execute_agent
from .knowledge_graph.cli import configure_parser as configure_graph_parser, execute_graph


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="or-discovery", description="OR-Discovery MVP: projects, datasets and LLMs")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--env-file", type=Path, default=Path(".env"), help="dotenv path (default: .env in current directory)")
    commands = parser.add_subparsers(dest="command")
    configure_parser(commands)
    configure_agent_parser(commands)
    configure_graph_parser(commands)
    commands.add_parser("doctor", help="show Python, safe configuration and optional dependency status")
    llm = commands.add_parser("llm", help="request a text completion (Mock by default)")
    llm.add_argument("--prompt", required=True)
    llm.add_argument("--system", help="optional system instruction")
    projects = commands.add_parser("project", help="create or inspect a project manifest")
    actions = projects.add_subparsers(dest="action", required=True)
    create = actions.add_parser("create", help="create a new project JSON; existing outputs are refused")
    create.add_argument("name")
    create.add_argument("--description", default="")
    create.add_argument("--output", type=Path, required=True)
    show = actions.add_parser("show", help="read a project manifest")
    show.add_argument("path", type=Path)
    ingest = commands.add_parser("import", help="inspect CSV, PDF or Parquet and emit an asset manifest")
    ingest.add_argument("path", type=Path)
    ingest.add_argument("--name")
    ingest.add_argument("--encoding", default="utf-8-sig", help="CSV text encoding")
    ingest.add_argument("--delimiter", default=",", help="CSV delimiter")
    ingest.add_argument("--project", type=Path, help="attach the asset to this input project")
    ingest.add_argument("--output", type=Path, help="save to a NEW JSON file; otherwise only print JSON")
    return parser


def _emit(payload: dict[str, Any], output: Path | None = None) -> None:
    if output is not None:
        write_json_new(output, payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        if args.command == "graph":
            _emit(execute_graph(args))
        elif args.command == "agent":
            _emit(execute_agent(args))
        elif args.command == "library":
            _emit(execute_library(args))
        elif args.command == "doctor":
            settings = Settings.from_env(args.env_file)
            _emit({
                "version": __version__, "python": platform.python_version(),
                "executable": sys.executable, "cwd": str(Path.cwd()),
                "llm": settings.safe_dict(),
                "optional_dependencies": {module: importlib.util.find_spec(module) is not None for module in ("pypdf", "pyarrow")},
            })
        elif args.command == "llm":
            settings = Settings.from_env(args.env_file)
            messages = [ChatMessage("system", args.system)] if args.system else []
            messages.append(ChatMessage("user", args.prompt))
            _emit(create_adapter(settings).complete(messages).to_dict())
        elif args.command == "project":
            if args.action == "create":
                _emit(ResearchProject(args.name, args.description).to_dict(), args.output)
            else:
                _emit(read_project(args.path).to_dict())
        elif args.command == "import":
            asset = import_dataset(args.path, name=args.name, encoding=args.encoding, delimiter=args.delimiter)
            if args.project:
                project = read_project(args.project)
                project.add_dataset(asset)
                payload = project.to_dict()
            else:
                payload = asset.to_dict()
            _emit(payload, args.output)
        return 0
    except FileExistsError as exc:
        print(f"error: refusing to overwrite existing output: {exc.filename}", file=sys.stderr)
    except (ORDiscoveryError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
    return 2

