"""Independent, explicitly scoped evidence CLI; the frozen root CLI is unchanged."""

import argparse
import json
from pathlib import Path
import sys

from ..errors import ORDiscoveryError
from .evidence import EvidenceClosureService


def parser():
    root = argparse.ArgumentParser(prog="python -m or_discovery.conjectures",
        description="M4.4 Phase 1: read-only evidence closure and deterministic finite-evidence patterns")
    commands = root.add_subparsers(dest="command", required=True)
    evidence = commands.add_parser("evidence", help="inspect, close and verify explicitly selected numerical sources")
    actions = evidence.add_subparsers(dest="action", required=True)
    inspect = actions.add_parser("inspect-report", help="read one scoped PropertyReport without writing files")
    inspect.add_argument("--experiments-root", type=Path, action="append",
                         help="optional explicit stores for full inspection; omitted means report structure only")
    close = actions.add_parser("close", help="validate a complete source closure and exclusively create a NEW output root")
    for command in (inspect, close):
        command.add_argument("--project-id", required=True)
        command.add_argument("--properties-root", required=True, type=Path)
        command.add_argument("--property-id", required=True, action="append")
        command.add_argument("--approved-source-root", required=True, type=Path, action="append")
        command.add_argument("--max-input-bytes", type=int)
        command.add_argument("--max-report-rows", type=int)
    close.add_argument("--experiments-root", required=True, type=Path, action="append",
                       help="repeat for each explicitly permitted ExperimentStore; never searches other directories")
    close.add_argument("--output-root", required=True, type=Path)
    close.add_argument("--research-question", required=True)
    close.add_argument("--project-manifest", type=Path)
    verify = actions.add_parser("verify", help="verify immutable snapshots; explicit source roots additionally enable current-source checks")
    verify.add_argument("--bundle", required=True, type=Path)
    verify.add_argument("--approved-source-root", type=Path, action="append")
    verify.add_argument("--experiments-root", type=Path, action="append")
    patterns = commands.add_parser("patterns", help="deterministic finite-evidence pattern mining")
    mining = patterns.add_subparsers(dest="action", required=True)
    mine = mining.add_parser("mine", help="verify a Phase 1A Bundle and create NEW immutable pattern JSON files")
    mine.add_argument("--bundle", required=True, type=Path)
    mine.add_argument("--output-root", required=True, type=Path)
    mine.add_argument("--varying-axis", action="append", default=[], help="explicit axes for saved parameter-sensitivity reports")
    return root


def _request(args):
    def absolute(path):
        if ".." in path.parts:
            raise ValueError("Source and output paths must not contain parent traversal.")
        if path.drive and not path.is_absolute():
            raise ValueError("Drive-relative paths are ambiguous; provide an absolute local path.")
        # Preserve link components for SourcePolicy; resolve() here would hide them.
        return str(path.absolute())
    request = {"project_id": args.project_id, "properties_root": absolute(args.properties_root),
               "property_ids": args.property_id,
               "approved_source_roots": [absolute(path) for path in args.approved_source_root]}
    request["experiments_roots"] = [absolute(path) for path in (args.experiments_root or [])]
    if args.action == "close":
        request.update(experiments_roots=[absolute(path) for path in args.experiments_root],
                       output_root=absolute(args.output_root), research_question=args.research_question,
                       project_manifest_path=absolute(args.project_manifest) if args.project_manifest else None)
    limits = {}
    if args.max_input_bytes is not None:
        limits["max_total_bytes"] = args.max_input_bytes
    if args.max_report_rows is not None:
        limits["max_report_rows"] = args.max_report_rows
    if limits:
        request["limits"] = limits
    return request


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    try:
        if args.command == "patterns":
            from .patterns import MathematicalPatternMiner
            result = MathematicalPatternMiner().save(args.bundle, args.output_root, {"varying_axes": args.varying_axis})
            print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
            return 0 if result["status"] == "passed" else 2
        service = EvidenceClosureService()
        if args.action == "close":
            result = service.collect(_request(args))
        elif args.action == "inspect-report":
            result = service.inspect_report(_request(args))
        else:
            result = service.revalidate(args.bundle, approved_source_roots=args.approved_source_root,
                                        experiments_roots=args.experiments_root)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
        valid = result.get("completeness") == "complete_for_explicit_request" and result.get("freshness") == "current"
        if args.action == "inspect-report" and result.get("inspection_scope") == "report_structure_only" and not result.get("errors"):
            # Reading a report structure is not a validated experiment closure.
            valid = True
        if not valid:
            print("error: evidence is partial, failed, stale or current-source validation was not authorized; inspect the structured result.", file=sys.stderr)
        return 0 if valid else 2
    except (ValueError, OSError, TypeError, KeyError, ORDiscoveryError) as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 2
