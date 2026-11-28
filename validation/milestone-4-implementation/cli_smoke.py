"""Real M4 CLI solves, batch reproduction, exports and frozen workflow checks.

All outputs are NEW. Repeating requires a new --output directory. Demand is
specified by the numerical examples, never fitted from the compatibility CSV.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

from or_discovery.agent_models import fingerprint
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.models import ResearchProject
from or_discovery.records import read_record
from or_discovery.storage import write_json_new

WORKSPACE = Path(__file__).resolve().parents[2]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("cli-demo"))
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    run_root = output / "numerical-runs"
    memory = output / "research-memory"
    graph = output / "numerical-knowledge.sqlite3"
    console = Path(sys.executable).with_name("or-discovery.exe" if os.name == "nt" else "or-discovery")
    environment = {key: value for key, value in os.environ.items() if not key.startswith("OR_DISCOVERY_")}
    environment.update(OR_DISCOVERY_LLM_PROVIDER="mock", OR_DISCOVERY_LLM_API_KEY="", PYTHONIOENCODING="utf-8")
    commands, checks = [], {}

    def check(label, condition):
        checks[label] = bool(condition)
        if not condition:
            raise AssertionError(label)

    def command(label, *arguments, entry="numerical", expected=0, is_json=True):
        if entry == "numerical":
            prefix = [sys.executable, "-m", "or_discovery.experiments", "--root", str(run_root)]
        elif entry == "research":
            prefix = [sys.executable, "-m", "or_discovery.research", "--env-file", str(output / "absent.env")]
        else:
            prefix = [str(console), "--env-file", str(output / "absent.env")]
        argv = [*prefix, *map(str, arguments)]
        result = subprocess.run(argv, cwd=WORKSPACE, env=environment, capture_output=True, encoding="utf-8", timeout=45)
        payload = json.loads(result.stdout) if is_json and result.stdout.lstrip().startswith("{") else None
        write_json_new(output / "commands" / (label + ".json"), {"argv": argv, "returncode": result.returncode,
                       "stderr": result.stderr, "output": payload if payload is not None else result.stdout})
        commands.append({"label": label, "returncode": result.returncode, "expected": expected})
        check(label + " exit", result.returncode == expected)
        return payload

    minimal = WORKSPACE / "examples/optimization/two-product-minimal.json"
    base = WORKSPACE / "examples/optimization/capacity-demand-base.json"
    grid = WORKSPACE / "examples/optimization/capacity-demand-grid.json"
    project = ResearchProject("M4 双产品库存数值研究", "Finite-support DP validation with explicitly configured demand; not inferred from compatibility CSV data.")
    project_path = write_json_new(output / "project.json", project.to_dict())
    frozen_graph = WORKSPACE / ".or-discovery/knowledge.sqlite3"
    frozen_graph_hash = fingerprint(frozen_graph)
    old_project_path = WORKSPACE / "validation/project-with-dataset.json"
    old_project_hash = fingerprint(old_project_path)

    command("numerical-help", "--help", is_json=False)
    command("frozen-console-help", "--help", entry="root", is_json=False)
    record = command("single-run", "run", "--config", minimal, "--project", project_path)
    experiment_id = record["experiment_id"]
    check("two-period hand value", abs(record["objective_values"]["initial_expected_cost"] - 2.95) <= 1e-12)
    check("first optimal order", record["optimal_policy"][0]["action"] == [1, 0])
    check("all value and policy rows saved", len(record["objective_values"]["value_function"]) == 10 and len(record["optimal_policy"]) == 4)
    check("Git revision not fabricated", record["code_revision"] == "unknown")
    check("seed unused and formal verification false", record["random_seed"] is None and not record["solver_config"]["random_sampling"] and not record["formal_verification"])
    reopened = command("single-show", "show", experiment_id, "--project-id", project.id)
    check("reopen exact full record", reopened == record)
    command("numerical-list", "list", "--project-id", project.id)
    replay = command("single-reproduce", "reproduce", experiment_id)
    check("independent single recomputation", replay["matches"] and replay["max_absolute_value_difference"] == 0 and replay["experiment_id"] != experiment_id)
    exported = command("single-export", "export", experiment_id, "--output", output / "single-export")
    with (output / "single-export/values.csv").open(encoding="utf-8-sig", newline="") as source:
        check("CSV full value function including terminal", len(list(csv.DictReader(source))) == 10)
    store = ExperimentStore(run_root)
    before = fingerprint(store.path(experiment_id))
    command("single-collision", "run", "--config", minimal, "--project", project_path, "--experiment-id", experiment_id, expected=2, is_json=False)
    check("record collision preserves original bytes", fingerprint(store.path(experiment_id)) == before)
    export_before = fingerprint(output / "single-export/record.json")
    command("export-collision", "export", experiment_id, "--output", output / "single-export", expected=2, is_json=False)
    check("export collision preserves bytes", fingerprint(output / "single-export/record.json") == export_before)

    batch = command("batch-nine-cases", "batch", "--base", base, "--grid", grid, "--project", project_path)
    check("nine parameter combinations completed", batch["completed_count"] == 9 and batch["failed_count"] == 0 and batch["status"] == "completed")
    batch_id = batch["batch_id"]
    command("batch-show", "batch-show", batch_id)
    ids = [case["experiment_id"] for case in batch["cases"]]
    comparison = command("batch-compare", "compare", *ids, "--output", output / "comparison-export")
    check("three capacities and three demand families compared", {row["capacity"] for row in comparison["rows"]} == {0, 1, 2} and {row["demand_1_family"] for row in comparison["rows"]} == {"deterministic", "binomial", "uniform"})
    command("batch-export", "export-batch", batch_id, "--output", output / "batch-export")
    check("all nine full tables exported", len(list((output / "batch-export/experiments").glob("*/values.csv"))) == 9 and len(list((output / "batch-export/experiments").glob("*/policy.csv"))) == 9)
    batch_replay = command("batch-reproduce", "reproduce-batch", batch_id)
    check("all nine independent batch recomputations match", batch_replay["matches"] and all(case["matches"] for case in batch_replay["cases"]))

    limited = write_json_new(output / "limited-solver.json", {"max_actions_per_state": 1})
    partial_grid = write_json_new(output / "partial-grid.json", {"capacity": [0, 1]})
    partial = command("partial-batch", "batch", "--base", minimal, "--grid", partial_grid, "--solver-config", limited, "--project", project_path, expected=2)
    check("failed solver case is not fabricated as completed", partial["status"] == "partial" and partial["completed_count"] == partial["failed_count"] == 1 and "objective_values" not in next(case for case in partial["cases"] if case["status"] == "failed"))

    session = command("research-session-create", "agent", "--memory", memory, "create", "--project", project_path, entry="root")
    session_id = session["id"]
    linked = command("explicit-link", "link", experiment_id, "--memory", memory, "--session-id", session_id, "--graph-db", graph)
    second_link = command("link-again", "link", experiment_id, "--memory", memory, "--session-id", session_id, "--graph-db", graph)
    check("associations are idempotent", second_link["research"]["already_present"] and second_link["graph"]["already_present"])
    graph_stats = command("numerical-graph-stats", "graph", "--db", graph, "stats", "--project-id", project.id, entry="root")
    check("model algorithm experiment only, no theorem or conjecture", graph_stats["node_types"] == {"Algorithm": 1, "Experiment": 1, "MathematicalModel": 1} and graph_stats["formally_verified"] == 0)
    command("numerical-graph-search", "graph", "--db", graph, "search", "--project-id", project.id, "--type", "Experiment", "--keyword", "inventory", entry="root")
    command("linked-research-experiments", "agent", "--memory", memory, "experiments", session_id, entry="root")
    first = command("original-agent-ask", "agent", "--memory", memory, "ask", session_id, "--question", "Review the saved numerical inventory experiment, its assumptions and limitations.", entry="root")
    check("original Agent restores numerical summary", experiment_id in "\n".join(message["content"] for message in first["context"]["messages"]))
    second = command("graph-agent-ask", "graph", "--db", graph, "ask", session_id, "--memory", memory, "--question", "inventory experiment", entry="root")
    check("graph Agent uses observed numerical evidence", any(source["kind"] == "knowledge-graph" and source["facts"].get("evidence_level") == "experimentally_observed" and source["status"] in {"included", "truncated"} for source in second["context"]["sources"]))
    check("old multi-turn session continues", second["sequence"] == 2 and second["parent_turn_id"] == first["id"])
    command("research-history", "agent", "--memory", memory, "history", session_id, entry="root")

    legacy_path = output / "legacy-csv.json"
    command("old-csv-run", "run", "examples/sample.csv", "--project", old_project_path, "--question", "CSV workflow compatibility after M4", "--output", legacy_path, entry="research")
    command("old-csv-show", "show", legacy_path, entry="research")
    legacy = read_record(legacy_path)
    check("frozen CSV v1 contract", len(legacy.messages) == 2 and legacy.response.provider == "mock")
    command("library-list", "library", "list", entry="root")
    command("library-show", "library", "show", "EconCSLib", entry="root")
    retrieved = command("library-retrieve", "library", "retrieve", "EconCSLib", "--query", "Nash", "--limit", "1", entry="root")
    check("Lean execution stays disabled", not retrieved["adapter_capabilities"]["can_execute"] and not retrieved["adapter_capabilities"]["can_verify"])
    command("frozen-graph-stats", "graph", "stats", "--project-id", legacy.project.id, entry="root")
    check("frozen default graph bytes unchanged", fingerprint(frozen_graph) == frozen_graph_hash)
    check("original project manifest unchanged", fingerprint(old_project_path) == old_project_hash)

    rows = [{key: row[key] for key in ("experiment_id", "capacity", "horizon", "demand_1_family", "demand_2_family", "initial_expected_cost", "model_hash")} for row in comparison["rows"]]
    summary = {"status": "passed", "commands": commands, "checks": checks, "project_id": project.id, "project_path": str(project_path),
               "run_root": str(run_root), "single_experiment_id": experiment_id, "single_expected_cost": record["objective_values"]["initial_expected_cost"],
               "single_model_hash": record["model_hash"], "source_tree_hash": record["code_provenance"]["source_tree_hash"], "code_revision": record["code_revision"],
               "single_reproduction": replay, "batch_id": batch_id, "batch_cases": rows, "batch_reproduction": batch_replay,
               "partial_batch_id": partial["batch_id"], "session_id": session_id, "memory_root": str(memory), "knowledge_graph": str(graph),
               "graph_stats": graph_stats, "link": linked, "external_network_calls": 0, "formal_verification": False,
               "scope": "Only M4.1 and M4.2. No Conjecture Generator; demand comes from explicit finite model configuration."}
    write_json_new(output / "results.json", summary)
    print(json.dumps({"status": "passed", "commands": len(commands), "checks": len(checks), "single_expected_cost": summary["single_expected_cost"],
                      "batch_cases": len(rows), "batch_reproduction_matches": batch_replay["matches"], "code_revision": record["code_revision"], "results": str(output / "results.json")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
