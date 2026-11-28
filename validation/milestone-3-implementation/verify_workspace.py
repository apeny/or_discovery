"""Verify the frozen baseline, real SQLite DB, final CLI and file inventory.

All reports are NEW exclusive creates. Repeat with a new --output directory.
No private settings, independent industrial-agent, archive or venv is scanned.
"""

from __future__ import annotations

import argparse
import ast
from contextlib import closing
import difflib
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys

from or_discovery.agent_models import fingerprint
from or_discovery.knowledge_graph.integration import GraphContextBuilder
from or_discovery.knowledge_graph.store import GraphStore
from or_discovery.research_memory import ResearchMemory
from or_discovery.storage import write_json_new

WORKSPACE = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).parent


def inventory():
    entries = []
    count = 0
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
                        assertions = [{"name": call.func.attr, "line": call.lineno} for call in ast.walk(node) if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr.startswith("assert")]
                        tests.append({"name": node.name, "line": node.lineno, "assertions": assertions})
            count += len(tests)
            entries.append({"path": str(path), "sha256": fingerprint(path), "definitions": definitions, "tests": tests})
    return {"files": entries, "test_count": count}


def scoped_files():
    for path in WORKSPACE.iterdir():
        if path.is_file() and (path.suffix == ".md" or path.name in {".env.example", ".gitignore", "AGENTS.md", "pyproject.toml"}):
            yield path
    for directory in ("src/or_discovery", "tests", "examples", "validation", ".or-discovery", "third_party"):
        for path in (WORKSPACE / directory).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                yield path


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=EVIDENCE / "verification")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    baseline = json.loads((EVIDENCE / "baseline-files.json").read_text(encoding="utf-8"))["files"]
    modified, missing, unchanged = [], [], 0
    for relative, expected in baseline.items():
        path = WORKSPACE / relative
        if not path.is_file():
            missing.append(relative)
        elif (observed := fingerprint(path)) != expected:
            modified.append({"path": relative, "before_sha256": expected, "after_sha256": observed})
        else:
            unchanged += 1
    if missing or {entry["path"] for entry in modified} != {"src/or_discovery/cli.py"}:
        raise AssertionError({"unexpected_modifications": modified, "missing": missing})
    preservation = {"baseline_files": len(baseline), "unchanged": unchanged, "modified": modified, "deleted": missing,
                    "frozen_milestone_2_sources_and_tests_unchanged": True,
                    "scope": "Registered public project source, tests, example data, Library Hub registry and references, historical reports and validation; excludes independent industrial-agent, archives, private config, venv and bytecode.",
                    "python": platform.python_version(), "sqlite": sqlite3.sqlite_version, "venv": sys.prefix,
                    "cli_backup": str(EVIDENCE / "original/cli.py")}
    write_json_new(output / "preservation-check.json", preservation)
    original = (EVIDENCE / "original/cli.py").read_text(encoding="utf-8").splitlines(keepends=True)
    current = (WORKSPACE / "src/or_discovery/cli.py").read_text(encoding="utf-8").splitlines(keepends=True)
    with (output / "cli.patch").open("x", encoding="utf-8") as target:
        target.write("".join(difflib.unified_diff(original, current, fromfile="milestone-2/src/or_discovery/cli.py", tofile="milestone-3/src/or_discovery/cli.py")))
    source_inventory = inventory()
    if source_inventory["test_count"] != 255:
        raise AssertionError("Unexpected unittest source inventory count.")
    write_json_new(output / "source-test-inventory.json", source_inventory)

    demo = json.loads((EVIDENCE / "cli-demo/results.json").read_text(encoding="utf-8"))
    store = GraphStore(demo["database"])
    with closing(sqlite3.connect(store.path.as_uri() + "?mode=ro", uri=True)) as connection:
        integrity = connection.execute("PRAGMA integrity_check").fetchall()
        foreign_keys = connection.execute("PRAGMA foreign_key_check").fetchall()
        formal_count = connection.execute("SELECT count(*) FROM formal_theorems").fetchone()[0]
        total_nodes = connection.execute("SELECT count(*) FROM nodes").fetchone()[0]
        total_edges = connection.execute("SELECT count(*) FROM edges").fetchone()[0]
    if integrity != [("ok",)] or foreign_keys or formal_count:
        raise AssertionError("SQLite integrity, project foreign keys or formal-theorem quarantine failed.")
    write_json_new(output / "database-check.json", {"integrity_check": integrity, "foreign_key_check": foreign_keys, "formal_theorems": formal_count,
                                                   "all_project_nodes": total_nodes, "all_project_edges": total_edges, "reference_project_stats": store.stats(demo["project_id"]), "db_sha256": fingerprint(store.path)})
    console = Path(sys.executable).with_name("or-discovery.exe" if os.name == "nt" else "or-discovery")
    environment = {key: value for key, value in os.environ.items() if not key.startswith("OR_DISCOVERY_")}
    environment.update(OR_DISCOVERY_LLM_PROVIDER="mock", OR_DISCOVERY_LLM_API_KEY="", PYTHONIOENCODING="utf-8")
    prefix = [str(console), "--env-file", str(output / "absent.env")]
    graph = [*prefix, "graph", "--db", str(store.path)]
    commands = [
        [*graph, "stats", "--project-id", demo["project_id"]],
        [*graph, "check-snapshot", demo["econcslib"]["snapshot_id"], "--project-id", demo["project_id"]],
        [*prefix, "library", "show", "EconCSLib"],
        [sys.executable, "-m", "or_discovery.research", "show", str(EVIDENCE / "cli-demo/legacy-csv.json")],
        [*prefix, "agent", "--memory", demo["memory"], "history", demo["session_id"]],
    ]
    results = []
    for argv in commands:
        result = subprocess.run(argv, cwd=WORKSPACE, env=environment, capture_output=True, encoding="utf-8", timeout=30)
        if result.returncode:
            raise AssertionError(result.stderr)
        results.append({"argv": argv, "returncode": result.returncode, "output": json.loads(result.stdout)})
    if results[1]["output"]["status"] != "current" or results[4]["output"]["count"] != 5:
        raise AssertionError("Final CLI stale check or frozen session recovery failed.")
    write_json_new(output / "final-cli-checks.json", {"count": len(results), "commands": results})
    session = ResearchMemory(demo["memory"]).load_session(demo["session_id"])
    context = GraphContextBuilder(store).build(session, "Nash equilibrium")
    included = [source for source in context.sources if source.kind == "knowledge-graph" and source.status in {"included", "truncated"}]
    if not included or context.used_chars > context.budget.max_chars:
        raise AssertionError("Final graph context did not contain current bounded evidence.")
    write_json_new(output / "final-context-check.json", context.to_dict())

    additions = []
    for path in sorted(set(scoped_files())):
        relative = path.relative_to(WORKSPACE).as_posix()
        if relative not in baseline:
            additions.append({"path": relative, "absolute_path": str(path), "sha256": fingerprint(path), "size_bytes": path.stat().st_size})
    manifest = {"baseline_files": len(baseline), "unchanged": unchanged, "modified": modified, "deleted": missing,
                "added": additions, "manifest_self": str(output / "file-changes.json"), "self_note": "Manifest lists itself separately to avoid circular self hashing."}
    write_json_new(output / "file-changes.json", manifest)
    print(json.dumps({"baseline_files": len(baseline), "unchanged": unchanged, "modified": [entry["path"] for entry in modified], "deleted": len(missing),
                      "tests": source_inventory["test_count"], "sqlite_integrity": "ok", "formal_theorems": formal_count, "final_cli_commands": len(results),
                      "graph_context_chars": context.used_chars, "added_files_excluding_manifest": len(additions), "evidence": str(output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
