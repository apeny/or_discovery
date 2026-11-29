import copy
import json
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.task_run_fixtures import create,profile
from or_discovery.task_runs.ledger import TaskLedger
from or_discovery.task_runs.models import canonical_hash
from or_discovery.task_runs.steps import TaskRunner,owner_identity
from or_discovery.task_runs.recovery import Recovery,inspect_owner,validate_completion

ROOT=Path(__file__).resolve().parents[1]


class TaskRecoveryTests(FileTestCase):
    def setUp(self):
        super().setUp();self.ledger=TaskLedger.initialize(self.root/'ledger.sqlite3')
        self.task=create(self.ledger,self.root);self.project=self.task['project_id'];self.tid=self.task['task_run_id']
        self.material=self.write('inputs/material.txt','safe source')

    def begin(self):
        return self.ledger.begin_step(self.project,self.tid,'input_validation',parameters={'paths':[str(self.material)]},idempotency_key='start')['step']

    def worker(self,task,*,mode='read_pause',package=None):
        ready=self.root/('ready-'+mode+'.txt')
        args=[sys.executable,'-m','tests.task_run_worker','--ledger',str(self.ledger.path),'--project',task['project_id'],
            '--task',task['task_run_id'],'--ready',str(ready),'--mode',mode]
        if package:args+=['--package',package]
        child=subprocess.Popen(args,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.addCleanup(lambda:child.kill() if child.poll() is None else None)
        deadline=time.monotonic()+40
        while not ready.exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.03)
        self.assertTrue(ready.exists(),'Crash-test child did not acknowledge a committed boundary.')
        return child,ready.read_text(encoding='utf-8')

    def test_live_owner_is_not_interrupted_even_with_expired_lease(self):
        step=self.begin();step['lease']['expires_at']='2000-01-01T00:00:00+00:00'
        self.assertEqual(inspect_owner(step)['status'],'active')
        result=Recovery(self.ledger).resume(self.project,self.tid,apply=True)
        self.assertEqual(self.ledger.steps(self.project,self.tid)[0]['status'],'running')
        self.assertFalse(result['changes'])

    def test_unknown_owner_requires_manual_check(self):
        step=self.begin()
        with patch('or_discovery.task_runs.recovery.process_state',return_value={'status':'unknown','creation_token':'unknown'}):
            self.assertEqual(inspect_owner(step)['status'],'manual_required')
            result=Recovery(self.ledger).resume(self.project,self.tid,apply=True)
        self.assertFalse(result['changes']);self.assertEqual(self.ledger.steps(self.project,self.tid)[0]['status'],'running')

    def test_pid_reuse_is_distinguished_from_the_original_owner(self):
        step=self.begin()
        with patch('or_discovery.task_runs.recovery.process_state',return_value={'status':'alive','creation_token':'different-process'}):
            self.assertEqual(inspect_owner(step)['status'],'confirmed_interrupted')

    def test_heartbeat_retains_process_identity_and_appends_event(self):
        step=self.begin();before=len(self.ledger.events(self.project,self.tid))
        self.ledger.heartbeat(self.project,self.tid,step['step_run_id'],idempotency_key='heartbeat')
        new=self.ledger.steps(self.project,self.tid)[0]
        self.assertEqual(new['lease']['owner'],step['lease']['owner'])
        self.assertEqual(len(self.ledger.events(self.project,self.tid)),before+1)

    def test_real_process_kill_restart_orphan_and_new_attempt(self):
        child,sid=self.worker(self.task)
        self.assertTrue(self.ledger.verify(self.project,self.tid)['valid'])
        child.kill();child.wait(timeout=10)
        reopened=TaskLedger(self.ledger.path);recovery=Recovery(reopened)
        plan=recovery.inspect(self.project,self.tid)
        self.assertIn(sid,plan['interrupted_steps']);self.assertTrue(plan['orphan_files'])
        result=recovery.resume(self.project,self.tid,apply=True)
        first=reopened.steps(self.project,self.tid)[0]
        self.assertEqual(first['status'],'interrupted');self.assertIsNone(first['duration_ms'])
        resumed=TaskRunner(reopened).run(self.project,self.tid,'input_validation',parameters={'paths':[str(self.material)]},
            parent_attempt_ref=sid,retry_reason='Explicit retry after confirmed process death',idempotency_key='retry')
        self.assertEqual(resumed['step']['status'],'completed');self.assertEqual(resumed['step']['attempt_number'],2)
        self.assertNotEqual(resumed['step']['step_run_id'],sid)
        self.assertTrue(reopened.verify(self.project,self.tid)['valid'])
        self.assertTrue(any(a['artifact_type']=='orphan_partial_output' for a in reopened.artifacts(self.project,self.tid)))

    def test_dispatch_recovery_reuses_existing_job_without_dispatching_again(self):
        acceptance=json.loads((ROOT/'validation/m4-7/acceptance.json').read_text(encoding='utf-8'))
        package=acceptance['isolated_source']['path']
        manifest=json.loads((Path(package)/'manifest.json').read_text(encoding='utf-8'))
        workflow=profile(('proof_handoff','required',[],'proof.dispatch',None),('finalization','required',['proof_handoff'],'task.finalize',None))
        task=self.ledger.create_task(project_id=manifest['project_id'],task_type='fixture_handoff',task_title='TEST ONLY crash after dispatch',
            research_question='Verify a real local file publication without native agents.',workflow_profile=workflow,
            source_roots=[str(ROOT)],output_root=str(self.root/'proof-output'),config={},fixture_only=True,idempotency_key='dispatch-task')
        child,sid=self.worker(task,mode='dispatch_pause',package=package);child.kill();child.wait(timeout=10)
        state=TaskLedger(self.ledger.path);before=list(Path(task['io_policy']['output_root']).rglob('request.json'))
        self.assertEqual(len(before),1)
        with patch('or_discovery.proof_execution.service.ProofExecutionService.dispatch',side_effect=AssertionError('Recovery must not dispatch')):
            result=Recovery(state).resume(task['project_id'],task['task_run_id'],apply=True)
        self.assertEqual(state.steps(task['project_id'],task['task_run_id'])[0]['status'],'completed')
        self.assertEqual(state.get(task['project_id'],task['task_run_id'])['execution_status'],'waiting_for_human')
        self.assertEqual(before,list(Path(task['io_policy']['output_root']).rglob('request.json')))
        self.assertEqual(len(state.get(task['project_id'],task['task_run_id'])['proof_job_refs']),1)

    def test_completion_marker_cannot_replace_source_or_claim_kernel_success(self):
        result=TaskRunner(self.ledger).run(self.project,self.tid,'input_validation',parameters={'paths':[str(self.material)]},idempotency_key='valid')
        step=result['step'];marker=Path(step['completion_marker']['path']);body=json.loads(marker.read_text(encoding='utf-8'))
        body['input_hashes']={};marker.write_text(json.dumps(body),encoding='utf-8')
        changed={'path':str(marker),'sha256':__import__('hashlib').sha256(marker.read_bytes()).hexdigest()}
        with self.assertRaises(ValueError):validate_completion(self.ledger.get(self.project,self.tid),step,changed)

    def test_human_claim_is_local_and_does_not_approve_mathematics(self):
        result=TaskRunner(self.ledger).run(self.project,self.tid,'input_validation',parameters={'paths':[str(self.material)]},idempotency_key='valid')
        step=result['step'];before=self.ledger.get(self.project,self.tid)['research_status']
        self.ledger.human_action(self.project,self.tid,action='accept',object_ref=step['step_run_id'],
            object_hash=canonical_hash(step),actor='TEST ONLY local reviewer',result='task material acknowledged',notes='No mathematical approval.',idempotency_key='human')
        event=self.ledger.events(self.project,self.tid)[-1]
        self.assertEqual(event['actor']['authentication'],'local_assertion')
        self.assertEqual(event['step_run_id'],step['step_run_id'])
        self.assertEqual(self.ledger.get(self.project,self.tid)['research_status'],before)
        self.assertEqual(self.ledger.get(self.project,self.tid)['formal_status'],'not_requested')

    def test_changed_input_retry_needs_explicit_inspection_and_keeps_failed_records(self):
        path=self.root/'inputs/missing.txt';runner=TaskRunner(self.ledger)
        first=runner.run(self.project,self.tid,'input_validation',parameters={'paths':[str(path)]},idempotency_key='fail-one')['step']
        second=runner.run(self.project,self.tid,'input_validation',parameters={'paths':[str(path)]},parent_attempt_ref=first['step_run_id'],
            retry_reason='Still absent',idempotency_key='fail-two')['step']
        path.write_text('newly supplied input',encoding='utf-8')
        self.ledger.human_action(self.project,self.tid,action='acknowledge_retry',object_ref=second['step_run_id'],
            object_hash=canonical_hash(second),actor='TEST ONLY operator',result='inspected; newly supplied input',notes='Explicit input change.',idempotency_key='ack')
        third=runner.run(self.project,self.tid,'input_validation',parameters={'paths':[str(path)]},parent_attempt_ref=second['step_run_id'],
            retry_reason='Input was supplied after inspection',retry_policy='inspect_before_retry',idempotency_key='three')['step']
        self.assertEqual([s['status'] for s in self.ledger.steps(self.project,self.tid)],['failed','failed','completed'])
        self.assertEqual(third['attempt_number'],3)
        self.assertIn('input_hashes_changed_from_parent',third['warnings'])
