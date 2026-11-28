"""Record source/test locations and compare existing files with the baseline.

Outputs are exclusive creates. To repeat, choose a new --output directory.
The isolated industrial-agent, archives, private settings, venv and bytecode
are outside this manifest; they are never traversed by this script.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import json
from pathlib import Path
import platform
import sys

from or_discovery.agent_models import fingerprint
from or_discovery.storage import write_json_new


WORKSPACE = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).parent


def inventory() -> dict:
    sources = []
    tests = []
    for root, entries in ((WORKSPACE / "src/or_discovery", sources), (WORKSPACE / "tests", tests)):
        for path in sorted(root.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            definitions = []
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    definitions.append({"name": node.name, "line": node.lineno})
                    if isinstance(node, ast.ClassDef):
                        definitions.extend({"name": node.name + "." + child.name, "line": child.lineno} for child in node.body if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)))
            test_names = [entry for entry in definitions if entry["name"].split(".")[-1].startswith("test_")]
            entries.append({"path": str(path), "sha256": fingerprint(path), "definitions": definitions, "tests": test_names})
    return {"source_modules": sources, "test_modules": tests, "test_count": sum(len(entry["tests"]) for entry in tests)}


def scoped_files():
    # Match the original snapshot's scope, and include only named public files.
    root_names = {".env.example", ".gitignore", "AGENTS.md", "pyproject.toml"}
    for path in WORKSPACE.iterdir():
        if path.is_file() and (path.name in root_names or path.suffix == ".md"):
            yield path
    for directory in ("src/or_discovery", "tests", "examples", "validation", ".or-discovery", "third_party"):
        for path in (WORKSPACE / directory).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                yield path


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=EVIDENCE / "verification")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    baseline = json.loads((EVIDENCE / "baseline-files.json").read_text(encoding="utf-8"))["files"]
    modified, missing = [], []
    unchanged = 0
    for relative, expected in baseline.items():
        path = WORKSPACE / relative
        if not path.is_file():
            missing.append(relative)
        elif (actual := fingerprint(path)) != expected:
            modified.append({"path": relative, "before_sha256": expected, "after_sha256": actual})
        else:
            unchanged += 1
    if missing or {entry["path"] for entry in modified} != {"src/or_discovery/cli.py"}:
        raise AssertionError("Unexpected change to baseline files: " + json.dumps({"modified": modified, "missing": missing}))

    source_inventory = inventory()
    if source_inventory["test_count"] != 192:
        raise AssertionError("Unexpected test inventory count.")
    write_json_new(output / "source-test-inventory.json", source_inventory)
    preservation = {"baseline_files": len(baseline), "unchanged": unchanged, "modified": modified, "missing": missing,
                    "scope": "Public project source, tests, examples, registry, third-party reference material, reports and validation files registered before this implementation; excludes venv/bytecode, independent industrial-agent and archives, private config.",
                    "python": platform.python_version(), "executable": sys.executable, "venv": sys.prefix,
                    "approved_modified_source": "src/or_discovery/cli.py", "backup": str(EVIDENCE / "original/cli.py")}
    write_json_new(output / "preservation-check.json", preservation)
    original = (EVIDENCE / "original/cli.py").read_text(encoding="utf-8").splitlines(keepends=True)
    current = (WORKSPACE / "src/or_discovery/cli.py").read_text(encoding="utf-8").splitlines(keepends=True)
    with (output / "cli.patch").open("x", encoding="utf-8") as target:
        target.write("".join(difflib.unified_diff(original, current, fromfile="before/src/or_discovery/cli.py", tofile="after/src/or_discovery/cli.py")))

    additions = []
    for path in sorted(set(scoped_files())):
        relative = path.relative_to(WORKSPACE).as_posix()
        if relative not in baseline:
            additions.append({"path": relative, "absolute_path": str(path), "sha256": fingerprint(path), "size_bytes": path.stat().st_size})
    manifest = {"baseline_files": len(baseline), "unchanged": unchanged, "modified": modified, "deleted": missing,
                "added": additions, "manifest_self": str(output / "file-changes.json"),
                "self_note": "This manifest is listed separately to avoid a circular self hash."}
    write_json_new(output / "file-changes.json", manifest)
    print(json.dumps({"baseline_files": len(baseline), "unchanged": unchanged, "modified": [entry["path"] for entry in modified], "deleted": len(missing),
                      "source_modules": len(source_inventory["source_modules"]), "tests": source_inventory["test_count"], "added_files_in_manifest": len(additions), "evidence": str(output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
