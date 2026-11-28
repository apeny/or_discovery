"""Freeze verification, numerical Bellman audit, export checks and file list.

Only creates NEW reports. Repeat with --output pointing at another new folder.
It never changes the stored runs, frozen graph, source or original data.
"""

from __future__ import annotations

import argparse
import ast
from contextlib import closing
import csv
import json
import math
from pathlib import Path
import platform
import sqlite3
import sys

from or_discovery.agent_models import fingerprint
from or_discovery.experiments.provenance import capture_provenance
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.optimization.base import model_hash
from or_discovery.optimization.inventory import create_inventory
from or_discovery.storage import write_json_new

WORKSPACE = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).parent


def source_inventory():
    files = []
    test_count = 0
    for directory in (WORKSPACE / "src/or_discovery", WORKSPACE / "tests"):
        for path in sorted(directory.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            definitions, tests = [], []
            for node in ast.walk(tree):
                if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    definitions.append({"name": node.name, "line": node.lineno})
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                        tests.append({"name": node.name, "line": node.lineno})
            test_count += len(tests)
            files.append({"path": str(path), "sha256": fingerprint(path), "definitions": definitions, "tests": tests})
    return {"files": files, "test_count": test_count}


def scoped_files():
    for path in WORKSPACE.iterdir():
        if path.is_file() and (path.suffix == ".md" or path.name in {".env.example", ".gitignore", "AGENTS.md", "pyproject.toml"}):
            yield path
    for directory in ("src/or_discovery", "tests", "examples", "validation", ".or-discovery", "third_party"):
        for path in (WORKSPACE / directory).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                yield path


def audit_record(record):
    model = create_inventory(record.configuration)
    values = {(row["period"], tuple(row["state"])): row["value"] for row in record.objective_values["value_function"]}
    policy = {(row["period"], tuple(row["state"])): tuple(row["action"]) for row in record.optimal_policy}
    residual = 0.0
    evaluated = 0
    for (period, state), stored in values.items():
        if period == model.horizon:
            residual = max(residual, abs(stored - model.terminal_cost(state)))
            continue
        candidates = {}
        for action in model.feasible_actions(period, state):
            outcomes = list(model.outcomes(period, state, action))
            mass = math.fsum(outcome.probability for outcome in outcomes)
            candidates[action] = math.fsum((outcome.probability / mass) * (model.stage_cost(period, state, action, outcome.demand) + values[(period + 1, model.transition(period, state, action, outcome.demand))]) for outcome in outcomes)
            evaluated += len(outcomes)
        residual = max(residual, abs(min(candidates.values()) - stored), abs(candidates[policy[(period, state)]] - stored))
    if model_hash(model) != record.model_hash or residual > record.numerical_tolerance:
        raise AssertionError("Stored numerical result fails its model hash or Bellman equations.")
    return {"experiment_id": record.experiment_id, "model_hash": record.model_hash, "result_hash": record.result_hash,
            "value_rows": len(values), "policy_rows": len(policy), "initial_expected_cost": record.objective_values["initial_expected_cost"],
            "max_absolute_bellman_or_policy_residual": residual, "numerical_tolerance": record.numerical_tolerance,
            "audit_transition_evaluations": evaluated, "formal_verification": False}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=EVIDENCE / "verification")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    baseline = json.loads((EVIDENCE / "baseline-files.json").read_text(encoding="utf-8"))["files"]
    changed = [relative for relative, expected in baseline.items() if not (WORKSPACE / relative).is_file() or fingerprint(WORKSPACE / relative) != expected]
    if changed:
        raise AssertionError({"frozen_baseline_changed": changed})
    write_json_new(output / "preservation-check.json", {"baseline_files": len(baseline), "unchanged": len(baseline), "modified": [], "deleted": [],
                    "scope": "Registered public source, old tests, examples, Library Hub/Knowledge Graph data, third-party references and historical reports/validation; excludes industrial-agent, archives, private config, venv and bytecode.",
                    "python": platform.python_version(), "venv": sys.prefix, "sqlite": sqlite3.sqlite_version})
    inventory = source_inventory()
    if inventory["test_count"] != 318:
        raise AssertionError("Unittest source inventory count is not 318.")
    write_json_new(output / "source-test-inventory.json", inventory)
    demo = json.loads((EVIDENCE / "cli-demo/results.json").read_text(encoding="utf-8"))
    current_code = capture_provenance()
    if current_code["source_tree_hash"] != demo["source_tree_hash"]:
        raise AssertionError("Demonstration artifacts do not correspond to the delivered source.")
    store = ExperimentStore(demo["run_root"])
    records = store.list(limit=1000)
    audits = []
    for record in records:
        if record.code_provenance["source_tree_hash"] != current_code["source_tree_hash"]:
            raise AssertionError("A run has a different source fingerprint.")
        audits.append(audit_record(record))
    batch = store.load_batch(demo["batch_id"])
    for case in batch["cases"]:
        if fingerprint(store.path(case["experiment_id"])) != case["record_sha256"]:
            raise AssertionError("Batch artifact changed after completion.")
        record = store.load(case["experiment_id"])
        exported = EVIDENCE / "cli-demo/batch-export/experiments" / record.experiment_id
        if json.loads((exported / "record.json").read_text(encoding="utf-8")) != record.to_dict():
            raise AssertionError("JSON export differs from the saved record.")
        with (exported / "values.csv").open(encoding="utf-8-sig", newline="") as source:
            values = {(int(row["period"]), int(row["inventory_1"]), int(row["inventory_2"])): float(row["value"]) for row in csv.DictReader(source)}
        expected = {(row["period"], *row["state"]): row["value"] for row in record.objective_values["value_function"]}
        if values != expected:
            raise AssertionError("CSV export lost or altered a value-function row.")
    residual = max(audit["max_absolute_bellman_or_policy_residual"] for audit in audits)
    write_json_new(output / "numerical-integrity-check.json", {"successful_records": len(records), "main_batch_cases": len(batch["cases"]),
                    "max_absolute_bellman_or_policy_residual": residual, "audits": audits,
                    "code_provenance": current_code, "exported_json_and_values_csv_match": True, "formal_verification": False})
    graph_path = Path(demo["knowledge_graph"])
    with closing(sqlite3.connect(graph_path.as_uri() + "?mode=ro", uri=True)) as connection:
        integrity = connection.execute("PRAGMA integrity_check").fetchall()
        foreign_keys = connection.execute("PRAGMA foreign_key_check").fetchall()
        forbidden = connection.execute("SELECT count(*) FROM nodes WHERE node_type IN ('Theorem','Conjecture') OR evidence_level='formally_verified'").fetchone()[0]
    if integrity != [("ok",)] or foreign_keys or forbidden:
        raise AssertionError("Numerical graph integrity or evidence boundary failed.")
    write_json_new(output / "graph-integrity-check.json", {"integrity_check": integrity, "foreign_key_check": foreign_keys, "theorem_conjecture_or_formal_nodes": forbidden,
                    "graph_path": str(graph_path), "graph_sha256": fingerprint(graph_path), "original_default_graph_unchanged": True})
    additions = []
    for path in sorted(set(scoped_files())):
        relative = path.relative_to(WORKSPACE).as_posix()
        if relative not in baseline:
            additions.append({"path": relative, "absolute_path": str(path), "sha256": fingerprint(path), "size_bytes": path.stat().st_size})
    write_json_new(output / "file-changes.json", {"baseline_files": len(baseline), "unchanged": len(baseline), "modified": [], "deleted": [], "added": additions,
                    "manifest_self": str(output / "file-changes.json"), "self_note": "Manifest lists itself separately to avoid circular self hashing."})
    print(json.dumps({"baseline_files": len(baseline), "unchanged": len(baseline), "modified": 0, "deleted": 0, "tests": inventory["test_count"],
                      "numerical_records_audited": len(audits), "max_absolute_bellman_residual": residual, "graph_integrity": "ok",
                      "added_files_excluding_manifest": len(additions), "evidence": str(output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
