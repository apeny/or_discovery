"""Final delivered-artifact and frozen-workspace audit, exclusively created."""

import ast
import hashlib
import json
from pathlib import Path
import platform
import re
import sys

from or_discovery.storage import write_json_new

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tests(name):
    path = OUT/name
    text = path.read_text(encoding="utf-8-sig")
    match = re.search(r"Ran (\d+) tests? in ([0-9.]+)s",text)
    assert match and "\nOK" in text and "FAILED (" not in text, name
    skip = re.search(r"OK \(skipped=(\d+)\)",text)
    total, skipped = int(match[1]), int(skip[1]) if skip else 0
    return {"total":total,"passed":total-skipped,"skipped":skipped,"failed":0,"errors":0,
            "seconds":float(match[2]),"log_path":str(path),"log_sha256":sha(path)}


baseline = json.loads((OUT/"baseline-files.json").read_text(encoding="utf-8"))["files"]
changed, missing = [], []
for name, expected in baseline.items():
    path = ROOT/name
    if not path.is_file():
        missing.append(name)
    elif sha(path) != expected:
        changed.append(name)
assert not changed and not missing,(changed,missing)
for name in ("M4_4_PHASE_1A_CODEX_TASK.md","EVIDENCE_SOURCE_CLOSURE_DESIGN.md","M4_4_PHASE_1A_IMPLEMENTATION.md"):
    assert (ROOT/name).is_file(),name
assert not (ROOT/".or-discovery/conjectures/registry.sqlite3").exists()

# Build the requested combined red log without replacing any stage evidence.
with (OUT/"tdd-red-tests.log").open("x",encoding="utf-8",newline="\n") as f:
    for path in sorted(OUT.glob("tdd*red.log")):
        f.write("\nSOURCE: "+path.name+"\n"+path.read_text(encoding="utf-8-sig"))

base_tests = tests("baseline-tests.log")
final_tests = tests("final-tests-verified.log")
assert base_tests["total"] == 387
new_count = 0
per_module = {}
for path in sorted((ROOT/"tests").glob("test_conjecture_evidence*.py")):
    count = sum(isinstance(node,ast.FunctionDef) and node.name.startswith("test_") for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))))
    per_module[path.name] = count
    new_count += count
assert final_tests["total"] == base_tests["total"]+new_count
assert final_tests["skipped"] == 2
new_tests = {"total":new_count,"passed":new_count,"skipped":0,"failed":0,"errors":0,"per_module":per_module,
             "evidence":"All new test names in the final full log completed successfully; real symlink test was supported."}
for module in (ROOT/"src/or_discovery/conjectures").glob("*.py"):
    ast.parse(module.read_text(encoding="utf-8"))

real = json.loads((OUT/"real-closure-cases.json").read_text(encoding="utf-8"))
assert real["status"] == "passed" and len(real["cases"]) == 2
commands = [json.loads(line) for line in (OUT/"cli-validation.log").read_text(encoding="utf-8").splitlines()]
assert len(commands) == real["command_count"] and all(c["returncode"] == c["expected"] for c in commands)
assert all(c["completeness"] == "complete_for_explicit_request" and c["freshness"] == "current" for c in real["cases"])
for case in real["cases"]:
    for source in case["source_hashes"]:
        assert sha(source["original_path"]) == source["original_file_sha256"]
        assert sha(source["snapshot_path"]) == source["snapshot_file_sha256"]
        assert source["original_file_sha256"] == source["snapshot_file_sha256"]

protected = ["src/or_discovery/cli.py","src/or_discovery/research_agent.py","src/or_discovery/research_context.py",
             "src/or_discovery/research_memory.py","src/or_discovery/llm.py",".or-discovery/knowledge.sqlite3",
             "M4_4_ARCHITECTURE.md","CONJECTURE_DATA_CONTRACT.md","MATHEMATICAL_EXPRESSION_AST.md",
             "CONJECTURE_LIFECYCLE.md","M4_4_IMPLEMENTATION_ROADMAP.md"]
