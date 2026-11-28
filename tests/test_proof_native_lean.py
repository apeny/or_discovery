"""Optional real core-Lean checks; all numerical research remains unproved.

This test uses only an explicitly prepared new M4.5 empty environment. It never
installs a toolchain or initializes third-party code.
"""
import json
from pathlib import Path
import unittest

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.service import ProofPreparationService
from or_discovery.proof_preparation.backends import FakeProofBackend
from or_discovery.proof_preparation.verification import ProofVerifier
from or_discovery.proof_preparation.environment import LeanEnvironment
from or_discovery.proof_preparation.attestation import show_attestation
from or_discovery.proof_preparation.packages import load_package

ENVIRONMENT=Path(__file__).resolve().parents[1]/'validation/m4-5/lean-environment-final/environment.json'


@unittest.skipUnless(ENVIRONMENT.is_file(),'An explicitly pinned local M4.5 Lean test environment is optional.')
class NativeLeanTests(FileTestCase):
    def test_kernel_success_repeat_failure_and_independent_attestation(self):
        data=fixture(self.root/'TEST_ONLY'); registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
        before=data['path'].read_bytes(); prepared=ProofPreparationService(registry).prepare(data['project_id'],data['conjecture_id'],1,self.root/'prepared')
        backend=FakeProofBackend(self.root/'fake'); returned=backend.collect_result(backend.submit(backend.prepare_request(prepared['package_path'])))
        verifier=ProofVerifier(LeanEnvironment(ENVIRONMENT)); first=verifier.verify(prepared['package_path'],returned['proof_path'],self.root/'attempts')
        self.assertEqual(first['status'],'proof_kernel_verified',first); attestation=show_attestation(first['attestation_path'])
        self.assertEqual(attestation['verification_scope'],'isolated_test_fixture'); self.assertEqual(attestation['axiom_dependencies'],{'standard':[],'custom':[]})
        second=verifier.verify(prepared['package_path'],returned['proof_path'],self.root/'attempts')
        self.assertEqual(second['status'],'proof_kernel_verified',second); self.assertNotEqual(first['attestation_path'],second['attestation_path'])
        self.assertEqual(data['path'].read_bytes(),before); self.assertFalse(load_package(prepared['package_path'])['manifest']['formal_verification'])
        task=load_package(prepared['package_path'])['task']; wrong=self.root/'wrong.lean'
        wrong.write_text('theorem '+task['theorem_name']+' : '+task['goal']+' := by\n  decide\n',encoding='utf-8')
        failed=verifier.verify(prepared['package_path'],wrong,self.root/'attempts')
        self.assertEqual(failed['status'],'proof_compile_failed',failed); self.assertIsNone(failed['attestation_path'])
