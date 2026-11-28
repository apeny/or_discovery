"""Exercise actual module/console entries, without a model or another proof run."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess


def main():
    workspace = Path.cwd()
    root = workspace / "validation/m4-6/cli-smoke"
    root.mkdir(exist_ok=False)
    python = str(workspace / ".venv/Scripts/python.exe")
    console = str(workspace / ".venv/Scripts/or-discovery.exe")
    prefix = [python, "-m", "or_discovery.proof_execution"]
    env = os.environ.copy()
    env["OR_DISCOVERY_LLM_PROVIDER"] = "mock"
    for key in ("OR_DISCOVERY_LLM_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        env.pop(key, None)
    checks = []

    def run(label, command, expected=0):
        result = subprocess.run(command, cwd=workspace, env=env, capture_output=True,
                                encoding="utf-8", errors="replace")
        checks.append({"label": label, "command": command, "expected_exit_code": expected,
                       "exit_code": result.returncode, "passed": result.returncode == expected,
                       "stdout": result.stdout, "stderr": result.stderr})
        if result.stdout.startswith("{"):
            return json.loads(result.stdout)
        return None

    run("root module", [python, "-m", "or_discovery", "--help"])
    run("root console", [console, "--help"])
    run("root doctor", [console, "doctor"])
    run("M4.5 entry", [python, "-m", "or_discovery.proof_preparation", "--help"])
    run("M4.6 entry", prefix + ["--help"])
    for name in ("capabilities", "dispatch", "receive", "collect", "run"):
        run(name + " help", prefix + [name, "--help"])
    for name in ("danus", "archon"):
        run(name + " capabilities", prefix + ["capabilities", "--backend", name])
    acceptance = json.loads((workspace / "validation/m4-6/acceptance/results.json").read_text(encoding="utf-8"))
    package = acceptance["package_path"]
    dispatched = run("dispatch test package", prefix + ["dispatch", "--package", package,
                     "--backend", "archon", "--output-root", str(root / "jobs"),
                     "--allow-test-fixture"], 3)
    job = dispatched["job_path"]
    run("collect before response", prefix + ["collect", "--job", job, "--environment", acceptance["environment"],
                                               "--allow-test-fixture"], 3)
    proof = str(workspace / "validation/m4-6/acceptance/TEST_ONLY-returned-valid.lean")
    run("receive valid candidate", prefix + ["receive", "--job", job, "--proof", proof, "--allow-test-fixture"])
    run("duplicate receive refused", prefix + ["receive", "--job", job, "--proof", proof, "--allow-test-fixture"], 2)
    run("native execution refused", prefix + ["dispatch", "--package", package, "--backend", "danus",
                                               "--output-root", str(root / "never-created"), "--native"], 4)
    run("invalid wait refused", prefix + ["collect", "--job", job, "--environment", acceptance["environment"],
                                         "--allow-test-fixture", "--wait-seconds", "nan"], 2)
    report = {"schema_version": 1, "created_at": datetime.now(timezone.utc).isoformat(),
              "checks": checks, "all_passed": all(check["passed"] for check in checks),
              "native_agent_executed": False, "paid_api_calls": 0}
    with (root / "results.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print("CLI checks", len(checks), "passed", sum(check["passed"] for check in checks), flush=True)
    assert report["all_passed"], "Inspect retained cli-smoke/results.json"
    assert not (root / "never-created").exists()


if __name__ == "__main__":
    main()
