"""Exclusive local spool: immutable requests and proof files, explicit completion markers.

Hashes bind a response to one job and detect edits; they are not signatures.
Workers never confer proof authority. Only the independent Lean verifier can.
"""
from datetime import datetime
import hashlib
from pathlib import Path
from uuid import UUID, uuid4

from ..agent_models import now
from ..conjectures import validation as v
from ..conjectures.generation_models import secret_present
from ..conjectures.paths import SourcePolicy
from ..proof_preparation.models import PreparationError
from ..proof_preparation.packages import load_package
from ..proof_preparation.verification import parse_proof
from ..storage import write_json_new
from .backends import capabilities
from .config import ExecutionSettings

PACKAGE_FILES = frozenset({"hashes.json", "manifest.json", "obligation.json", "assumptions.json",
                           "symbol-bindings.json", "source-references.json", "theorem-statement.lean",
                           "proof-task.json", "README.md"})
REQUEST_KEYS = frozenset({"schema_version", "record_type", "job_id", "created_at", "backend",
                          "backend_profile", "package_path", "proof_package_hash", "project_id",
                          "candidate_ref", "candidate_content_hash", "proof_obligation_hash",
                          "fixture_only", "file_hashes", "content_hash"})
RESPONSE_KEYS = frozenset({"schema_version", "record_type", "job_id", "created_at", "request_hash",
                           "proof_package_hash", "proof_file", "proof_sha256", "proof_origin",
                           "fixture_only", "kernel_checked", "formal_verification", "content_hash"})


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def seal(record):
    record["content_hash"] = v.canonical_hash(record)
    return record


def checked_record(raw, keys, record_type):
    data = v.strict_json_loads(raw)
    if not isinstance(data, dict) or set(data) != keys:
        raise PreparationError("execution_record_schema_invalid")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1 or data["record_type"] != record_type:
        raise PreparationError("execution_record_version_invalid")
    expected = v.canonical_hash({k: value for k, value in data.items() if k != "content_hash"})
    if data["content_hash"] != expected:
        raise PreparationError("execution_record_hash_mismatch", "stale")
    try:
        if str(UUID(data["job_id"])) != data["job_id"]:
            raise ValueError()
        if datetime.fromisoformat(data["created_at"]).utcoffset() is None:
            raise ValueError()
    except (TypeError, ValueError, AttributeError):
        raise PreparationError("execution_record_identity_or_time_invalid") from None
    if secret_present(data):
        raise PreparationError("credential_like_execution_record_rejected")
    return data


def read_policy(root, settings):
    return SourcePolicy([str(root)], [str(root)], None,
                        max_file_bytes=settings.max_package_bytes,
                        max_total_bytes=16 * settings.max_package_bytes)


def binding(package):
    obligation = package["obligation"]
    return {"proof_package_hash": package["proof_package_hash"],
            "project_id": obligation["project_id"], "candidate_ref": obligation["candidate_ref"],
            "candidate_content_hash": obligation["candidate_content_hash"],
            "proof_obligation_hash": obligation["content_hash"], "fixture_only": obligation["fixture_only"]}


def require_fixture_permission(package, allowed):
    if package["obligation"]["fixture_only"] and allowed is not True:
        raise PreparationError("test_fixture_requires_explicit_acknowledgement", "blocked")


def render_handoff(package, job_id, backend):
    task = package["task"]
    scope = "TEST ONLY: isolated fixture, never a real approval." if package["obligation"]["fixture_only"] else "Approved research candidate; approval must remain current."
    return (f"# OR-Discovery proof request {job_id}\n\nTarget backend: {backend}\n\n{scope}\n\n"
            f"Package SHA256: {package['proof_package_hash']}\n\n"
            "The package defines an unproved proposition. Preserve its goal and assumptions.\n"
            "Return one UTF-8 Lean theorem in this exact form:\n\n```lean\n"
            f"theorem {task['theorem_name']} : {task['goal']} := by\n"
            "  <a proof using the allowed tactics>\n```\n\n"
            "The angle-bracket line is an instruction, not a Lean proof.\n"
            "Allowed proof lines: rfl, decide, constructor, intro <names>, or unfold <the supplied goal>.\n"
            "No imports, extra declarations, sorry, custom axioms, native_decide, or executable commands.\n"
            "Use python -m or_discovery.proof_execution receive --job <this job directory> "
            "--proof <returned.lean> to publish a candidate; add --allow-test-fixture for a TEST ONLY request.\n"
            "Only a subsequent independent Lean check can create an attestation.\n\n"
            "## Unproved statement\n\n```lean\n" + package["source"] + "\n```\n")


