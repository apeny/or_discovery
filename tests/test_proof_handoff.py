import copy
from pathlib import Path

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture
from or_discovery.conjectures import validation as v
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.readiness import ProofReadinessValidator
from or_discovery.proof_preparation.obligations import ProofObligationBuilder
from or_discovery.proof_preparation.packages import export_package,load_package
from or_discovery.proof_preparation.backends import FakeProofBackend,DanusAdapter,ArchonAdapter
from or_discovery.proof_preparation.verification import ProofVerifier,parse_proof,check_kernel_output
from or_discovery.proof_preparation.models import PreparationError


class ProofHandoffTests(FileTestCase):
    def setUp(self):
        super().setUp(); self.data=fixture(self.root/'inputs')
        registry=SnapshotRegistry(self.data['path'],allow_test_fixture=True)
        snapshot=registry.snapshot(self.data['project_id'],self.data['conjecture_id'],1)
        ready=ProofReadinessValidator(registry).inspect(self.data['project_id'],self.data['conjecture_id'],1)
        self.obligation=ProofObligationBuilder().build(self.data['candidate'],snapshot,ready)
        self.package=export_package(self.obligation,self.root/'packages')

    def proof(self,body='intro x hx\n  rfl'):
        package=load_package(self.package['path']); task=package['task']
        return 'theorem '+task['theorem_name']+' : '+task['goal']+' := by\n  '+body+'\n'

    def test_package_is_closed_hashed_unproved_and_exclusive(self):
        package=load_package(self.package['path'])
        self.assertEqual(len(list(Path(package['path']).iterdir())),9)
        self.assertEqual(package['manifest']['candidate_content_hash'],self.obligation['candidate_content_hash'])
        self.assertNotIn('sorry',package['source']); self.assertNotIn('axiom ',package['source'])
        with self.assertRaises(FileExistsError): export_package(self.obligation,self.root/'packages')

    def test_modified_goal_or_assumptions_invalidates_package(self):
        import json,shutil
        for name,change in [('proof-task.json',lambda data:data.update(goal='True')),
            ('assumptions.json',lambda data:data.update(assumptions=[] ,proof_obligation_hash='0'*64))]:
            root=self.root/('forged-'+name); shutil.copytree(self.package['path'],root)
            target=root/name; data=json.loads(target.read_text(encoding='utf-8')); change(data)
            target.write_text(json.dumps(data),encoding='utf-8'); hashes=json.loads((root/'hashes.json').read_text(encoding='utf-8'))
            hashes['file_hashes'][name]=v.file_sha256(target); hashes['proof_package_hash']=v.canonical_hash(hashes['file_hashes'])
            (root/'hashes.json').write_text(json.dumps(hashes),encoding='utf-8')
            with self.subTest(file=name),self.assertRaises(PreparationError): load_package(root)
        path=Path(self.package['path'])/'assumptions.json'; path.write_text('{}',encoding='utf-8')
        with self.assertRaises(PreparationError): load_package(self.package['path'])

    def test_rehashed_ir_cannot_drop_source_references_or_unresolved_dependencies(self):
        altered=copy.deepcopy(self.obligation); altered['evidence_refs']=[]
        altered['content_hash']=v.canonical_hash({k:x for k,x in altered.items() if k!='content_hash'})
        with self.assertRaises(PreparationError): export_package(altered,self.root/'altered')

    def test_fake_submission_never_claims_kernel_success(self):
        backend=FakeProofBackend(self.root/'fake')
        request=backend.prepare_request(self.package['path']); submission=backend.submit(request)
        result=backend.collect_result(submission)
        self.assertEqual(result['status'],'proof_candidate_received')
        self.assertFalse(result['kernel_checked']); self.assertTrue(Path(result['proof_path']).is_file())

    def test_real_agents_default_to_dry_run_and_unknown_protocol_is_unsupported(self):
        for backend in (DanusAdapter(),ArchonAdapter()):
            request=backend.prepare_request(self.package['path']); result=backend.submit(request)
            self.assertTrue(request['dry_run']); self.assertEqual(result['backend_status'],'unsupported')
            self.assertIsNone(result['exit_code']); self.assertFalse(result['executed'])

    def test_backend_missing_file_and_hash_change_are_rejected(self):
        backend=FakeProofBackend(self.root/'fake'); sub=backend.submit(backend.prepare_request(self.package['path']))
        path=Path(sub['proof_path']); path.write_text(self.proof('decide'),encoding='utf-8')
        with self.assertRaises(PreparationError): backend.collect_result(sub)
        sub['proof_path']=str(self.root/'missing.lean')
        with self.assertRaises(PreparationError): backend.collect_result(sub)

    def test_proof_parser_enforces_goal_and_closed_nonexecuting_grammar(self):
        package=load_package(self.package['path']); self.assertIn('intro',parse_proof(self.proof(),package['task']))
        for body in ('sorry','native_decide','run_tac IO.println "bad"','exact unsafeProof','rfl\n#eval IO.println "bad"','rfl\naxiom hack : False'):
            with self.subTest(body=body),self.assertRaises(PreparationError): parse_proof(self.proof(body),package['task'])
        with self.assertRaises(PreparationError): parse_proof(self.proof().replace(package['task']['goal'],'True'),package['task'])

    def test_kernel_errors_sorry_and_unapproved_axioms_are_rejected(self):
        name='Fixture.proof'
        import json
        def output(axioms,severity='information'):
            return '\n'.join(json.dumps({'severity':severity,'data':text}) for text in (axioms,name+' : Fixture.goal'))
        good=output("'Fixture.proof' does not depend on any axioms")
        self.assertEqual(check_kernel_output(good,name,'Fixture.goal',0)['axioms'],[])
        for log,code in [(good,1),(output("'Fixture.proof' depends on axioms: [sorryAx]"),0),
            (output("'Fixture.proof' depends on axioms: [Fixture.magic]"),0),(output('error','error'),0),('',0)]:
            with self.subTest(log=log),self.assertRaises(PreparationError): check_kernel_output(log,name,'Fixture.goal',code)
        standard=output("'Fixture.proof' depends on axioms: [propext, Classical.choice, Quot.sound]")
        self.assertEqual(len(check_kernel_output(standard,name,'Fixture.goal',0)['axioms']),3)

    def test_agent_success_text_has_no_authority(self):
        proof=self.root/'success.lean'; proof.write_text('proof found: success',encoding='utf-8')
        result=ProofVerifier(None).verify(self.package['path'],proof,self.root/'attempts')
        self.assertEqual(result['status'],'attestation_invalid'); self.assertFalse(result['kernel_checked'])
        self.assertIsNone(result['attestation_path'])
