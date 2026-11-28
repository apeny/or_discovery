"""Independently check saved arithmetic/provenance and preserve frozen assets.

Uses explicit inventory formulas, not detector outputs to produce new claims.
Run once after documentation; every output is exclusively created.
"""

from collections import Counter
import hashlib
from itertools import product
import json
import math
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

from or_discovery.discovery.actions import OptimalActionSetAnalyzer
from or_discovery.discovery.data import PropertyDataExtractor
from or_discovery.discovery.storage import PropertyStore
from or_discovery.storage import write_json_new

WORKSPACE = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).resolve().parent
DEMO = EVIDENCE / "cli-demo-accepted"
BASELINE = json.loads((EVIDENCE / "baseline-files.json").read_text(encoding="utf-8-sig"))["files"]
RESULT_PATH = EVIDENCE / "delivery-verification.json"
INVENTORY_PATH = EVIDENCE / "created-files.json"
assert not RESULT_PATH.exists() and not INVENTORY_PATH.exists(), "Verification outputs already exist"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def preserved():
    failures = [name for name, expected in BASELINE.items() if not (WORKSPACE/name).is_file() or sha(WORKSPACE/name) != expected]
    assert not failures, failures
    old = WORKSPACE / "validation/milestone-4-implementation"
    added = [p.relative_to(WORKSPACE).as_posix() for p in old.rglob("*") if p.is_file() and p.relative_to(WORKSPACE).as_posix() not in BASELINE]
    assert not added, added


preserved()
for name in ("MATHEMATICAL_DISCOVERY_DESIGN.md", "PROPERTY_TESTING_DESIGN.md", "MILESTONE_4_3_IMPLEMENTATION.md"):
    assert (WORKSPACE/name).is_file(), name
baseline_log = (EVIDENCE / "baseline-tests.log").read_text(encoding="utf-8-sig")
final_log = (EVIDENCE / "all-tests-final.log").read_text(encoding="utf-8-sig")
assert "Ran 318 tests" in baseline_log and "OK (skipped=2)" in baseline_log
assert "Ran 387 tests" in final_log and "OK (skipped=2)" in final_log
assert "FAILED (" not in final_log
demo_results = json.loads((DEMO / "results.json").read_text(encoding="utf-8"))
assert demo_results["original_records_audited"] == 21
assert len(demo_results["commands"]) == 29
assert all(row["returncode"] == row["expected"] for row in demo_results["commands"])

# Persist the complete action analysis of all 24 new parameter experiments too.
q_store = PropertyStore(DEMO / "parameter-q-audit")
for record_path in sorted((DEMO/"parameter-experiments/records").glob("*.json")):
    analysis = OptimalActionSetAnalyzer().analyze(PropertyDataExtractor().from_file(record_path))
    q_store.save_analysis(analysis)

records, paths, q_cache = {}, {}, {}


def source_record(reference):
    path = Path(reference["record_path"])
    assert reference["hash_kind"] == "file_sha256"
    assert sha(path) == reference["record_sha256"]
    record = json.loads(path.read_text(encoding="utf-8"))
    identifier = record["experiment_id"]
    if identifier in records:
        assert record == records[identifier]
    records[identifier], paths[identifier] = record, path
    return record


def table(record):
    return {(row["period"], tuple(row["state"])): row["value"] for row in record["objective_values"]["value_function"]}


def all_q(record, period, state):
    key = (record["experiment_id"], period, tuple(state))
    if key in q_cache:
        return q_cache[key]
    config = record["configuration"]
    pmfs = [p["effective_pmf"] for p in record["demand_distribution"]["products"]]
    joint = [(d1, d2, p1*p2) for (d1, p1), (d2, p2) in product(*pmfs)]
    mass = math.fsum(row[2] for row in joint)
    values = table(record)
    result = {}
    for q1 in range(config["capacity"]+1):
        for q2 in range(config["capacity"]-q1+1):
            action = (q1, q2)
            terms = []
            for d1, d2, probability in joint:
                demand = (d1, d2)
                ending = tuple(max(state[i]+action[i]-demand[i], 0) for i in (0, 1))
                cost = math.fsum(config["order_cost"][i]*action[i] + config["holding_cost"][i]*ending[i]
                                 + config["lost_sales_cost"][i]*max(demand[i]-state[i]-action[i], 0) for i in (0, 1))
                terms.append(probability/mass*(cost+values[(period+1, ending)]))
            result[action] = math.fsum(terms)
    q_cache[key] = result
    return result