def dispatch(package_path, backend, output_root, *, allow_test_fixture=False, settings=None):
    settings = settings or ExecutionSettings()
    profile = capabilities(backend)
    package = load_package(package_path)
    require_fixture_permission(package, allow_test_fixture)
    source = Path(package["path"])
    source_policy = read_policy(source, settings)
    raw_files = {"package/" + name: source_policy.read(source / name) for name in sorted(PACKAGE_FILES)}
    if sum(map(len, raw_files.values())) > settings.max_package_bytes:
        raise PreparationError("execution_package_size_limit")
    job_id = str(uuid4())
    job_root = Path(output_root).absolute() / job_id
    # All live authorization/evidence sources must also be protected from output overlap.
    context = package["obligation"]["authorization"]["source_context"]
    inputs = [str(source), context["path"],
              *(item["path"] for item in package["obligation"]["authorization"]["evidence_source_manifest"])]
    policy = SourcePolicy(inputs, inputs, str(job_root))
    job_root = policy.output(job_root)
    handoff_name = "handoff/" + profile["input_file"]
    raw_files[handoff_name] = render_handoff(package, job_id, backend).encode("utf-8")
    request = seal({"schema_version": 1, "record_type": "proof_execution_request", "job_id": job_id,
                    "created_at": now(), "backend": backend, "backend_profile": profile,
                    "package_path": str(source), **binding(package),
                    "file_hashes": {name: digest(raw) for name, raw in raw_files.items()}})
    if secret_present(request):
        raise PreparationError("credential_like_execution_record_rejected")
    job_root.mkdir(parents=True, exist_ok=False)
    for name, raw in raw_files.items():
        target = policy.output(job_root / name)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
    # Recheck the live package after copying and before publishing the job.
    if load_package(source)["proof_package_hash"] != package["proof_package_hash"]:
        raise PreparationError("execution_package_changed", "stale")
    write_json_new(policy.output(job_root / "request.json"), request)
    with policy.output(job_root / "READY").open("xb"):
        pass
    return {"schema_version": 1, "job_path": str(job_root), "job_id": job_id,
            "request_hash": request["content_hash"], "status": "waiting_for_proof",
            "backend": backend, "transport": "local_file_spool_v1", "native_agent_executed": False,
            "fixture_only": request["fixture_only"], "kernel_checked": False, "formal_verification": False}


def load_job(job_path, *, allow_test_fixture=False, settings=None):
    settings = settings or ExecutionSettings()
    root = Path(job_path).absolute()
    policy = read_policy(root, settings)
    if policy.read(root / "READY") != b"":
        raise PreparationError("execution_job_not_published")
    request = checked_record(policy.read(root / "request.json"), REQUEST_KEYS, "proof_execution_request")
    if (request["job_id"] != root.name or
            v.canonical_hash(request["backend_profile"]) != v.canonical_hash(capabilities(request["backend"]))):
        raise PreparationError("execution_job_identity_or_backend_changed", "stale")
    package = load_package(request["package_path"])
    require_fixture_permission(package, allow_test_fixture)
    if any(v.canonical_hash(request[key]) != v.canonical_hash(value)
           for key, value in binding(package).items()):
        raise PreparationError("execution_package_binding_changed", "stale")
    profile = request["backend_profile"]
    expected_files = {"package/" + name for name in PACKAGE_FILES} | {"handoff/" + profile["input_file"]}
    if not isinstance(request["file_hashes"], dict) or set(request["file_hashes"]) != expected_files:
        raise PreparationError("execution_file_manifest_invalid")
    if ({p.name for p in (root / "package").iterdir()} != PACKAGE_FILES or
            {p.name for p in (root / "handoff").iterdir()} != {profile["input_file"]}):
        raise PreparationError("execution_unreviewed_input_files")
    for name, expected in request["file_hashes"].items():
        raw = policy.read(root / name)
        if digest(raw) != expected:
            raise PreparationError("execution_request_file_changed", "stale")
        if name.startswith("package/"):
            original = read_policy(Path(package["path"]), settings).read(Path(package["path"]) / Path(name).name)
            if raw != original:
                raise PreparationError("execution_package_copy_changed", "stale")
    expected_handoff = render_handoff(package, root.name, request["backend"]).encode("utf-8")
    if policy.read(root / "handoff" / profile["input_file"]) != expected_handoff:
        raise PreparationError("execution_handoff_semantics_changed", "stale")
    return root, request, package


