"""Thin standalone numerical discovery CLI. The original root CLI is frozen."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

from ..agent_models import fingerprint
from ..errors import ORDiscoveryError
from ..experiments.storage import ExperimentStore
from ..knowledge_graph.store import GraphStore
from ..research_memory import ResearchMemory
from .actions import OptimalActionSetAnalyzer
from .counterexamples import CounterexampleSearch
from .data import PropertyDataExtractor
from .integration import HumanReview, explain_report, link_graph, link_research_memory, owned_report
from .sensitivity import ParameterSensitivityAnalyzer, make_detector
from .storage import PropertyStore


PROPERTY_NAMES = ("monotonicity", "convexity", "submodularity", "supermodularity", "threshold")


def parser():
    root = argparse.ArgumentParser(prog="python -m or_discovery.discovery",
        description="M4.3 actual-point mathematical property checks; numerical evidence only, no theorem generation")
    root.add_argument("--root", type=Path, default=Path(".or-discovery/property-discovery"))
    root.add_argument("--experiments-root", type=Path, default=Path(".or-discovery/optimization-experiments"))
    commands = root.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="extract and audit the FULL reachable value function and saved policy")
    inspect.add_argument("experiment", help="existing ExperimentRecord JSON path or experiment UUID")
    inspect.add_argument("--tables", action="store_true")
    actions = commands.add_parser("optimal-actions", help="recompute every feasible Q-value and save a NEW action analysis")
    actions.add_argument("experiment")
    actions.add_argument("--tolerance", type=float)
    actions.add_argument("--max-evaluations", type=int, default=1000000)
    for name in PROPERTY_NAMES:
        command = commands.add_parser(name, help="check observed stencils and save a NEW numerical report")
        command.add_argument("experiment")
    for name in ("sensitivity", "compare"):
        command = commands.add_parser(name, help="compare explicit parameter points after checking fixed model conditions")
        command.add_argument("experiments", nargs="+")
        command.add_argument("--vary", action="append", required=name == "sensitivity")
        command.add_argument("--property", choices=PROPERTY_NAMES, default="monotonicity")
    for name in (*PROPERTY_NAMES, "sensitivity", "compare"):
        command = commands.choices[name]
        command.add_argument("--axis", type=int, choices=(0, 1), default=0)
        command.add_argument("--tolerance", type=float)
        command.add_argument("--period", type=int, action="append", help="repeat to select observed periods; default: decision periods only, terminal excluded")
        command.add_argument("--max-checks", type=int, default=100000)
        if name in {"monotonicity", "sensitivity", "compare"}:
            command.add_argument("--direction", choices=("nonincreasing", "nondecreasing"), default="nonincreasing")
        if name in {"threshold", "sensitivity", "compare"}:
            command.add_argument("--mode", choices=("order_threshold", "own_order", "cross_substitution", "cross_complement"), default="order_threshold")
    counterexamples = commands.add_parser("counterexamples", help="find/minimize witnesses among actually checked rows")
    counterexamples.add_argument("property_id", help="saved report UUID or report JSON path")
    counterexamples.add_argument("--limit", type=int, default=20)
    counterexamples.add_argument("--shrink", action="store_true")
    report = commands.add_parser("report", help="show a saved report, or list report summaries")
    report.add_argument("property_id", nargs="?")
    report.add_argument("--limit", type=int, default=100)
    link = commands.add_parser("link", help="explicit Research Memory association; KG additionally requires concrete human review")
    link.add_argument("property_id")
    link.add_argument("--memory", type=Path)
    link.add_argument("--session-id")
    link.add_argument("--explain", action="store_true", help="ask the existing Research Agent using offline Mock")
    link.add_argument("--graph-db", type=Path)
    link.add_argument("--review-file", type=Path, help="human approval JSON bound to this report's file SHA256")
    for command in commands.choices.values():
        command.add_argument("--root", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS)
        command.add_argument("--experiments-root", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    return root


def extract(reference, args):
    path = Path(reference).expanduser()
    if not path.is_file():
        path = ExperimentStore(args.experiments_root).path(reference)
    return PropertyDataExtractor().from_file(path)


def get_report(store, reference):
    path = Path(reference).expanduser()
    return store.read(path) if path.is_file() else store.load(reference)


def options(args, property_type):
    result = {"axis": args.axis, "tolerance": args.tolerance, "periods": args.period, "max_checks": args.max_checks}
    if property_type == "monotonicity":
        result["direction"] = args.direction
    if property_type == "threshold":
        result["mode"] = args.mode
    return result


def persist(store, report):
    path = store.save(report)
    return {"property_id": report.property_id, "status": report.status, "artifact_path": str(path),
            "artifact_sha256": fingerprint(path), "formal_verification": False, "report": report.to_dict()}


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    store = PropertyStore(args.root)
    try:
        command = args.command
        if command == "inspect":
            data = extract(args.experiment, args)
            payload = {"experiment_id": data.experiment_id, "model_id": data.model_id, "model_hash": data.model_hash,
                "sources": data.source, "data_hash": data.data_hash, "parameters": data.parameters,
                "demand_distribution": data.demand_distribution, "demand_moments": data.demand_moments(),
                "horizon": data.horizon, "state_space": data.state_space, "action_space": data.action_space,
                "numerical_tolerance": data.numerical_tolerance, "code_provenance": data.code_provenance,
                "value_row_count": sum(map(len, data.values.values())), "policy_row_count": sum(map(len, data.policy.values())),
                "formal_verification": False}
            if args.tables:
                payload["value_function"] = [{"period": p, "state": list(s), "value": v} for p, layer in sorted(data.values.items()) for s, v in sorted(layer.items())]
                payload["optimal_policy"] = [{"period": p, "state": list(s), "action": list(a)} for p, layer in sorted(data.policy.items()) for s, a in sorted(layer.items())]
        elif command == "optimal-actions":
            analysis = OptimalActionSetAnalyzer(tolerance=args.tolerance, max_evaluations=args.max_evaluations).analyze(extract(args.experiment, args))
            path = store.save_analysis(analysis)
            payload = {"artifact_path": str(path), "artifact_sha256": fingerprint(path), "analysis": analysis.to_dict()}
        elif command in PROPERTY_NAMES:
            data = extract(args.experiment, args)
            detector = make_detector(command, **options(args, command))
            if command == "threshold":
                analysis = OptimalActionSetAnalyzer(tolerance=args.tolerance).analyze(data)
                report = detector.detect(data, analysis)
                action_path = store.save_analysis(analysis)
                report = replace(report, metadata={**report.metadata, "action_artifact": {"path": str(action_path), "sha256": fingerprint(action_path)}})
            else:
                report = detector.detect(data)
            payload = persist(store, report)
        elif command in {"sensitivity", "compare"}:
            datasets = [extract(reference, args) for reference in args.experiments]
            if args.vary:
                payload = persist(store, ParameterSensitivityAnalyzer(property_type=args.property, **options(args, args.property)).analyze(datasets, varying=args.vary))
            else:
                compatibility = PropertyDataExtractor.check_compatible(datasets)
                payload = {"count": len(datasets), "compatibility": compatibility,
                           "reports": [persist(store, make_detector(args.property, **options(args, args.property)).detect(data)) for data in datasets],
                           "formal_verification": False}
        elif command == "counterexamples":
            report = get_report(store, args.property_id)
            search = CounterexampleSearch()
            payload = {"property_id": report.property_id, "formal_verification": False}
            if args.shrink:
                payload["counterexample"] = search.shrink([report])
            else:
                payload["counterexamples"] = search.find(report, limit=args.limit)
        elif command == "report":
            if args.property_id:
                payload = get_report(store, args.property_id).to_dict()
            else:
                reports = store.list(limit=args.limit)
                payload = {"count": len(reports), "reports": [{"property_id": r.property_id, "property_type": r.property_type,
                    "status": r.status, "tested_state_count": r.tested_state_count, "created_at": r.created_at} for r in reports]}
        elif command == "link":
            if bool(args.memory) != bool(args.session_id) or (not args.memory and not args.graph_db):
                raise ValueError("Choose --memory with --session-id, and/or --graph-db with --review-file.")
            if args.explain and not args.memory:
                raise ValueError("--explain requires an explicit Research Memory session.")
            if bool(args.graph_db) != bool(args.review_file):
                raise ValueError("Graph append requires an explicit human --review-file for this saved report.")
            review = HumanReview.from_file(args.review_file) if args.review_file else None
            _, _, report_hash, _ = owned_report(store, args.property_id)
            if review and review.report_sha256 != report_hash:
                raise PermissionError("Human review SHA256 does not match the saved report.")
            payload = {"property_id": args.property_id, "formal_verification": False}
            if args.memory:
                memory = ResearchMemory(args.memory)
                payload["research"] = link_research_memory(store, args.property_id, memory, args.session_id)
                if args.explain:
                    payload["explanation_turn"] = explain_report(store, args.property_id, memory, args.session_id).to_dict()
            if args.graph_db:
                graph = GraphStore(args.graph_db)
                if not graph.path.exists():
                    graph.initialize()
                payload["graph"] = link_graph(store, args.property_id, graph, review=review)
        else:
            raise ValueError("Unknown discovery command.")
        print(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError, KeyError, ORDiscoveryError) as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 2
