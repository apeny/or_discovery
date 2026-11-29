import copy
import json
from pathlib import Path
from uuid import uuid4

from tests.helpers import FileTestCase
from tests.task_run_fixtures import create,profile
from or_discovery.task_runs.ledger import TaskLedger
from or_discovery.task_runs.models import canonical_hash
from or_discovery.task_runs.adapters import RecordInspector
from or_discovery.task_runs.artifacts import capture_artifact,verify_artifact
from or_discovery.task_runs.steps import TaskRunner

WORKSPACE=Path(__file__).resolve().parents[1]
ACCEPTANCE=WORKSPACE/'validation/m4-7/acceptance.json'


class TaskAdapterTests(FileTestCase):
    def setUp(self):
        super().setUp();self.ledger=TaskLedger.initialize(self.root/'ledger.sqlite3')
        self.saved=json.loads(ACCEPTANCE.read_text(encoding='utf-8'));self.case=self.saved['real_research_dossiers'][0]
        self.project=self.case['source']['project_id']
        self.task=self.ledger.create_task(project_id=self.project,task_type='material_review',task_title='TEST task real source inspection',
            research_question='Inspect actual stored numerical results without changing them.',
            workflow_profile=profile(('input_validation','required',[],'records.inspect',None),
                ('finalization','required',['input_validation'],'task.finalize',None)),
            source_roots=[str(WORKSPACE),str(self.root/'inputs')],output_root=str(self.root/'outputs'),
            config={},idempotency_key='create')
        context=json.loads((Path(self.case['export']['path'])/'snapshots/context.json').read_text(encoding='utf-8'))
        self.refs=context['evidence']['source_refs'];self.inspector=RecordInspector()

    def ref(self,kind):return next(r['artifact']['path'] for r in self.refs if r['kind']==kind)

    def test_real_experiment_full_record_identity_is_retained(self):
        result=self.inspector.inspect(self.task,{'kind':'experiment','path':self.ref('experiment')})
        self.assertEqual(result['project_id'],self.project)
        self.assertEqual(result['facts']['evidence_level'],'experimentally_observed')
        self.assertIsNone(result['facts']['formal_status']);self.assertTrue(self.inspector.verify(self.task,result)['valid'])

    def test_numerical_conflict_is_research_result_not_execution_failure(self):
        result=self.inspector.inspect(self.task,{'kind':'property_report','path':self.ref('property_report')})
        self.assertEqual(result['facts']['source_status'],'violated')
        self.assertEqual(result['facts']['research_status'],'numerical_conflict')
        self.assertIn('finite_numerical_evidence_not_proof',result['facts']['issues'])

    def test_registry_critic_and_original_events_are_read_only(self):
        before={p:p.read_bytes() for p in [Path(self.ref('property_report')),Path(self.ref('experiment'))]}
        result=self.inspector.inspect(self.task,{'kind':'registry','source':self.case['source']})
        self.assertEqual(result['identity']['candidate_ref'],self.case['export']['candidate_ref'])
        self.assertEqual(result['facts']['research_status'],'critic_blocked')
        self.assertIsNotNone(result['identity']['event_tip_sha256'])
        self.assertTrue(all(path.read_bytes()==data for path,data in before.items()))

    def test_dossier_uses_original_current_verifier(self):
        result=self.inspector.inspect(self.task,{'kind':'dossier','path':self.case['export']['path']})
        self.assertEqual(result['facts']['dossier_hash'],self.case['export']['dossier_hash'])
        self.assertEqual(result['facts']['research_status'],'readiness_blocked')
        self.assertIsNone(result['facts']['formal_status'])

    def test_cross_project_reference_is_rejected(self):
        foreign=copy.deepcopy(self.task);foreign['project_id']=str(uuid4())
        with self.assertRaises(ValueError):self.inspector.inspect(foreign,{'kind':'experiment','path':self.ref('experiment')})
        with self.assertRaises(ValueError):self.inspector.inspect(foreign,{'kind':'dossier','path':self.case['export']['path']})

    def test_fixture_collection_cannot_enter_real_task(self):
        path=self.saved['manual_returns'][0]['collection']['record_path']
        with self.assertRaises(ValueError):self.inspector.inspect(self.task,{'kind':'proof_collection','path':path})

    def test_forged_collection_success_does_not_confer_authority(self):
        source=json.loads(Path(self.saved['manual_returns'][0]['collection']['record_path']).read_text(encoding='utf-8'))
        fake=copy.deepcopy(source);fake['project_id']=self.project;fake['fixture_only']=False
        fake['content_hash']=canonical_hash({k:v for k,v in fake.items() if k!='content_hash'})
        file=self.write('inputs/claimed-success.json',json.dumps(fake))
        with self.assertRaises(ValueError):self.inspector.inspect(self.task,{'kind':'proof_collection','path':str(file)})

    def test_artifact_hash_and_credential_path_checks(self):
        path=self.write('inputs/material.txt','known numerical input')
        artifact=capture_artifact(self.task,None,path,'input_material')
        self.assertTrue(verify_artifact(self.task,artifact)['valid'])
        path.write_text('changed',encoding='utf-8')
        with self.assertRaises(ValueError):verify_artifact(self.task,artifact)
        with self.assertRaises(ValueError):capture_artifact(self.task,None,self.root/'.env','input_material')

    def test_unknown_schema_and_external_paths_are_rejected(self):
        file=self.write('inputs/future.json',json.dumps({'schema_version':999,'record_type':'optimization_experiment'}))
        with self.assertRaises(ValueError):self.inspector.inspect(self.task,{'kind':'experiment','path':str(file)})
        with self.assertRaises(ValueError):self.inspector.inspect(self.task,{'kind':'material','path':'https://example.test/input'})
        with self.assertRaises(ValueError):self.inspector.inspect(self.task,{'kind':'material','path':str(self.root/'inputs'/'..'/'outside.txt')})

    def test_runner_records_missing_input_and_never_replays_side_effect(self):
        workflow=profile(('input_validation','required',[],'inputs.validate',None),('finalization','required',[],'task.finalize',None))
        task=create(self.ledger,self.root/'runner',workflow=workflow)
        runner=TaskRunner(self.ledger)
        first=runner.run(task['project_id'],task['task_run_id'],'input_validation',parameters={'paths':[str(self.root/'runner/inputs/missing.json')]},idempotency_key='missing')
        self.assertEqual(first['step']['status'],'failed');self.assertEqual(first['step']['error_code'],'input_missing')
        repeated=runner.run(task['project_id'],task['task_run_id'],'input_validation',parameters={'paths':[str(self.root/'runner/inputs/missing.json')]},idempotency_key='missing')
        self.assertTrue(repeated['replayed']);self.assertEqual(len(self.ledger.steps(task['project_id'],task['task_run_id'])),1)

    def test_runner_keeps_observation_separate_from_old_execution(self):
        result=TaskRunner(self.ledger).run(self.project,self.task['task_run_id'],'input_validation',
            parameters={'reference':{'kind':'property_report','path':self.ref('property_report')}},idempotency_key='observe')
        self.assertEqual(result['step']['status'],'completed')
        self.assertEqual(result['step']['execution_kind'],'observed_existing_record')
        task=self.ledger.get(self.project,self.task['task_run_id'])
        self.assertEqual(task['execution_status'],'running');self.assertEqual(task['research_status'],'numerical_conflict')
        self.assertEqual(task['formal_status'],'not_requested');self.assertFalse(task['formal_verification'])
        self.assertTrue(self.ledger.verify(self.project,task['task_run_id'])['valid'])