def publish_proof(job_path, proof_path, *, allow_test_fixture=False, settings=None):
    settings = settings or ExecutionSettings()
    root, request, package = load_job(job_path, allow_test_fixture=allow_test_fixture, settings=settings)
    source = Path(proof_path).absolute()
    if source.suffix != ".lean":
        raise PreparationError("returned_lean_file_required")
    policy = SourcePolicy([str(source)], [str(source)], str(root / "response"),
                          max_file_bytes=settings.max_proof_bytes)
    raw = policy.read(source)
    parse_proof(raw.decode("utf-8"), package["task"])
    response = seal({"schema_version": 1, "record_type": "proof_execution_response",
                     "job_id": request["job_id"], "created_at": now(), "request_hash": request["content_hash"],
                     "proof_package_hash": package["proof_package_hash"], "proof_file": "candidate.lean",
                     "proof_sha256": digest(raw), "proof_origin": "external_file",
                     "fixture_only": request["fixture_only"], "kernel_checked": False,
                     "formal_verification": False})
    # Validate again before any output; source/approval may have changed while reading the proof.
    if load_job(root, allow_test_fixture=allow_test_fixture, settings=settings)[1] != request:
        raise PreparationError("execution_request_changed", "stale")
    target = policy.output(root / "response")
    target.mkdir(exist_ok=False)
    with policy.output(target / "candidate.lean").open("xb") as stream:
        stream.write(raw)
    write_json_new(policy.output(target / "response.json"), response)
    # An empty, exclusively created final marker is atomic even on Windows.
    with policy.output(target / "READY").open("xb"):
        pass
    return {"status": "proof_candidate_received", "response_path": str(target),
            "proof_sha256": response["proof_sha256"], "kernel_checked": False,
            "formal_verification": False, "native_agent_executed": False}


def read_response(root, request, package, settings):
    policy = read_policy(root, settings)
    target = root / "response"
    # Validate path metadata even while waiting, including unexpected links/reparse points.
    try:
        marker = policy.source(target / "READY")
    except FileNotFoundError:
        return None
    if policy.read(marker) != b"":
        raise PreparationError("execution_response_marker_invalid")
    if {p.name for p in target.iterdir()} != {"candidate.lean", "response.json", "READY"}:
        raise PreparationError("execution_response_files_invalid")
    response = checked_record(policy.read(target / "response.json"), RESPONSE_KEYS, "proof_execution_response")
    expected = {"job_id": request["job_id"], "request_hash": request["content_hash"],
                "proof_package_hash": package["proof_package_hash"], "proof_file": "candidate.lean",
                "proof_origin": "external_file", "fixture_only": request["fixture_only"],
                "kernel_checked": False, "formal_verification": False}
    if any(response[key] != value or type(response[key]) is not type(value) for key, value in expected.items()):
        raise PreparationError("execution_response_binding_invalid", "stale")
    proof = target / "candidate.lean"
    raw = policy.read(proof)
    if len(raw) > settings.max_proof_bytes:
        raise PreparationError("execution_proof_size_limit")
    if digest(raw) != response["proof_sha256"]:
        raise PreparationError("execution_response_proof_changed", "stale")
    parse_proof(raw.decode("utf-8"), package["task"])
    return response, proof