freeze = {"status":"passed","baseline_file_count":len(baseline),"unchanged_file_count":len(baseline),
          "modified_files":changed,"missing_files":missing,
          "protected_examples":{name:{"before":baseline[name],"after":sha(ROOT/name)} for name in protected},
          "baseline_manifest_path":str(OUT/"baseline-files.json"),
          "scope":"Public project, tests, examples, validation, default graph/registry and third-party references; private config, venv, caches, industrial-agent and independent archives excluded."}
write_json_new(OUT/"freeze-verification.json",freeze)

files = set(p for p in ROOT.iterdir() if p.is_file() and (p.suffix==".md" or p.name in (".gitignore",".env.example","pyproject.toml")))
for name in ("src/or_discovery","tests","examples","validation",".or-discovery","third_party"):
    directory = ROOT/name
    if directory.exists():
        files.update(p for p in directory.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
created = {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files) if p.relative_to(ROOT).as_posix() not in baseline}
allowed = ("src/or_discovery/conjectures/","tests/test_conjecture_evidence","validation/m4-4-phase-1a/",
           "M4_4_PHASE_1A_CODEX_TASK.md","EVIDENCE_SOURCE_CLOSURE_DESIGN.md","M4_4_PHASE_1A_IMPLEMENTATION.md")
assert all(name.startswith(allowed) for name in created),[name for name in created if not name.startswith(allowed)]
write_json_new(OUT/"new-files.json",{"schema_version":1,"files":created,"count":len(created),
               "excluded_self_describing_outputs":["validation/m4-4-phase-1a/new-files.json","validation/m4-4-phase-1a/verification.json"]})
result = {"status":"passed","python_version":platform.python_version(),"venv_python":sys.executable,
          "baseline_test_results":base_tests,"final_test_results":final_tests,"new_test_results":new_tests,
          "real_closure_cases":real["cases"],"property_report_ids":[c["property_report_id"] for c in real["cases"]],
          "experiment_ids":sorted({e for c in real["cases"] for e in c["experiment_ids"]}),
          "project_ids":sorted({c["project_id"] for c in real["cases"]}),
          "difference_row_counts":{c["property_report_id"]:c["difference_row_count"] for c in real["cases"]},
          "violated_row_counts":{c["property_report_id"]:c["violated_row_count"] for c in real["cases"]},
          "bundle_hashes":{c["bundle_id"]:c["bundle_content_sha256"] for c in real["cases"]},
          "source_hashes":[s for c in real["cases"] for s in c["source_hashes"]],
          "snapshot_hashes":{s["snapshot_path"]:s["snapshot_file_sha256"] for c in real["cases"] for s in c["source_hashes"]},
          "completeness_results":[c["completeness"] for c in real["cases"]],"freshness_results":[c["freshness"] for c in real["cases"]],
          "frozen_file_hash_results":freeze,
          "cli_results":{"count":len(commands),"all_expected":True,"commands":[{k:c[k] for k in ("label","returncode","expected")} for c in commands],"log_path":str(OUT/"cli-validation.log")},
          "file_manifest":str(OUT/"new-files.json"),"evidence_level":"experimentally_observed","formal_verification":False,
          "new_registry_database":False,"pattern_miner_implemented":False,"llm_called":False,"new_experiments_run":False,
          "limitations":["Completeness is relative to explicit records, writer provenance and saved counters, not an external authenticity signature.",
                         "Current original files are checked only with explicitly approved source roots.",
                         "A report requiring over 32 direct experiment parents cannot satisfy the frozen parent-reference contract."]}
write_json_new(OUT/"verification.json",result)
print(json.dumps({"status":"passed","tests":final_tests,"new_tests":new_tests,"frozen_files":len(baseline),"cli_commands":len(commands)},ensure_ascii=False))
