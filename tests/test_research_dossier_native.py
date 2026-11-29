from pathlib import Path
import unittest

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.service import ProofPreparationService
from or_discovery.proof_preparation.packages import load_package
from or_discovery.proof_preparation.attestation import show_attestation
from or_discovery.proof_execution.service import ProofExecutionService
from or_discovery.research_dossier.service import ResearchDossierService

ENVIRONMENT=Path(__file__).resolve().parents[1]/'validation/m4-5/lean-environment-final/environment.json'


@unittest.skipUnless(ENVIRONMENT.is_file(),'Existing pinned Lean environment is optional; never installed.')
class DossierNativeTests(FileTestCase):
    def test_manual_return_reuses_m46_real_kernel_success_and_failure(self):
        data=fixture(self.root/'TEST_ONLY'); original=data['path'].read_bytes()
        prepared=ProofPreparationService(SnapshotRegistry(data['path'],allow_test_fixture=True)).prepare(
            data['project_id'],data['conjecture_id'],1,self.root/'prepared')
        dossier=ResearchDossierService().export({'kind':'proof_package','path':prepared['package_path']},self.root/'out',allow_test_fixture=True)
        package=Path(dossier['path'])/'proof-package'; task=load_package(package)['task']; executor=ProofExecutionService()
        for filename,body,status in [('valid.lean','intro x hx\n  rfl','proof_kernel_verified'),('wrong.lean','decide','proof_compile_failed')]:
            proof=self.write(filename,'theorem '+task['theorem_name']+' : '+task['goal']+' := by\n  '+body+'\n')
            job=executor.dispatch(package,'archon',self.root/'jobs',allow_test_fixture=True)
            receipt=executor.receive(job['job_path'],proof,allow_test_fixture=True)
            self.assertFalse(receipt['kernel_checked'])
            result=executor.collect(job['job_path'],ENVIRONMENT,allow_test_fixture=True)
            self.assertEqual(result['status'],status,result); self.assertFalse(result['research_formal_verification'])
            if status=='proof_kernel_verified':
                self.assertEqual(show_attestation(result['attestation_path'])['verification_scope'],'isolated_test_fixture')
            else: self.assertIsNone(result['attestation_path'])
        self.assertEqual(data['path'].read_bytes(),original)
        self.assertFalse(ResearchDossierService().verify(dossier['path'],allow_test_fixture=True)['formal_verification'])
