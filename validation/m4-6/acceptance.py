"""Retained M4.6 local-file round trips with the real installed Lean kernel.

This constructs explicit TEST_ONLY arithmetic data, never a real user approval.
No Danus/Archon process, model API, or fake proof backend is invoked.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tests.proof_fixtures import fixture
from or_discovery.proof_preparation.attestation import show_attestation
from or_discovery.proof_preparation.packages import load_package
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.service import ProofPreparationService
from or_discovery.proof_execution.service import ProofExecutionService


def save(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def main():
    workspace = Path.cwd()
    root = workspace / "validation/m4-6/acceptance"
    root.mkdir(exist_ok=False)
    data = fixture(root / "TEST_ONLY")
    snapshot_before = data["path"].read_bytes()
    prepared = ProofPreparationService(SnapshotRegistry(data["path"], allow_test_fixture=True)).prepare(
        data["project_id"], data["conjecture_id"], 1, root / "preparation")
    assert prepared["package_path"]
    package = load_package(prepared["package_path"])
    task = package["task"]
    proofs = {}
    for kind, body in (("valid", "intro x hx\n  rfl"), ("invalid", "decide")):
        target = root / ("TEST_ONLY-returned-" + kind + ".lean")
        with target.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(f"theorem {task['theorem_name']} : {task['goal']} := by\n  {body}\n")
        proofs[kind] = target
    environment = workspace / "validation/m4-5/lean-environment-final/environment.json"
    service = ProofExecutionService()
    results = []
    attestations = []
    for backend in ("danus", "archon"):
        result = service.run(prepared["package_path"], backend, proofs["valid"], root / "jobs", environment,
                             allow_test_fixture=True)
        results.append(result)
        print(backend, result["status"], result["error"], flush=True)
        if result["status"] == "proof_kernel_verified":
            attestation = show_attestation(result["attestation_path"])
            attestations.append({"path": result["attestation_path"], "content_hash": attestation["content_hash"],
                                 "scope": attestation["verification_scope"],
                                 "file_sha256": hashlib.sha256(Path(result["attestation_path"]).read_bytes()).hexdigest()})
    failed = service.run(prepared["package_path"], "archon", proofs["invalid"], root / "jobs", environment,
                         allow_test_fixture=True)
    results.append(failed)
    print("negative", failed["status"], failed["error"], flush=True)
    report = {"schema_version": 1, "created_at": datetime.now(timezone.utc).isoformat(),
              "fixture_only": True, "mathematical_scope": "For every natural n in {0,1}, n = n.",
              "package_path": prepared["package_path"], "environment": str(environment),
              "results": results, "attestations": attestations,
              "native_backend_executions": 0, "paid_api_calls": 0,
              "real_user_approvals_created": 0, "knowledge_graph_writes": 0,
              "formal_research_verification": False,
              "fixture_snapshot_unchanged": data["path"].read_bytes() == snapshot_before}
    save(root / "results.json", report)
    assert all(r["status"] == "proof_kernel_verified" for r in results[:2]), "Inspect retained collection/Lean logs"
    assert len(attestations) == 2
    assert failed["status"] == "proof_compile_failed" and failed["attestation_path"] is None
    assert not any(r["research_formal_verification"] for r in results)
    assert report["fixture_snapshot_unchanged"]
    print("ACCEPTANCE_PASSED: 2 real Lean attestations, 1 real compilation failure, 0 native/model executions", flush=True)


if __name__ == "__main__":
    main()
