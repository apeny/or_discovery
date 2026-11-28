"""Additive research CLI: python -m or_discovery.research run/show."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .config import Settings
from .errors import ORDiscoveryError
from .records import read_record
from .storage import read_project
from .workflow import run_research


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m or_discovery.research", description="Run and inspect offline CSV research workflows")
    parser.add_argument("--version", action="version", version=f"OR-Discovery research {__version__}")
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    commands = parser.add_subparsers(dest="command")
    run = commands.add_parser("run", help="import CSV, analyze all rows, call Mock and save one research record")
    run.add_argument("csv", type=Path)
    run.add_argument("--question", required=True)
    run.add_argument("--output", type=Path, required=True, help="NEW research record JSON file")
    project_options = run.add_mutually_exclusive_group()
    project_options.add_argument("--project", type=Path, help="existing project manifest, read without modification")
    project_options.add_argument("--project-name", help="name for a new project")
    run.add_argument("--description", default="")
    run.add_argument("--encoding", default="utf-8-sig")
    run.add_argument("--delimiter", default=",")
    show = commands.add_parser("show", help="read and validate a saved research record")
    show.add_argument("path", type=Path)
    return parser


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
        if args.command == "show":
            record = read_record(args.path)
        else:
            settings = Settings.from_env(args.env_file)
            project = read_project(args.project) if args.project is not None else None
            record = run_research(
                args.csv, question=args.question, output=args.output,
                project=project, project_name=args.project_name, description=args.description,
                encoding=args.encoding, delimiter=args.delimiter, settings=settings,
            )
        print(json.dumps(record.to_dict(), ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    except FileExistsError as exc:
        print(f"error: refusing to overwrite existing research record: {exc.filename}", file=sys.stderr)
    except (ORDiscoveryError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

