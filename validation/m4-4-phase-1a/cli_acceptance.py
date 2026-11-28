"""Actual CLI acceptance on two frozen reports; never runs a new experiment."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from or_discovery.optimization.base import canonical
from or_discovery.storage import write_json_new

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
PROPERTIES = ROOT/"validation/milestone-4-3-implementation/cli-demo-accepted/properties"
PROJECT_MANIFEST = ROOT/"validation/milestone-4-implementation/cli-demo/project.json"
COMMANDS, CASES = [], []
ENV = {k:v for k,v in os.environ.items() if not k.startswith("OR_DISCOVERY_")}
ENV["PYTHONIOENCODING"] = "utf-8"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def call(label, args, expected=0):
    argv = [str(v) for v in args]
    response = subprocess.run(argv, cwd=ROOT, env=ENV, capture_output=True, encoding="utf-8", timeout=45)
    payload = json.loads(response.stdout) if response.stdout.lstrip().startswith("{") else response.stdout
    entry = {"label":label,"argv":argv,"returncode":response.returncode,"expected":expected,
             "stdout":payload,"stderr":response.stderr}
    write_json_new(OUT/"cli-commands"/(label+".json"), entry)
    COMMANDS.append(entry)
    assert response.returncode == expected, (label,response.returncode,response.stderr,payload)
    return payload


ENTRY = [sys.executable,"-m","or_discovery.conjectures"]
call("new-module-help", [*ENTRY,"--help"])
call("frozen-console-help", [ROOT/".venv/Scripts/or-discovery.exe","--help"])
call("frozen-root-module-help", [sys.executable,"-m","or_discovery","--help"])
for label, identifier in (("monotonicity","9e4f4757-0f22-4186-8107-8bfbba92c425"),
                          ("submodularity","9cd1d300-e092-4d3a-abdb-59839cbcb839")):
    original = json.loads((PROPERTIES/"reports"/(identifier+".json")).read_text(encoding="utf-8"))
    project_id = original["metadata"]["project_id"]
    sources = original["tested_experiments"]
    stores = []
    for source in sources:
        path = Path(source["source"]["record_path"])
        assert path.parent.name == "records" and path.stem == source["experiment_id"]
        record = json.loads(path.read_text(encoding="utf-8"))
        assert record["project_id"] == project_id
        assert record["model_hash"] == source["model_hash"]
        assert sha(path) == source["source"]["record_sha256"]
        if path.parent.parent not in stores:
            stores.append(path.parent.parent)
    roots = [PROPERTIES,*stores,PROJECT_MANIFEST.parent]
    scope = ["--project-id",project_id,"--properties-root",PROPERTIES,"--property-id",identifier]
    for root in roots:
        scope += ["--approved-source-root",root]
    for store in stores:
        scope += ["--experiments-root",store]
    inspected = call(label+"-inspect", [*ENTRY,"evidence","inspect-report",*scope])
    assert inspected["source_closure_validated"] is True
    case_root = OUT/"real-cases"/label
    closed = call(label+"-close", [*ENTRY,"evidence","close",*scope,"--output-root",case_root,
        "--project-manifest",PROJECT_MANIFEST,"--research-question","Trace the complete original inventory property evidence and every stored violation"])
    verify_args = [*ENTRY,"evidence","verify","--bundle",closed["bundle_path"]]
    for root in roots:
        verify_args += ["--approved-source-root",root]
    for store in stores:
        verify_args += ["--experiments-root",store]
    verified = call(label+"-verify", verify_args)
    assert verified["valid"] and verified["freshness"] == "current"
    snapshot_only = call(label+"-verify-snapshot-only", [*ENTRY,"evidence","verify","--bundle",closed["bundle_path"]], expected=2)
    assert snapshot_only["valid"] and snapshot_only["original_source_checks"] == "not_requested"
    bundle = json.loads(Path(closed["bundle_path"]).read_text(encoding="utf-8"))
    assert bundle["content_sha256"] == hashlib.sha256(canonical({k:v for k,v in bundle.items() if k!="content_sha256"}).encode("utf-8")).hexdigest()
    refs = {r["ref_id"]:r for r in bundle["payload"]["refs"]}
    source_summary = []
    for ref in refs.values():
        artifact = ref["artifact"]
        assert Path(artifact["path"]).read_bytes() == Path(artifact["snapshot_path"]).read_bytes()
        assert sha(artifact["path"]) == artifact["file_sha256"]
        assert sha(artifact["snapshot_path"]) == artifact["snapshot_file_sha256"]
        selected = json.loads(Path(artifact["snapshot_path"]).read_text(encoding="utf-8-sig"))
        for token in ref["locator"]["json_pointer"].split("/")[1:]:
            token = token.replace("~1","/").replace("~0","~")
            selected = selected[int(token)] if isinstance(selected,list) else selected[token]
        assert hashlib.sha256(canonical(selected).encode("utf-8")).hexdigest() == ref["selected_payload_sha256"]
        assert set(ref["parent_ref_ids"]).issubset(refs)
        if ref["kind"] != "counterexample":
            source_summary.append({"kind":ref["kind"],"original_path":artifact["path"],"original_file_sha256":artifact["file_sha256"],
                "snapshot_path":artifact["snapshot_path"],"snapshot_file_sha256":artifact["snapshot_file_sha256"]})
    row_index = json.loads(Path(closed["row_index_path"]).read_text(encoding="utf-8"))["payload"]["reports"][0]
    assert len(row_index["rows"]) == len(original["difference_values"])
    for position,row in enumerate(row_index["rows"]):
        assert row["row_index"] == position
        assert row["json_pointer"] == f"/difference_values/{position}"
        assert row["row_sha256"] == hashlib.sha256(canonical(original["difference_values"][position]).encode("utf-8")).hexdigest()
    violated = sum(r["status"]=="violated" for r in original["difference_values"])
    assert len(bundle["payload"]["counterexample_refs"]) == violated
    CASES.append({"label":label,"property_report_id":identifier,"experiment_ids":[s["experiment_id"] for s in sources],
        "project_id":project_id,"property_type":original["property_type"],"model_hashes":bundle["payload"]["model_hashes"],
        "source_hashes":source_summary,"difference_row_count":len(original["difference_values"]),"violated_row_count":violated,
        "counterexample_ref_count":len(bundle["payload"]["counterexample_refs"]),"difference_rows":row_index["rows"],
        "completeness":closed["completeness"],"freshness":closed["freshness"],"bundle_path":closed["bundle_path"],
        "bundle_id":bundle["record_id"],"bundle_content_sha256":bundle["content_sha256"],"row_index_path":closed["row_index_path"]})
    if label == "monotonicity":
        before = sha(closed["bundle_path"])
        call("output-collision", [*ENTRY,"evidence","close",*scope,"--output-root",case_root,"--research-question","Trace the evidence"], expected=2)
        assert sha(closed["bundle_path"]) == before
write_json_new(OUT/"real-closure-cases.json", {"status":"passed","cases":CASES,"command_count":len(COMMANDS)})
with (OUT/"cli-validation.log").open("x",encoding="utf-8",newline="\n") as f:
    for command in COMMANDS:
        f.write(json.dumps(command,ensure_ascii=False,allow_nan=False)+"\n")
print(json.dumps({"status":"passed","commands":len(COMMANDS),"cases":len(CASES),"rows":[c["difference_row_count"] for c in CASES]}))
