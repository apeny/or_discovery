"""Offline M4.6 contracts and adversarial file-handoff checks."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import threading
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture, save_changed
from or_discovery.proof_preparation.models import PreparationError
from or_discovery.proof_preparation.packages import load_package
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.service import ProofPreparationService
from or_discovery.proof_execution.backends import capabilities
from or_discovery.proof_execution.cli import main
from or_discovery.proof_execution.config import ExecutionSettings, load_settings
from or_discovery.proof_execution.service import ProofExecutionService, check_attestation
from or_discovery.proof_execution.transport import load_job, seal, digest, PACKAGE_FILES


class ExecutionConfigTests(FileTestCase):
    def test_defaults_do_not_need_credentials_or_external_dependencies(self):
        settings = load_settings(environ={}, env_file=None)
        self.assertEqual(settings, ExecutionSettings())
        self.assertFalse(hasattr(settings, "api_key"))

    def test_process_settings_override_dotenv_without_persisting_values(self):
        path = self.write("settings.env", "OR_DISCOVERY_PROOF_TIMEOUT_SECONDS=8\n")
        original = path.read_bytes()
        settings = load_settings(environ={"OR_DISCOVERY_PROOF_TIMEOUT_SECONDS": "9"}, env_file=path)
        self.assertEqual(settings.verification_timeout, 9)
        self.assertEqual(path.read_bytes(), original)

    def test_invalid_limits_are_rejected_without_echoing_input(self):
        for text in ("nan", "inf", "0", "-1", "121", "TEST_ONLY_INVALID_CONFIG"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "Invalid proof execution configuration"):
                    load_settings(environ={"OR_DISCOVERY_PROOF_TIMEOUT_SECONDS": text}, env_file=None)
        for changes in ({"max_proof_bytes": True}, {"max_proof_bytes": 65537},
                        {"poll_interval": 0}, {"max_wait_seconds": float("nan")}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                ExecutionSettings(**changes)

    def test_capabilities_distinguish_file_bridge_from_native_execution(self):
        for backend, filename in (("danus", "TASK.md"), ("archon", "statement.md")):
            data = capabilities(backend)
            self.assertEqual(data["input_file"], filename)
            self.assertTrue(data["automatic_file_handoff"])
            self.assertFalse(data["native_execution_supported"])
            self.assertFalse(data["agent_executed"])
            self.assertEqual(data["model_api_calls"], 0)
            self.assertEqual(len(data["commit"]), 40)

    def test_malformed_dotenv_has_a_clean_cli_error_without_source_content(self):
        path = self.write("malformed.env", "TEST_ONLY_INVALID_ASSIGNMENT\n")
        stream = io.StringIO()
        with redirect_stdout(stream):
            code = main(["--env-file", str(path), "capabilities", "--backend", "danus"])
        self.assertEqual(code, 2)
        result = json.loads(stream.getvalue())
        self.assertEqual(result["error"], "execution_input_invalid")
        self.assertNotIn("TEST_ONLY_INVALID_ASSIGNMENT", stream.getvalue())

    def test_unknown_backend_does_not_run_any_command(self):
        with patch("subprocess.Popen", side_effect=AssertionError("No agent execution")):
            with self.assertRaises(PreparationError):
                capabilities("unreviewed")

    def test_native_cli_request_is_refused_before_touching_package_or_outputs(self):
        output = self.root / "must-not-exist"
        stream = io.StringIO()
        with patch("subprocess.Popen", side_effect=AssertionError("No agent execution")), redirect_stdout(stream):
            code = main(["dispatch", "--package", "missing", "--backend", "archon",
                         "--output-root", str(output), "--native"])
        self.assertEqual(code, 4)
        result = json.loads(stream.getvalue())
        self.assertEqual(result["error"], "native_agent_execution_not_available_without_model_calls")
        self.assertFalse(output.exists())

    def test_cli_capabilities_and_old_root_commands_do_not_require_a_model(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(main(["capabilities", "--backend", "danus"]), 0)
        self.assertEqual(json.loads(stream.getvalue())["transport"], "local_file_spool_v1")

    def test_claimed_success_alone_cannot_be_an_attestation(self):
        with self.assertRaises(PreparationError):
            check_attestation({"status": "success", "kernel_checked": True}, {}, {}, {})


class ProofFileHandoffTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.data = fixture(self.root / "TEST_ONLY")
        prepared = ProofPreparationService(SnapshotRegistry(self.data["path"], allow_test_fixture=True)).prepare(
            self.data["project_id"], self.data["conjecture_id"], 1, self.root / "prepared")
        self.package_path = Path(prepared["package_path"])
        self.package = load_package(self.package_path)
        self.service = ProofExecutionService()

    def job(self, backend="danus"):
        return Path(self.service.dispatch(self.package_path, backend, self.root / "jobs",
                                          allow_test_fixture=True)["job_path"])

    def proof(self, body="intro x hx\n  rfl", name="returned.lean"):
        task = self.package["task"]
        return self.write(name, f"theorem {task['theorem_name']} : {task['goal']} := by\n  {body}\n")

    def rewrite_record(self, path, mutate):
        record = json.loads(path.read_text(encoding="utf-8"))
        record.pop("content_hash")
        mutate(record)
        path.write_text(json.dumps(seal(record)), encoding="utf-8")

    def received(self):
        job = self.job()
        self.service.receive(job, self.proof(), allow_test_fixture=True)
        return job

    def collect_without_kernel(self, job, **kwargs):
        with patch("or_discovery.proof_execution.service.ProofVerifier.verify",
                   side_effect=AssertionError("Rejected input must not reach Lean")):
            return self.service.collect(job, None, allow_test_fixture=True, **kwargs)

    def test_dispatch_both_targets_with_exact_package_bytes_and_no_subprocess_or_http(self):
        before = {p.name: p.read_bytes() for p in self.package_path.iterdir() if p.is_file()}
        with patch("subprocess.Popen", side_effect=AssertionError("No process")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("No HTTP")):
            for backend, name in (("danus", "TASK.md"), ("archon", "statement.md")):
                job = self.job(backend)
                self.assertEqual({p.name for p in (job / "package").iterdir()}, PACKAGE_FILES)
                self.assertTrue((job / "handoff" / name).is_file())
                self.assertTrue((job / "READY").is_file())
                _, request, _ = load_job(job, allow_test_fixture=True)
                self.assertFalse(request["backend_profile"]["native_execution_enabled"])
                for filename, raw in before.items():
                    self.assertEqual((job / "package" / filename).read_bytes(), raw)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.package_path.iterdir() if p.is_file()})

    def test_each_job_has_a_distinct_identity(self):
        first, second = self.job(), self.job()
        self.assertNotEqual(first, second)
        self.assertEqual(load_job(first, allow_test_fixture=True)[1]["proof_package_hash"],
                         load_job(second, allow_test_fixture=True)[1]["proof_package_hash"])

    def test_fixture_acknowledgement_required_at_every_public_boundary(self):
        with self.assertRaises(PreparationError):
            self.service.dispatch(self.package_path, "danus", self.root / "forbidden")
        self.assertFalse((self.root / "forbidden").exists())
        job = self.job()
        proof = self.proof()
        with self.assertRaises(PreparationError):
            self.service.receive(job, proof)
        with self.assertRaises(PreparationError):
            self.service.collect(job, None)
        self.assertFalse((job / "response").exists())
        self.assertFalse((job / "collections").exists())

    def test_output_cannot_overlap_an_input_package(self):
        with self.assertRaises(ValueError):
            self.service.dispatch(self.package_path, "archon", self.package_path / "overlap",
                                  allow_test_fixture=True)
        self.assertFalse((self.package_path / "overlap").exists())

    def test_receive_is_a_candidate_not_a_kernel_claim(self):
        job = self.received()
        response = json.loads((job / "response/response.json").read_text())
        self.assertFalse(response["kernel_checked"])
        self.assertFalse(response["formal_verification"])
        self.assertEqual(response["proof_origin"], "external_file")
        self.assertEqual((job / "response/READY").read_bytes(), b"")

    def test_duplicate_receive_preserves_all_existing_output(self):
        job = self.received()
        before = {p.name: p.read_bytes() for p in (job / "response").iterdir()}
        with self.assertRaises(FileExistsError):
            self.service.receive(job, self.root / "returned.lean", allow_test_fixture=True)
        self.assertEqual(before, {p.name: p.read_bytes() for p in (job / "response").iterdir()})

    def test_concurrent_publishers_have_exactly_one_winner(self):
        job = self.job()
        proof = self.proof()

        def publish():
            try:
                self.service.receive(job, proof, allow_test_fixture=True)
                return "published"
            except FileExistsError:
                return "existing"

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: publish(), range(2)))
        self.assertCountEqual(outcomes, ["published", "existing"])
        self.assertEqual((job / "response/candidate.lean").read_bytes(), proof.read_bytes())

    def test_nonlean_and_oversized_files_never_create_a_response(self):
        job = self.job()
        for name, text in (("not-a-proof.txt", "TEST ONLY"), ("oversized.lean", "x" * 65537)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.service.receive(job, self.write(name, text), allow_test_fixture=True)
            self.assertFalse((job / "response").exists())

    def test_wrong_target_and_executable_proof_lines_are_rejected_before_copying(self):
        job = self.job()
        task = self.package["task"]
        samples = ["theorem unrelated : True := by\n  decide\n",
                   f"theorem {task['theorem_name']} : {task['goal']} := by\n  sorry\n",
                   f"theorem {task['theorem_name']} : {task['goal']} := by\n  native_decide\n",
                   f"theorem {task['theorem_name']} : {task['goal']} := by\n  #eval 1\n"]
        for i, source in enumerate(samples):
            with self.subTest(i=i), self.assertRaises(PreparationError):
                self.service.receive(job, self.write(f"bad-{i}.lean", source), allow_test_fixture=True)
            self.assertFalse((job / "response").exists())

    def test_unpublished_partial_response_is_not_treated_as_complete(self):
        job = self.job()
        (job / "response").mkdir()
        (job / "response/candidate.lean").write_bytes(self.proof().read_bytes())
        result = self.collect_without_kernel(job)
        self.assertEqual(result["status"], "waiting_for_proof")
        self.assertIsNone(result["attestation_path"])
        self.assertFalse(result["kernel_checked"])

    def test_wait_is_bounded_and_records_timeout_without_a_proof(self):
        result = self.collect_without_kernel(self.job(), wait_seconds=0.01)
        self.assertTrue(result["timed_out"])
        self.assertEqual(result["status"], "waiting_for_proof")
        self.assertLess(result["elapsed_seconds"], 3)

    def test_invalid_wait_values_fail_before_any_collection(self):
        job = self.job()
        for value in (-1, float("nan"), float("inf"), True, 121):
            with self.subTest(value=value), self.assertRaises(PreparationError):
                self.service.collect(job, None, wait_seconds=value, allow_test_fixture=True)
        self.assertFalse((job / "collections").exists())

    def test_a_late_worker_file_is_collected_automatically_but_not_verified_without_environment(self):
        job = self.job()
        proof = self.proof()
        errors = []

        def worker():
            try:
                time.sleep(0.03)
                self.service.receive(job, proof, allow_test_fixture=True)
            except BaseException as exc:
                errors.append(type(exc).__name__)

        thread = threading.Thread(target=worker)
        thread.start()
        try:
            result = self.service.collect(job, None, wait_seconds=3, allow_test_fixture=True)
        finally:
            thread.join(timeout=5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(result["error"], "pinned_lean_environment_required")
        self.assertFalse(result["kernel_checked"])
        self.assertIsNone(result["attestation_path"])

    def test_modified_proof_bytes_are_rejected_without_lean(self):
        job = self.received()
        with (job / "response/candidate.lean").open("ab") as stream:
            stream.write(b"\n")
        result = self.collect_without_kernel(job)
        self.assertEqual(result["error"], "execution_response_proof_changed")

    def test_receipt_for_another_job_cannot_be_replayed(self):
        job = self.received()
        self.rewrite_record(job / "response/response.json", lambda r: r.update(job_id=str(uuid4())))
        result = self.collect_without_kernel(job)
        self.assertEqual(result["error"], "execution_response_binding_invalid")

    def test_response_request_hash_must_match_the_exact_dispatch(self):
        job = self.received()
        self.rewrite_record(job / "response/response.json", lambda r: r.update(request_hash="0" * 64))
        self.assertEqual(self.collect_without_kernel(job)["status"], "stale")

    def test_response_cannot_choose_a_traversing_filename(self):
        job = self.received()
        self.rewrite_record(job / "response/response.json", lambda r: r.update(proof_file="../../private.lean"))
        self.assertEqual(self.collect_without_kernel(job)["error"], "execution_response_binding_invalid")

    def test_worker_claimed_kernel_success_is_not_trusted(self):
        job = self.received()
        self.rewrite_record(job / "response/response.json",
                            lambda r: r.update(kernel_checked=True, formal_verification=True))
        result = self.collect_without_kernel(job)
        self.assertFalse(result["formal_verification"])
        self.assertIsNone(result["attestation_path"])

    def test_unrecognized_response_fields_cannot_inject_an_attestation(self):
        job = self.received()
        self.rewrite_record(job / "response/response.json", lambda r: r.update(attestation_path="untrusted.json"))
        self.assertEqual(self.collect_without_kernel(job)["error"], "execution_record_schema_invalid")

    def test_extra_files_in_a_published_response_are_rejected(self):
        job = self.received()
        (job / "response/unreviewed.lean").write_text("import Unreviewed\n", encoding="utf-8")
        self.assertEqual(self.collect_without_kernel(job)["error"], "execution_response_files_invalid")

    def test_rehashed_package_copy_cannot_change_the_original_request(self):
        job = self.job()
        target = job / "package/theorem-statement.lean"
        with target.open("ab") as stream:
            stream.write(b"\n-- changed test copy\n")
        self.rewrite_record(job / "request.json",
                            lambda r: r["file_hashes"].update({"package/theorem-statement.lean": digest(target.read_bytes())}))
        with self.assertRaisesRegex(PreparationError, "execution_package_copy_changed"):
            load_job(job, allow_test_fixture=True)

    def test_rehashed_handoff_cannot_replace_instructions(self):
        job = self.job()
        target = job / "handoff/TASK.md"
        with target.open("ab") as stream:
            stream.write(b"\nChanged test instructions\n")
        self.rewrite_record(job / "request.json",
                            lambda r: r["file_hashes"].update({"handoff/TASK.md": digest(target.read_bytes())}))
        with self.assertRaisesRegex(PreparationError, "execution_handoff_semantics_changed"):
            load_job(job, allow_test_fixture=True)

    def test_rehashed_request_cannot_promote_a_fixture_or_enable_an_agent(self):
        for change in (lambda r: r.update(fixture_only=False),
                       lambda r: r["backend_profile"].update(native_execution_enabled=True)):
            job = self.job()
            self.rewrite_record(job / "request.json", change)
            with self.assertRaises(PreparationError):
                load_job(job, allow_test_fixture=True)

    def test_nested_boolean_cannot_replace_an_integer_in_a_rehashed_request(self):
        for change in (lambda r: r["candidate_ref"].update(version=True),
                       lambda r: r["backend_profile"].update(model_api_calls=False)):
            job = self.job()
            self.rewrite_record(job / "request.json", change)
            with self.assertRaises(PreparationError):
                load_job(job, allow_test_fixture=True)

    def test_extra_input_package_files_are_not_silently_handed_off(self):
        job = self.job()
        (job / "package/lakefile.lean").write_text("-- TEST ONLY unreviewed input\n", encoding="utf-8")
        with self.assertRaisesRegex(PreparationError, "execution_unreviewed_input_files"):
            load_job(job, allow_test_fixture=True)

    def test_rehashed_job_identity_and_unversioned_records_are_rejected(self):
        for change in (lambda r: r.update(job_id=str(uuid4())), lambda r: r.update(schema_version=True),
                       lambda r: r.update(created_at="2026-11-28T12:00:00")):
            job = self.job()
            self.rewrite_record(job / "request.json", change)
            with self.assertRaises(PreparationError):
                load_job(job, allow_test_fixture=True)

    def test_revoked_handoff_approval_blocks_receiving_and_collection(self):
        job = self.job()
        proof = self.proof()
        self.data["context"]["payload"]["human_reviews"].pop()
        save_changed(self.data)
        with self.assertRaisesRegex(PreparationError, "proof_handoff_not_current"):
            self.service.receive(job, proof, allow_test_fixture=True)
        with self.assertRaises(PreparationError):
            self.service.collect(job, None, allow_test_fixture=True)
        self.assertFalse((job / "response").exists())
        self.assertFalse((job / "collections").exists())

    def test_cli_reports_waiting_and_errors_as_json(self):
        job = self.job()
        stream = io.StringIO()
        with redirect_stdout(stream):
            code = main(["collect", "--job", str(job), "--environment", "unused",
                         "--allow-test-fixture"])
        self.assertEqual(code, 3)
        self.assertEqual(json.loads(stream.getvalue())["status"], "waiting_for_proof")
        stream = io.StringIO()
        with redirect_stdout(stream):
            code = main(["receive", "--job", str(job), "--proof", str(self.proof())])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stream.getvalue())["status"], "blocked")
