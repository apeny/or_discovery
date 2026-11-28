"""Run real console/module commands offline into a NEW evidence directory.

Use --output to choose another new directory when repeating this validation.
No external repository code, HTTP service or real credential is used.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from or_discovery.agent_models import fingerprint
from or_discovery.records import read_record
from or_discovery.storage import write_json_new


WORKSPACE = Path(__file__).resolve().parents[2]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("cli-demo"))
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    environment = {key: value for key, value in os.environ.items() if not key.startswith("OR_DISCOVERY_")}
    environment.update(OR_DISCOVERY_LLM_PROVIDER="mock", OR_DISCOVERY_LLM_API_KEY="", PYTHONIOENCODING="utf-8")
    console = Path(sys.executable).with_name("or-discovery.exe" if os.name == "nt" else "or-discovery")
    no_env = str(output / "absent.env")
    commands = []
    checks = {}
    memory = str(output / "memory")

    def check(label: str, condition: bool) -> None:
        checks[label] = bool(condition)
        if not condition:
            raise AssertionError(label)

    def command(label: str, *arguments: str, entry: str = "console", expected: int = 0, is_json: bool = True):
        prefix = [str(console)] if entry == "console" else [sys.executable, "-m", "or_discovery.research" if entry == "research" else "or_discovery"]
        argv = [*prefix, "--env-file", no_env, *map(str, arguments)]
        result = subprocess.run(argv, cwd=WORKSPACE, env=environment, capture_output=True, encoding="utf-8", timeout=30)
        payload = json.loads(result.stdout) if is_json and result.returncode == 0 else None
        write_json_new(output / "commands" / (label + ".json"), {
            "argv": argv, "returncode": result.returncode, "stderr": result.stderr,
            "output": payload if payload is not None else result.stdout,
        })
        commands.append({"label": label, "entry": entry, "returncode": result.returncode, "expected": expected})
        check(label + " exit", result.returncode == expected)
        return payload

    def agent(label: str, *arguments: str, **kwargs):
        return command(label, "agent", "--memory", memory, *arguments, **kwargs)

    command("console-help", "--help", is_json=False)
    command("module-help", "--help", entry="module", is_json=False)
    command("agent-help", "agent", "--help", is_json=False)
    doctor = command("doctor", "doctor")
    check("default offline provider", doctor["llm"]["provider"] == "mock")

    project = WORKSPACE / "validation/project-with-dataset.json"
    project_before = fingerprint(project)
    legacy_path = output / "legacy-csv.json"
    command("csv-run", "run", "examples/sample.csv", "--project", str(project),
            "--question", "描述示例 demand 的统计及限制", "--output", str(legacy_path), entry="research")
    legacy = read_record(legacy_path)
    reopened = command("csv-show", "show", str(legacy_path), entry="research")
    check("legacy record stays readable", reopened["id"] == legacy.id and len(legacy.messages) == 2 and legacy.response.provider == "mock")
    check("computed full CSV mean", legacy.analysis["columns"]["demand"]["numeric"]["mean"] == 120.0)

    paper = output / "associated-note.md"
    with paper.open("x", encoding="utf-8") as target:
        target.write("# Explicitly associated validation note\n\nDEMO_DOCUMENT_MARKER: The three sample rows are illustrative, not a population or an optimization proof.\n")
    long_paper = output / "long-note.md"
    with long_paper.open("x", encoding="utf-8") as target:
        target.write("Validation-only material. Assumptions must be checked against the original source.\n" * 700)
    session = agent("session-create", "create", "--project", str(project), "--paper", str(paper), "--paper", str(long_paper),
                    "--research-record", str(legacy_path), "--library", "EconCSLib", "--library-query", "Nash")
    session_id = session["id"]
    question1 = "第一轮：描述 sample.csv 的 demand 统计，说明来源和有限样本的限制。"
    first = agent("first-ask", "ask", session_id, "--question", question1)
    second = agent("second-continue", "continue", session_id, "--question", "第二轮：继续第一轮讨论，区分描述统计和普遍最优性证明。", entry="module")
    second_text = "\n".join(message["content"] for message in second["context"]["messages"])
    check("second process restores first question and response", question1 in second_text and first["response"]["content"] in second_text)
    check("parent chain", second["parent_turn_id"] == first["id"])
    first_text = "\n".join(message["content"] for message in first["context"]["messages"])
    check("project metadata and documents included", session["project"]["name"] in first_text and "DEMO_DOCUMENT_MARKER" in first_text)
    check("dataset statistics in context", '"mean": 120.0' in first_text)
    lean = [source for source in first["context"]["sources"] if source["kind"] == "library" and source["status"] in {"included", "truncated"}]
    check("EconCSLib evidence selected with provenance", bool(lean) and all(source["sha256"] != "unknown" and source["commit_hash"] != "unknown" for source in lean))
    check("Lean stays unchecked and read only", all(source["proof_status"] == "not-checked" for source in lean))

    experiment_input = output / "experiment-input.json"
    write_json_new(experiment_input, {
        "experiment_id": str(uuid4()), "hypothesis": "这三条示例需求记录的均值为 120。",
        "method": "Full CSV descriptive statistics; no optimizer or external code executed.",
        "parameters": {"column": "demand", "rows": 3}, "metrics": {"mean": 120.0, "sum": 360.0},
        "result": "Descriptive values match the linked CSV ResearchRecord v1.",
        "limitations": ["Only three illustrative rows; no general optimality or causal conclusion."],
        "research_record": str(legacy_path),
    })
    experiment = agent("experiment-add", "experiment-add", session_id, "--file", str(experiment_input))
    stored_experiment = Path(memory) / "sessions" / session_id / "experiments" / (experiment["id"] + ".json")
    experiment_before = fingerprint(stored_experiment)
    agent("experiment-show", "experiment-show", session_id, experiment["id"], entry="module")
    experiments = agent("experiments", "experiments", session_id)
    check("experiment saved and queryable", experiments["count"] == 1)
    agent("experiment-collision", "experiment-add", session_id, "--file", str(experiment_input), expected=2, is_json=False)
    check("experiment collision preserves bytes", fingerprint(stored_experiment) == experiment_before)

    third = agent("third-resumed-ask", "ask", session_id, "--question", "第三轮：结合保存的实验记录回顾假设、方法、参数、指标与局限。", entry="module")
    check("experiment is restored into context", any(source["kind"] == "experiment" for source in third["context"]["sources"]))
    agent("mandatory-budget-failure", "ask", session_id, "--question", "x" * 2000, "--max-context-chars", "900", expected=2, is_json=False)
    bounded = agent("bounded-retry", "continue", session_id, "--question", "保留最近一轮并报告材料局限。", "--max-context-chars", "2600", "--max-source-chars", "450", "--max-history-turns", "1")
    check("final complete messages fit hard budget", bounded["context"]["used_chars"] <= 2600)
    changed = [source for source in bounded["context"]["sources"] if source["status"] in {"truncated", "omitted"}]
    check("clipped and omitted sources have explanations", bool(changed) and all(source["reason"] for source in changed))
    history = agent("history", "history", session_id, entry="module")
    check("complete and failed turns recovered", history["count"] == 5 and history["turns"][3]["status"] == "failed" and history["turns"][4]["status"] == "completed")
    check("failed budget is recorded", history["turns"][3]["requested_budget"]["max_chars"] == 900)
    check("critic saved for every completed turn", all(turn["critique"] and turn["critique"]["formal_verification"] is False for turn in history["turns"] if turn["status"] == "completed"))
    sessions = agent("sessions", "sessions", "--project-id", session["project"]["id"])
    check("project session query", sessions["count"] == 1)

    command("library-list", "library", "list")
    resource = command("library-show", "library", "show", "EconCSLib")
    check("EconCSLib remains a Lean resource", resource["resource_type"] == "lean")
    command("library-domain", "library", "search", "--domain", "game-theory")
    command("library-type", "library", "search", "--type", "lean")
    retrieved = command("library-retrieve", "library", "retrieve", "EconCSLib", "--query", "Nash", "--limit", "2")
    check("library executable and verifier stay disabled", retrieved["adapter_capabilities"]["can_execute"] is False and retrieved["adapter_capabilities"]["can_verify"] is False)

    command("project-show", "project", "show", str(project))
    command("csv-import", "import", "examples/sample.csv", entry="module")
    legacy_before = fingerprint(legacy_path)
    command("csv-output-collision", "run", "examples/sample.csv", "--question", "collision check", "--output", str(legacy_path), entry="research", expected=2, is_json=False)
    check("legacy record collision preserves bytes", fingerprint(legacy_path) == legacy_before)
    check("existing project remains unchanged", fingerprint(project) == project_before)

    summary = {
        "status": "passed", "commands": commands, "checks": checks, "session_id": session_id,
        "project_id": session["project"]["id"], "experiment_id": experiment["id"], "memory": memory,
        "turn_count": history["count"], "providers": sorted({turn["response"]["provider"] for turn in history["turns"] if turn["response"]}),
        "bounded_context": {"used_chars": bounded["context"]["used_chars"], "max_chars": 2600, "source_statuses": [{"id": source["id"], "status": source["status"], "reason": source["reason"]} for source in bounded["context"]["sources"]]},
        "critic_verdicts": [turn["critique"]["verdict"] for turn in history["turns"] if turn["critique"]],
        "lean_sources": [{key: source[key] for key in ("id", "title", "sha256", "commit_hash", "locator", "proof_status")} for source in lean],
        "external_network_calls": 0, "installed_dependencies": [],
    }
    write_json_new(output / "results.json", summary)
    print(json.dumps({"status": "passed", "commands": len(commands), "checks": len(checks), "session_id": session_id, "turns": history["count"], "evidence": str(output / "results.json")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
