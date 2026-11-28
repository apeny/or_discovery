"""Reproducible offline M4.3 acceptance study; all outputs use new files.

Original M4.2 records, sources, registry and databases are read only.
No human approval is fabricated: the actual KG append is deliberately refused.
"""

from collections import Counter
import copy
import json
import os
from pathlib import Path
import subprocess
import sys

from or_discovery.agent_models import fingerprint
from or_discovery.discovery.actions import OptimalActionSetAnalyzer
from or_discovery.discovery.counterexamples import CounterexampleSearch
from or_discovery.discovery.data import PropertyDataExtractor
from or_discovery.discovery.detectors import MonotonicityDetector, DiscreteConvexityDetector, SubmodularityDetector, SupermodularityDetector
from or_discovery.discovery.sensitivity import ParameterSensitivityAnalyzer
from or_discovery.discovery.storage import PropertyStore
from or_discovery.discovery.structure import ThresholdStructureDetector
from or_discovery.experiments.engine import ExperimentEngine
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.storage import read_project, write_json_new

WORKSPACE = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).resolve().parent
output_name = sys.argv[1] if len(sys.argv) == 2 else "cli-demo"
if Path(output_name).name != output_name or output_name in {".", ".."}:
    raise ValueError("Choose a new output directory name inside this validation folder.")
DEMO = EVIDENCE / output_name
DEMO.mkdir(exist_ok=False)
OLD = WORKSPACE / "validation/milestone-4-implementation/cli-demo"
OLD_STORE = ExperimentStore(OLD / "numerical-runs")
STORE = PropertyStore(DEMO / "properties")
PROJECT = read_project(OLD / "project.json")
PRIMARY = "c7d9c889-b12b-4f76-ad7d-9970e7b82947"
BATCH = OLD_STORE.load_batch("0a7c6307-acfc-4b4c-a3eb-6c9c0e5936c1")
environment = {key: value for key, value in os.environ.items() if not key.startswith("OR_DISCOVERY_")}
environment.update(OR_DISCOVERY_LLM_PROVIDER="mock", OR_DISCOVERY_LLM_MODEL="mock-v1", PYTHONIOENCODING="utf-8")
commands = []


def cli(label, args, expected=0):
    result = subprocess.run(list(map(str, args)), cwd=WORKSPACE, env=environment, capture_output=True, encoding="utf-8", timeout=40)
    payload = json.loads(result.stdout) if result.stdout.lstrip().startswith("{") else result.stdout
    write_json_new(DEMO / "commands" / (label + ".json"), {"argv": list(map(str, args)), "returncode": result.returncode,
                  "expected_returncode": expected, "stdout": payload, "stderr": result.stderr})
    commands.append({"label": label, "returncode": result.returncode, "expected": expected})
    if result.returncode != expected:
        raise RuntimeError(f"{label}: unexpected exit {result.returncode}: {result.stderr}")
    return payload


def discovery(label, *args, expected=0):
    return cli(label, [sys.executable, "-m", "or_discovery.discovery", "--root", STORE.root,
                       "--experiments-root", OLD_STORE.root, *args], expected)


print("Auditing every preserved numerical artifact", flush=True)
extractor = PropertyDataExtractor()
datasets, analyses, audits = {}, {}, []
for record in OLD_STORE.list(limit=1000):
    path = OLD_STORE.path(record.experiment_id)
    before = fingerprint(path)
    data = extractor.from_file(path)
    analysis = OptimalActionSetAnalyzer().analyze(data)
    analysis_path = STORE.save_analysis(analysis)
    assert fingerprint(path) == before
    datasets[record.experiment_id], analyses[record.experiment_id] = data, analysis
    audits.append({"experiment_id": record.experiment_id, "artifact_path": str(path), "artifact_sha256": before,
        "model_hash": record.model_hash, "value_rows": sum(map(len, data.values.values())), "policy_rows": len(analysis.rows),
        "reachable_layers_verified": data.source["reachability_verified"],
        "maximum_bellman_residual": max(row["bellman_residual"] for row in analysis.rows),
        "numerical_tie_states": sum(row["numerical_tie"] for row in analysis.rows),
        "action_analysis_path": str(analysis_path), "action_analysis_sha256": fingerprint(analysis_path)})
write_json_new(DEMO / "original-record-audit.json", {"records": audits, "count": len(audits)})

