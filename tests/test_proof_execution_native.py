"""Real, installed Lean only; no downloaded tools, model calls, or fake verifier."""
import json
from pathlib import Path
import unittest

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture
from or_discovery.proof_preparation.attestation import show_attestation
from or_discovery.proof_preparation.packages import load_package
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.service import ProofPreparationService
from or_discovery.proof_execution.service import ProofExecutionService

ENVIRONMENT = Path(__file__).resolve().parents[1] / "validation/m4-5/lean-environment-final/environment.json"


@unittest.skipUnless(ENVIRONMENT.is_file(), "Pinned local Lean environment is optional; never downloaded.")
class NativeProofExecutionTests(FileTestCase):
    def create(self):
        data = fixture(self.root / "TEST_ONLY")
        prepared = ProofPreparationService(SnapshotRegistry(data["path"], allow_test_fixture=True)).prepare(
            data["project_id"], data["conjecture_id"], 1, self.root / "prepared")
        task = load_package(prepared["package_path"])["task"]
        return data, prepared, task

    def test_both_file_bridges_reach_the_real_lean_kernel_with_isolated_attestations(self):
        data, prepared, task = self.create()
        before = data["path"].read_bytes()
        proof = self.write("valid.lean", f"theorem {task['theorem_name']} : {task['goal']} := by\n  intro x hx\n  rfl\n")
        service = ProofExecutionService()
        attestation_paths = []
        for backend in ("danus", "archon"):
            with self.subTest(backend=backend):
                result = service.run(prepared["package_path"], backend, proof, self.root / "jobs", ENVIRONMENT,
                                     allow_test_fixture=True)
                self.assertEqual(result["status"], "proof_kernel_verified", result)
                self.assertTrue(result["kernel_checked"])
                self.assertFalse(result["research_formal_verification"])
                self.assertFalse(result["native_agent_executed"])
                self.assertEqual(result["model_api_calls"], 0)
                attestation = show_attestation(result["attestation_path"])
                self.assertEqual(attestation["verification_scope"], "isolated_test_fixture")
                self.assertEqual(attestation["axiom_dependencies"], {"standard": [], "custom": []})
                self.assertEqual(attestation["candidate_ref"], data["context"]["payload"]["head_candidate"])
                persisted = json.loads(Path(result["record_path"]).read_text(encoding="utf-8"))
                self.assertEqual(persisted, result)
                attestation_paths.append(result["attestation_path"])
        self.assertEqual(len(set(attestation_paths)), 2)
        self.assertEqual(data["path"].read_bytes(), before)

    def test_a_real_lean_compilation_failure_never_creates_an_attestation(self):
        _, prepared, task = self.create()
        proof = self.write("invalid.lean", f"theorem {task['theorem_name']} : {task['goal']} := by\n  decide\n")
        result = ProofExecutionService().run(prepared["package_path"], "archon", proof, self.root / "jobs",
                                             ENVIRONMENT, allow_test_fixture=True)
        self.assertEqual(result["status"], "proof_compile_failed", result)
        self.assertFalse(result["kernel_checked"])
        self.assertFalse(result["formal_verification"])
        self.assertIsNone(result["attestation_path"])
