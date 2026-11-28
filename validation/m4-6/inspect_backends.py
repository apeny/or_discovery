"""Read official pinned sources; never import, install, or execute an agent."""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

PINS = {
    "Danus": ("codex", "6d92e8d415933ca2ef52fd1a4da73fdfcd418f1c", [
        "README.md", "LICENSE", "pyproject.toml", "danus/orchestration/cli.py",
        "danus/execution/layout.py", "danus/execution/scaffold.py",
        "danus/execution/loop.py", "danus/verify/app.py",
    ]),
    "Archon": ("main", "3fe2618870808d8c20912ab8b5aff80af275a1de", [
        "README.md", "LICENSE", "pyproject.toml", "src/archon/cli.py",
        "src/archon/commands/prove.py", "src/archon/commands/init.py",
        "src/archon/commands/loop.py", "src/archon/config.py",
    ]),
}


def fetch(url):
    request = Request(url, headers={"User-Agent": "OR-Discovery-M4.6-source-review"})
    with urlopen(request, timeout=20) as response:
        raw = response.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("Source exceeds review size limit")
    return raw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).absolute()
    output.mkdir(parents=True, exist_ok=False)
    for name, (branch, commit, paths) in PINS.items():
        record = {"schema_version": 1, "reviewed_at": datetime.now(timezone.utc).isoformat(),
                  "repository_url": f"https://github.com/frenzymath/{name}.git",
                  "branch": branch, "commit": commit, "sources": [], "failures": [],
                  "source_executed": False, "agent_installed": False, "paid_api_calls": 0}
        for path in paths:
            url = f"https://raw.githubusercontent.com/frenzymath/{name}/{commit}/{path}"
            try:
                raw = fetch(url)
            except (HTTPError, URLError, TimeoutError) as exc:
                record["failures"].append({"path": path, "error_type": type(exc).__name__,
                                           "http_status": getattr(exc, "code", None)})
                continue
            target = output / name / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(raw)
            source = {"repository_path": path, "url": url,
                      "sha256": hashlib.sha256(raw).hexdigest()}
            if path.endswith(".py"):
                tree = ast.parse(raw.decode("utf-8"))
                source["callables"] = [node.name for node in ast.walk(tree)
                                       if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
            record["sources"].append(source)
        target = output / name / "audit.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        print(name, commit, "sources", len(record["sources"]), "unavailable", len(record["failures"]), flush=True)


if __name__ == "__main__":
    main()
