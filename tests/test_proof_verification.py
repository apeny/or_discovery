import copy
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import sys
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture,expression,save_changed
from or_discovery.storage import write_json_new
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.ast import integer,finite_set,variable,quantified,NAT
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.service import ProofPreparationService
from or_discovery.proof_preparation.readiness import ProofReadinessValidator
from or_discovery.proof_preparation.packages import load_package
from or_discovery.proof_preparation.models import PreparationError,FormalVerificationAttestation
from or_discovery.proof_preparation.environment import LeanEnvironment,environment_state,LAKEFILE
from or_discovery.proof_preparation.verification import ProofVerifier
from or_discovery.proof_preparation.process import run_bounded,sterile_environment
from or_discovery.proof_preparation.cli import main


class ProofProcessTests(FileTestCase):
    def test_timeout_is_bounded_and_recorded(self):
        result=run_bounded(sys.executable,['-c','import time; time.sleep(2)'],cwd=self.root,log_path=self.root/'timeout.log',timeout=.1)
        self.assertEqual(result['error'],'process_timeout'); self.assertNotEqual(result['exit_code'],0)

    def test_output_size_is_bounded(self):
        result=run_bounded(sys.executable,['-c','print("x"*10000)'],cwd=self.root,log_path=self.root/'size.log',max_output_bytes=100)
        self.assertTrue(result['truncated']); self.assertLessEqual(len(result['output']),100)

    def test_environment_does_not_forward_secret_or_lean_search_paths(self):
        with patch.dict('os.environ',{'OR_DISCOVERY_LLM_API_KEY':'TEST_ONLY_DUMMY','LEAN_PATH':'untrusted','LEAN_SYSROOT':'untrusted'}):
            environment=sterile_environment(sys.executable,self.root)
        self.assertNotIn('OR_DISCOVERY_LLM_API_KEY',environment); self.assertNotIn('LEAN_PATH',environment); self.assertNotIn('LEAN_SYSROOT',environment)

    def test_process_log_is_exclusive_and_executable_required(self):
        path=self.root/'existing.log'; path.write_text('preserve',encoding='utf-8')
        with self.assertRaises(FileExistsError): run_bounded(sys.executable,['--version'],cwd=self.root,log_path=path)
        with self.assertRaises(PreparationError): run_bounded(self.root/'missing.exe',[],cwd=self.root,log_path=self.root/'new.log')
        self.assertEqual(path.read_text(),'preserve')


class ProofPreparationIntegrationTests(FileTestCase):
    def create(self,ast=None):
        data=fixture(self.root/'inputs',ast); registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
        preparation=ProofPreparationService(registry).prepare(data['project_id'],data['conjecture_id'],1,self.root/'output')
        return data,preparation

    def test_blocked_preparation_only_writes_diagnostic(self):
        data=fixture(self.root/'inputs'); data['context']['payload']['human_reviews'].pop(); save_changed(data)
        result=ProofPreparationService(SnapshotRegistry(data['path'],allow_test_fixture=True)).prepare(data['project_id'],data['conjecture_id'],1,self.root/'output')
        self.assertEqual(result['status'],'blocked'); self.assertIsNone(result['package_path'])
        self.assertFalse((self.root/'output/proof-packages').exists())

    def test_cli_help_and_test_acknowledgement(self):
        data=fixture(self.root/'inputs'); arguments=['inspect','--test-snapshot',str(data['path']),'--project-id',data['project_id'],'--conjecture-id',data['conjecture_id'],'--version','1']
        with redirect_stdout(io.StringIO()): self.assertEqual(main(arguments),2)
        stream=io.StringIO()
        with redirect_stdout(stream): self.assertEqual(main(arguments+['--allow-test-fixture']),0)
        self.assertEqual(json.loads(stream.getvalue())['payload']['status'],'ready_for_preparation')

    def test_forged_returned_goal_does_not_reach_lean(self):
        data,result=self.create(); proof=self.root/'proof.lean'; proof.write_text('theorem fake : True := by\n  decide\n',encoding='utf-8')
        attempt=ProofVerifier(None).verify(result['package_path'],proof,self.root/'attempts')
        self.assertEqual(attempt['error'],'theorem_name_or_type_mismatch'); self.assertIsNone(attempt['verification_exit_code'])

    def test_stale_approval_after_export_blocks_verification(self):
        data,result=self.create(); package=load_package(result['package_path']); task=package['task']
        proof=self.root/'proof.lean'; proof.write_text('theorem '+task['theorem_name']+' : '+task['goal']+' := by\n  intro x hx\n  rfl\n',encoding='utf-8')
        data['context']['payload']['human_reviews'].pop(); save_changed(data)
        attempt=ProofVerifier(None).verify(result['package_path'],proof,self.root/'attempts')
        self.assertEqual(attempt['error'],'proof_handoff_not_current'); self.assertFalse(attempt['kernel_checked'])

    def test_fixture_flag_cannot_be_changed_to_a_real_approval(self):
        data=fixture(self.root/'inputs'); registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
        data['context']['payload']['fixture_only']=False; save_changed(data)
        self.assertEqual(ProofReadinessValidator(registry).inspect(data['project_id'],data['conjecture_id'],1)['payload']['status'],'blocked')

    def test_fake_verifier_object_cannot_create_attestation(self):
        data,result=self.create(); task=load_package(result['package_path'])['task']; proof=self.root/'proof.lean'
        proof.write_text('theorem '+task['theorem_name']+' : '+task['goal']+' := by\n  intro x hx\n  rfl\n',encoding='utf-8')
        attempt=ProofVerifier(object()).verify(result['package_path'],proof,self.root/'attempts')
        self.assertEqual(attempt['error'],'untrusted_verification_environment'); self.assertIsNone(attempt['attestation_path'])

    def test_attestation_contract_rejects_claimed_success_and_missing_bindings(self):
        with self.assertRaises(ValueError): FormalVerificationAttestation.from_dict({'status':'success','kernel_checked':True})


class LeanEnvironmentPolicyTests(FileTestCase):
    def test_unreviewed_lake_or_external_dependencies_are_not_executed(self):
        project=self.root/'project'; project.mkdir(); toolchain=self.root/'toolchain'; (toolchain/'bin').mkdir(parents=True)
        for name in ('lean.exe','lake.exe'): (toolchain/'bin'/name).write_bytes(b'TEST ONLY')
        (project/'lakefile.toml').write_text(LAKEFILE,encoding='utf-8'); (project/'lean-toolchain').write_text('leanprover/lean4:v4.35.0',encoding='utf-8')
        write_json_new(project/'lake-manifest.json',{'packages':[{'name':'untrusted','rev':'changed'}]})
        with self.assertRaises(PreparationError): environment_state(toolchain,project)

    def test_environment_configuration_hash_and_commit_must_match(self):
        path=self.root/'environment.json'; write_json_new(path,{'environment_fingerprint':'0'*64})
        with self.assertRaises(PreparationError): LeanEnvironment(path).validate()