q_rows = 0
analysis_paths = list((DEMO/"properties/actions").glob("*.json")) + list((q_store.root/"actions").glob("*.json"))
analysis_hashes = set()
for path in sorted(analysis_paths):
    analysis = json.loads(path.read_text(encoding="utf-8"))
    assert analysis["formal_verification"] is False
    reference = analysis["provenance"]["original_source"]
    record = source_record(reference)
    assert analysis["model_hash"] == record["model_hash"]
    assert len(analysis["rows"]) == len(record["optimal_policy"])
    analysis_hashes.add(analysis["integrity_hash"])
    for row in analysis["rows"]:
        expected = all_q(record, row["period"], row["state"])
        saved = {tuple(v["action"]): v["q_value"] for v in row["q_values"]}
        assert set(expected) == set(saved)
        assert all(abs(saved[action]-expected[action]) <= 1e-12 for action in expected)
        minimum = min(expected.values())
        assert row["strict_optimal_actions"] == [list(a) for a in sorted(expected) if expected[a] == minimum]
        numerical = [list(a) for a in sorted(expected) if expected[a]-minimum <= analysis["tolerance"]]
        assert row["optimal_actions"] == numerical
        assert row["optimal_action_count"] == len(numerical)
        assert row["unique_optimal"] == (len(numerical) == 1)
        assert row["numerical_tie"] == (len(numerical) > 1)
        assert abs(minimum-table(record)[(row["period"], tuple(row["state"]))]) <= record["numerical_tolerance"]
        ordered = sorted(expected.values())
        gap = ordered[1]-ordered[0] if len(ordered) > 1 else None
        assert row["runner_up_gap"] == gap
        distinct = [value-minimum for value in ordered if value > minimum]
        assert row["next_distinct_gap"] == (min(distinct) if distinct else None)
        q_rows += 1

property_rows = 0
reports = PropertyStore(DEMO/"properties").list(limit=1000)
assert len(reports) == 183
for report in reports:
    for source in report.tested_experiments:
        record = source_record(source["source"])
        assert source["experiment_id"] == record["experiment_id"]
        assert source["model_hash"] == record["model_hash"]
        assert source["code_provenance"] == record["code_provenance"]
    if report.property_type == "threshold_structure":
        assert report.metadata["action_analysis_hash"] in analysis_hashes
    kind = report.metadata.get("underlying_property", report.property_type)
    options = report.metadata.get("detector_options", report.metadata)
    axis = options.get("axis", 0)
    mode = options.get("mode", "order_threshold")
    for row in report.difference_values:
        record = records[row["experiment_id"]]
        assert row["period"] < record["horizon"], "Accepted default discovery must exclude terminal stencils"
        values = table(record)
        assert row["values"] == [values[(row["period"], tuple(state))] for state in row["states"]]
        if "action_values" in row:
            response = 1-axis if mode.startswith("cross_") else axis
            sets = []
            for action_row in row["action_values"]:
                q = all_q(record, row["period"], action_row["state"])
                minimum = min(q.values())
                expected = [list(a) for a in sorted(q) if q[a]-minimum <= report.tolerance]
                assert action_row["optimal_actions"] == expected
                sets.append(sorted({a[response] for a in expected}))
            if mode == "order_threshold":
                if len(sets) == 1:
                    assert 0 in sets[0] and max(sets[0]) > 0
                    assert row["status"] == "inconclusive" and row["difference"] is None
                    property_rows += 1
                    continue
                difference = int(min(sets[1]) > 0)-int(min(sets[0]) > 0)
                violated = difference > 0
            elif mode == "cross_substitution":
                difference = min(sets[1])-max(sets[0])
                violated = difference < 0
            else:
                difference = max(sets[1])-min(sets[0])
                violated = difference > 0
        else:
            coefficients = {"monotonicity": [-1, 1], "discrete_convexity": [1, -2, 1], "convexity": [1, -2, 1],
                            "submodularity": [1, -1, -1, 1], "supermodularity": [1, -1, -1, 1]}[kind]
            assert row["coefficients"] == coefficients
            anchor = row["states"][0]
            if kind in {"submodularity", "supermodularity"}:
                expected_states = [[anchor[0]+dx, anchor[1]+dy] for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1))]
                assert row["states"] == expected_states
            else:
                step = row["step"] if kind == "monotonicity" else 1
                assert step > 0
                expected_states = [[anchor[i]+(k*step if i == axis else 0) for i in (0, 1)] for k in range(len(coefficients))]
                assert row["states"] == expected_states
            difference = math.fsum(c*v for c, v in zip(coefficients, row["values"]))
            upper = kind == "submodularity" or (kind == "monotonicity" and options.get("direction", "nonincreasing") == "nonincreasing")
            violated = difference > report.tolerance if upper else difference < -report.tolerance
        assert abs(row["difference"]-difference) <= 1e-12
        assert (row["status"] == "violated") == violated
        property_rows += 1

