"""Automatic file collection followed by the unchanged M4.5 Lean authority."""
import math
from pathlib import Path
import time
from uuid import uuid4

from ..agent_models import now
from ..conjectures.paths import SourcePolicy
from ..proof_preparation.attestation import show_attestation
from ..proof_preparation.environment import LeanEnvironment
from ..proof_preparation.models import PreparationError
from ..proof_preparation.verification import ProofVerifier
from ..storage import write_json_new
from .config import ExecutionSettings
from .transport import dispatch, load_job, publish_proof, read_response, seal


def check_attestation(attempt, request, package, response):
    if (attempt.get("status") != "proof_kernel_verified" or attempt.get("kernel_checked") is not True
            or attempt.get("formal_verification") is not True or not attempt.get("attestation_path")):
        raise PreparationError("execution_kernel_attestation_missing")
    attestation = show_attestation(attempt["attestation_path"])
    expected = {
        "project_id": request["project_id"], "candidate_ref": request["candidate_ref"],
        "candidate_content_hash": request["candidate_content_hash"],
        "proof_obligation_hash": request["proof_obligation_hash"],
        "proof_package_hash": request["proof_package_hash"], "proof_source_hash": response["proof_sha256"],
        "assumptions_hash": package["manifest"]["assumptions_hash"],
        "theorem_name": package["task"]["theorem_name"],
        "verification_scope": "isolated_test_fixture" if request["fixture_only"] else "approved_research_candidate",
    }
    if any(attestation[key] != value for key, value in expected.items()):
        raise PreparationError("execution_attestation_binding_mismatch", "stale")
    return attestation


class ProofExecutionService:
    def __init__(self, settings=None):
        self.settings = settings or ExecutionSettings()
        if type(self.settings) is not ExecutionSettings:
            raise ValueError("ExecutionSettings required")

    def dispatch(self, package, backend, output_root, *, allow_test_fixture=False):
        return dispatch(package, backend, output_root, allow_test_fixture=allow_test_fixture,
                        settings=self.settings)

    def receive(self, job, proof, *, allow_test_fixture=False):
        return publish_proof(job, proof, allow_test_fixture=allow_test_fixture, settings=self.settings)

    def collect(self, job, environment, *, wait_seconds=0, allow_test_fixture=False):
        if (isinstance(wait_seconds, bool) or not isinstance(wait_seconds, (int, float))
                or not math.isfinite(wait_seconds) or not 0 <= wait_seconds <= self.settings.max_wait_seconds):
            raise PreparationError("execution_wait_limit_invalid")
        # Do not write into an unrecognized job or bypass its live authorization.
        root, request, package = load_job(job, allow_test_fixture=allow_test_fixture, settings=self.settings)
        collection_root = root / "collections" / str(uuid4())
        inputs = [str(root / name) for name in ("request.json", "READY", "package", "handoff", "response")]
        inputs.append(package["path"])
        policy = SourcePolicy(inputs, inputs, str(collection_root))
        collection_root = policy.output(collection_root)
        collection_root.mkdir(parents=True, exist_ok=False)
        started = time.monotonic()
        result = {"schema_version": 1, "record_type": "proof_execution_collection", "created_at": now(),
                  "job_id": request["job_id"], "request_hash": request["content_hash"],
                  "proof_package_hash": request["proof_package_hash"], "backend": request["backend"],
                  "transport": "local_file_spool_v1", "native_agent_executed": False, "model_api_calls": 0,
                  "fixture_only": request["fixture_only"], "status": "waiting_for_proof", "error": None,
                  "kernel_checked": False, "formal_verification": False, "research_formal_verification": False,
                  "timed_out": False, "attempt_path": None, "attestation_path": None,
                  "verification_scope": None}
        try:
            while True:
                _, current, package = load_job(root, allow_test_fixture=allow_test_fixture, settings=self.settings)
                if current != request:
                    raise PreparationError("execution_request_changed", "stale")
                received = read_response(root, request, package, self.settings)
                if received is not None:
                    break
                remaining = wait_seconds - (time.monotonic() - started)
                if remaining <= 0:
                    result["timed_out"] = wait_seconds > 0
                    break
                time.sleep(min(self.settings.poll_interval, remaining))
            if received is not None:
                response, proof = received
                env = LeanEnvironment(environment) if environment is not None else None
                # Keep native tool paths short on Windows. Each M4.5 attempt still gets a fresh UUID.
                kernel_root = SourcePolicy(inputs, inputs, str(root / "kernel")).output(root / "kernel")
                attempt = ProofVerifier(env).verify(package["path"], proof, kernel_root,
                                                    timeout=self.settings.verification_timeout)
                result.update(status=attempt["status"], error=attempt["error"], attempt_path=attempt["path"],
                              proof_sha256=response["proof_sha256"], proof_origin=response["proof_origin"])
                if attempt["status"] == "proof_kernel_verified":
                    _, current, current_package = load_job(root, allow_test_fixture=allow_test_fixture,
                                                           settings=self.settings)
                    current_response = read_response(root, current, current_package, self.settings)
                    if current != request or current_response is None or current_response[0] != response:
                        raise PreparationError("execution_inputs_changed_during_verification", "stale")
                    attestation = check_attestation(attempt, request, package, response)
                    result.update(kernel_checked=True, formal_verification=True,
                                  research_formal_verification=not request["fixture_only"],
                                  attestation_path=attempt["attestation_path"],
                                  attestation_hash=attestation["content_hash"],
                                  verification_scope=attestation["verification_scope"])
        except (OSError, ValueError, KeyError, TypeError, UnicodeError) as exc:
            state = getattr(exc, "status", "result_rejected")
            result.update(status=state if state in {"blocked", "stale"} else "result_rejected",
                          error=getattr(exc, "code", "execution_input_invalid"), kernel_checked=False,
                          formal_verification=False, research_formal_verification=False,
                          attestation_path=None, verification_scope=None)
        result["elapsed_seconds"] = round(time.monotonic() - started, 6)
        result["record_path"] = str(collection_root / "collection.json")
        write_json_new(policy.output(collection_root / "collection.json"), seal(result))
        return result

    def run(self, package, backend, proof, output_root, environment, *, allow_test_fixture=False):
        job = self.dispatch(package, backend, output_root, allow_test_fixture=allow_test_fixture)
        self.receive(job["job_path"], proof, allow_test_fixture=allow_test_fixture)
        return self.collect(job["job_path"], environment, allow_test_fixture=allow_test_fixture)