print("Checking value and set-valued policy properties", flush=True)
chosen_ids = [PRIMARY] + [case["experiment_id"] for case in BATCH["cases"] if case["status"] == "completed"]
summaries, reports, examples = [], [], {}
for experiment_id in chosen_ids:
    data, analysis = datasets[experiment_id], analyses[experiment_id]
    detectors = [("monotonicity-0", MonotonicityDetector(axis=0)), ("monotonicity-1", MonotonicityDetector(axis=1)),
                 ("convexity-0", DiscreteConvexityDetector(axis=0)), ("convexity-1", DiscreteConvexityDetector(axis=1)),
                 ("submodularity", SubmodularityDetector()), ("supermodularity", SupermodularityDetector())]
    detectors.extend((f"{mode}-{axis}", ThresholdStructureDetector(axis=axis, mode=mode))
                     for axis in (0, 1) for mode in ("order_threshold", "own_order", "cross_substitution", "cross_complement"))
    for label, detector in detectors:
        report = detector.detect(data, analysis) if isinstance(detector, ThresholdStructureDetector) else detector.detect(data)
        path = STORE.save(report)
        reports.append(report)
        summaries.append({"experiment_id": experiment_id, "capacity": data.parameters["capacity"], "horizon": data.horizon,
            "demand_0": data.configuration["demand"][0], "label": label, "property_id": report.property_id,
            "status": report.status, "checked_stencils": len(report.difference_values), "tested_state_count": report.tested_state_count,
            "tested_periods": report.tested_periods, "counterexample": report.counterexamples[0] if report.counterexamples else None,
            "report_path": str(path), "report_sha256": fingerprint(path)})
        if report.counterexamples:
            examples.setdefault(label, report.counterexamples[0])
write_json_new(DEMO / "property-study.json", {"count": len(summaries), "status_counts": dict(Counter(row["status"] for row in summaries)),
    "finite_point_reports": summaries, "first_observed_counterexample_by_check": examples,
    "formal_verification": False, "evidence_level": "experimentally_observed"})

print("Comparing finite parameter points using the frozen Experiment Engine", flush=True)
engine = ExperimentEngine(ExperimentStore(DEMO / "parameter-experiments"))
base = copy.deepcopy(BATCH["request"]["base_configuration"])
studies = [
    ("horizon", ("horizon",), [dict(horizon=t) for t in (1, 2, 3)]),
    ("initial-stock", ("initial_inventory.0",), [dict(initial_inventory=[x, 0]) for x in (0, 1, 2)]),
    ("holding-cost", ("holding_cost.0",), [dict(holding_cost=[h, 1.]) for h in (0., .5, 1., 2.)]),
    ("lost-sales-cost", ("lost_sales_cost.0",), [dict(lost_sales_cost=[p, 2.]) for p in (0., 2., 4., 8.)]),
    ("ordering-cost", ("order_cost.0",), [dict(order_cost=[c, .1]) for c in (0., .1, 1., 3.)]),
    ("demand-moments", ("demand_mean.0", "demand_variance.0"), [dict(demand=[{"family": "binomial", "n": 2, "p": p}, base["demand"][1]]) for p in (.25, .5, .75)]),
    ("uniform-width", ("uniform_support_length.0",), [dict(demand=[{"family": "uniform", "low": lo, "high": hi}, base["demand"][1]]) for lo, hi in ((2, 2), (1, 3), (0, 4))]),
]
sensitivity = []
for label, axes, changes in studies:
    points = []
    for change in changes:
        record = engine.run({**base, **change}, project=PROJECT)
        points.append(extractor.from_file(engine.store.path(record.experiment_id)))
    for property_type in ("monotonicity", "convexity", "submodularity", "supermodularity", "threshold"):
        report = ParameterSensitivityAnalyzer(property_type=property_type).analyze(points, varying=axes)
        path = STORE.save(report)
        reports.append(report)
        sensitivity.append({"study": label, "property_type": property_type, "property_id": report.property_id,
            "status": report.status, "sampled_axis_values": report.tested_parameter_domain["sampled_axis_values"],
            "results": report.metadata["per_experiment_results"], "failure_boundaries": report.metadata["failure_boundaries"],
            "report_path": str(path), "report_sha256": fingerprint(path)})
write_json_new(DEMO / "parameter-studies.json", {"new_numerical_records": len(engine.store.list(limit=1000)), "studies": sensitivity,
    "scope": "finite sampled coordinates only; no continuous parameter interval is inferred"})

print("Checking actual standalone and frozen CLI commands", flush=True)
discovery("discovery-help", "--help")
discovery("inspect", "inspect", PRIMARY, "--tables")
discovery("optimal-actions", "optimal-actions", PRIMARY)
cli_reports = {}
for command in ("monotonicity", "convexity", "submodularity", "supermodularity", "threshold"):
    cli_reports[command] = discovery("property-" + command, command, PRIMARY)