# Independently enumerate the reachable layers of all 45 source experiments.
for record in records.values():
    config = record["configuration"]
    reached = {tuple(config["initial_inventory"])}
    values = table(record)
    demands = list(product(*[[entry[0] for entry in p["effective_pmf"]] for p in record["demand_distribution"]["products"]]))
    for period in range(record["horizon"]+1):
        assert reached == {s for (p, s) in values if p == period}
        if period == record["horizon"]:
            break
        reached = {tuple(max(state[i]+action[i]-demand[i], 0) for i in (0, 1))
                   for state in reached for q1 in range(config["capacity"]+1)
                   for q2 in range(config["capacity"]-q1+1) for action in [(q1, q2)] for demand in demands}

# Demonstrate the actual violating-report CLI, not just an empty witness list.
violated = next(r for r in reports if r.property_type == "submodularity" and r.status == "violated")
extra_commands = []
env = {k: v for k, v in os.environ.items() if not k.startswith("OR_DISCOVERY_")}
env.update(OR_DISCOVERY_LLM_PROVIDER="mock", OR_DISCOVERY_LLM_MODEL="mock-v1", PYTHONIOENCODING="utf-8")
for label, extra in (("violating-counterexamples", []), ("violating-counterexample-shrink", ["--shrink"])):
    argv = [sys.executable, "-m", "or_discovery.discovery", "--root", str(DEMO/"properties"), "counterexamples", violated.property_id, *extra]
    result = subprocess.run(argv, cwd=WORKSPACE, env=env, capture_output=True, encoding="utf-8", timeout=30)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload.get("counterexample") if extra else payload["counterexamples"]
    write_json_new(DEMO/"commands"/(label+".json"), {"argv": argv, "returncode": result.returncode, "expected_returncode": 0,
                                                   "stdout": payload, "stderr": result.stderr})
    extra_commands.append({"label": label, "returncode": 0})
preserved()

scoped = set(p for p in WORKSPACE.iterdir() if p.is_file() and (p.suffix == ".md" or p.name in {".env.example", ".gitignore", "pyproject.toml"}))
for name in ("src/or_discovery", "tests", "examples", "validation", ".or-discovery", "third_party"):
    directory = WORKSPACE/name
    if directory.exists():
        scoped.update(p for p in directory.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
created = {p.relative_to(WORKSPACE).as_posix(): sha(p) for p in sorted(scoped) if p.relative_to(WORKSPACE).as_posix() not in BASELINE}
allowed = ("src/or_discovery/discovery/", "tests/test_discovery", "tests/discovery_helpers.py", "validation/milestone-4-3-implementation/",
           "MATHEMATICAL_DISCOVERY_DESIGN.md", "PROPERTY_TESTING_DESIGN.md", "MILESTONE_4_3_IMPLEMENTATION.md")
assert all(name.startswith(allowed) for name in created), [name for name in created if not name.startswith(allowed)]
write_json_new(INVENTORY_PATH, {"schema_version": 1, "files": created, "count": len(created),
    "excluded_self_describing_outputs": [str(INVENTORY_PATH), str(RESULT_PATH)],
    "scope": "public project files; excludes private config, .venv, caches, industrial-agent and unrelated archives"})
result = {"status": "passed", "python_version": platform.python_version(), "venv_python": sys.executable,
    "baseline_test_total": 318, "final_test_total": 387, "passed_tests": 385, "skipped_tests": 2, "new_tests": 69,
    "preserved_baseline_files": len(BASELINE), "modified_baseline_files": [], "unexpected_files_in_frozen_m4": [],
    "independently_audited_source_records": len(records), "complete_action_analysis_files": len(analysis_paths),
    "independently_checked_action_states": q_rows, "independently_checked_property_rows": property_rows,
    "final_saved_reports": len(reports), "base_study_status_counts": demo_results["study_status_counts"],
    "actual_cli_commands": len(demo_results["commands"])+len(extra_commands), "extra_commands": extra_commands,
    "formal_verification": False, "human_graph_approval_provided": False, "unreviewed_graph_created": False,
    "default_graph_sha256": sha(WORKSPACE/".or-discovery/knowledge.sqlite3"),
    "file_manifest": str(INVENTORY_PATH), "earlier_demo_outputs": "cli-demo and cli-demo-final are retained intermediate evidence; cli-demo-accepted is authoritative",
    "relocation_receipt": str(EVIDENCE/"reproduction-relocation/receipt.json")}
assert len(records) == 45
write_json_new(RESULT_PATH, result)
print(json.dumps(result, ensure_ascii=False, indent=2))