discovery("cross-substitution", "threshold", PRIMARY, "--mode", "cross_substitution")
sample_report = cli_reports["convexity"]["property_id"]
discovery("show-report", "report", sample_report)
discovery("list-reports", "report")
discovery("counterexamples", "counterexamples", cli_reports["monotonicity"]["property_id"])
discovery("shrink-counterexample", "counterexamples", cli_reports["monotonicity"]["property_id"], "--shrink")
binomial_ids = [case["experiment_id"] for case in BATCH["cases"] if case["status"] == "completed"
                and datasets[case["experiment_id"]].configuration["demand"][0]["family"] == "binomial"]
discovery("capacity-sensitivity", "sensitivity", *binomial_ids, "--vary", "Q", "--property", "convexity")
discovery("capacity-demand-compare", "compare", *chosen_ids[1:], "--vary", "capacity", "--vary", "demand.0", "--property", "submodularity")
discovery("reject-incompatible-compare", "compare", *binomial_ids, expected=2)

console = WORKSPACE / ".venv/Scripts/or-discovery.exe"
cli("frozen-console-help", [console, "--help"])
root = [sys.executable, "-m", "or_discovery", "--env-file", DEMO / "no-env-file"]
cli("frozen-module-help", [*root, "--help"])
cli("library-list", [*root, "library", "list"])
cli("library-show", [*root, "library", "show", "EconCSLib"])
cli("frozen-graph-stats", [*root, "graph", "--db", OLD / "numerical-knowledge.sqlite3", "stats", "--project-id", PROJECT.id])
memory_root = DEMO / "research-memory"
session = cli("agent-session", [*root, "agent", "--memory", memory_root, "create", "--project", OLD / "project.json"])
session_id = session["id"]
discovery("link-property-agent", "link", sample_report, "--memory", memory_root, "--session-id", session_id, "--explain")
cli("agent-continue-after-restart", [*root, "agent", "--memory", memory_root, "continue", session_id,
    "--question", "Explain the tested domain and numerical evidence limits again; do not assert a theorem."])
history = cli("agent-history", [*root, "agent", "--memory", memory_root, "history", session_id])
assert history["count"] == 2
assert any(message["role"] == "assistant" for message in history["turns"][1]["context"]["messages"])
cli("legacy-csv-run", [sys.executable, "-m", "or_discovery.research", "--env-file", DEMO / "no-env-file", "run",
    WORKSPACE / "examples/sample.csv", "--project", OLD / "project.json", "--question", "Summarize these observed CSV rows.", "--output", DEMO / "legacy-csv.json"])
cli("legacy-csv-show", [sys.executable, "-m", "or_discovery.research", "show", DEMO / "legacy-csv.json"])
# The frozen reproduction command appends a NEW record to its selected store.
# Copy the original record to this run's own root before invoking that command.
isolated = ExperimentStore(DEMO / "isolated-reproduction")
isolated.save(OLD_STORE.load(PRIMARY))
cli("frozen-dp-reproduce", [sys.executable, "-m", "or_discovery.experiments", "--root", isolated.root, "reproduce", PRIMARY])
unreviewed_db = DEMO / "unreviewed-never-created.sqlite3"
discovery("reject-unreviewed-graph", "link", sample_report, "--graph-db", unreviewed_db, expected=2)
assert not unreviewed_db.exists()

# Persist a clearly PENDING template. It is not a review, and will be refused.
write_json_new(DEMO / "pending-human-review.json", {"reviewer": "", "decision": "pending", "reviewed_at": "unknown",
    "report_sha256": fingerprint(STORE.path(sample_report)), "scope": "numerical_property_only"})
source = OLD_STORE.path(PRIMARY)
before = fingerprint(source)
try:
    STORE.save(STORE.load(sample_report))
except FileExistsError:
    collision_preserved = True
else:
    raise AssertionError("Existing report was overwritten")
assert fingerprint(source) == before
write_json_new(DEMO / "results.json", {"status": "passed", "commands": commands,
    "original_records_audited": len(audits), "original_maximum_bellman_residual": max(row["maximum_bellman_residual"] for row in audits),
    "base_property_reports": len(summaries), "sensitivity_reports": len(sensitivity),
    "new_parameter_experiments": len(engine.store.list(limit=1000)), "report_count": len(STORE.list(limit=1000)),
    "study_status_counts": dict(Counter(row["status"] for row in summaries)), "project_id": PROJECT.id,
    "session_id": session_id, "sample_property_id": sample_report, "original_record_collision_preserved": collision_preserved,
    "unreviewed_graph_created": unreviewed_db.exists(), "formal_verification": False})
print(json.dumps({"status": "passed", "commands": len(commands), "reports": len(STORE.list(limit=1000)),
                  "new_parameter_experiments": len(engine.store.list(limit=1000))}), flush=True)
