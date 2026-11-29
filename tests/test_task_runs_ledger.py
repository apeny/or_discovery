import copy
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
import json
import sqlite3
from unittest.mock import patch
from uuid import uuid4

from tests.helpers import FileTestCase
from tests.task_run_fixtures import create,profile
from or_discovery.task_runs.ledger import TaskLedger
from or_discovery.task_runs.models import TaskRun,StepRun,TaskEvent,ArtifactRef,canonical_hash


class TaskLedgerTests(FileTestCase):
    def setUp(self):
        super().setUp(); self.ledger=TaskLedger.initialize(self.root/'ledger.sqlite3')
        self.task=create(self.ledger,self.root); self.project=self.task['project_id']; self.tid=self.task['task_run_id']

    def begin(self,**kwargs):
        return self.ledger.begin_step(self.project,self.tid,'input_validation',parameters={'paths':[]},
            idempotency_key='first-step',**kwargs)['step']

    def test_required_fields_and_three_status_axes_round_trip(self):
        saved=TaskRun.from_dict(self.ledger.get(self.project,self.tid)).to_dict()
        required={'task_run_id','schema_version','project_id','task_type','task_title','research_question',
            'created_at','started_at','completed_at','execution_status','research_status','formal_status',
            'workflow_profile','input_artifacts','output_artifacts','step_run_refs','candidate_refs','proof_job_refs',
            'dossier_refs','code_revision','config_fingerprint','environment_fingerprint','last_event_seq','last_event_sha256'}
        self.assertTrue(required<=set(saved)); self.assertEqual(saved['execution_status'],'created')
        self.assertEqual(saved['research_status'],'not_started'); self.assertEqual(saved['formal_status'],'not_requested')
        self.assertEqual(TaskLedger(self.ledger.path).get(self.project,self.tid),saved)

    def test_event_chain_is_canonical_and_replays_exact_projection(self):
        self.ledger.queue(self.project,self.tid,reason='Explicit test queue',idempotency_key='queue')
        step=self.begin(); self.ledger.fail_step(self.project,self.tid,step['step_run_id'],code='input_missing',idempotency_key='fail')
        events=self.ledger.events(self.project,self.tid); previous=None
        for sequence,event in enumerate(events,1):
            TaskEvent.from_dict(event)
            self.assertEqual(event['sequence'],sequence); self.assertEqual(event['previous_event_sha256'],previous)
            self.assertEqual(event['event_sha256'],canonical_hash({k:v for k,v in event.items() if k!='event_sha256'}))
            previous=event['event_sha256']
        self.assertEqual(self.ledger.replay(self.project,self.tid)['task'],self.ledger.get(self.project,self.tid))
        self.assertTrue(self.ledger.verify(self.project,self.tid)['valid'])

    def test_append_only_sql_events_and_unique_ids(self):
        step=self.begin(); event=self.ledger.events(self.project,self.tid)[0]
        self.assertNotEqual(step['step_run_id'],event['event_id'])
        with closing(sqlite3.connect(self.ledger.path)) as db, db:
            with self.assertRaises(sqlite3.IntegrityError): db.execute('DELETE FROM task_events')
            with self.assertRaises(sqlite3.IntegrityError): db.execute("UPDATE task_events SET event_json='{}'")

    def test_same_command_is_idempotent_and_different_content_is_rejected(self):
        self.ledger.queue(self.project,self.tid,reason='same',idempotency_key='q')
        before=self.ledger.events(self.project,self.tid)
        self.ledger.queue(self.project,self.tid,reason='same',idempotency_key='q')
        self.assertEqual(before,self.ledger.events(self.project,self.tid))
        with self.assertRaises(ValueError): self.ledger.queue(self.project,self.tid,reason='different',idempotency_key='q')

    def test_concurrent_duplicate_commands_have_one_event(self):
        def command(_):
            TaskLedger(self.ledger.path).queue(self.project,self.tid,reason='same concurrent request',idempotency_key='concurrent')
        with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(command,range(12)))
        self.assertEqual(len(self.ledger.events(self.project,self.tid)),2)

    def test_transaction_failure_does_not_leave_event_or_projection(self):
        before=self.ledger.events(self.project,self.tid)
        with patch.object(self.ledger,'_save_projection',side_effect=sqlite3.IntegrityError('TEST ONLY rollback')):
            with self.assertRaises(sqlite3.IntegrityError): self.ledger.queue(self.project,self.tid,reason='rollback',idempotency_key='rollback')
        self.assertEqual(before,self.ledger.events(self.project,self.tid))
        self.assertEqual(self.ledger.get(self.project,self.tid)['execution_status'],'created')

    def test_project_scope_is_required_for_queries(self):
        other=str(uuid4())
        with self.assertRaises(ValueError):self.ledger.get(other,self.tid)
        with self.assertRaises(ValueError):self.ledger.events(other,self.tid)
        self.assertEqual(self.ledger.list(project_id=other),[])
        self.assertEqual(len(self.ledger.list(project_id=self.project)),1)

    def test_profile_dependencies_cycles_and_missing_steps_are_rejected(self):
        invalid=profile(('input_validation','required',['finalization'],'inputs.validate',None),
                        ('finalization','required',['input_validation'],'task.finalize',None))
        with self.assertRaises(ValueError):create(self.ledger,self.root/'bad',workflow=invalid)
        with self.assertRaises(ValueError):self.ledger.begin_step(self.project,self.tid,'lean_verification',parameters={},idempotency_key='invalid')

    def test_optional_and_not_applicable_skips_are_events_not_successes(self):
        p=profile(('input_validation','optional',[],'inputs.validate',None),
            ('lean_verification','not_applicable',[],'proof.collect','No proof requested.'),
            ('finalization','required',[],'task.finalize',None))
        task=create(self.ledger,self.root/'optional',workflow=p)
        self.ledger.skip_step(task['project_id'],task['task_run_id'],'input_validation',reason='No inputs selected.',idempotency_key='skip')
        steps=self.ledger.steps(task['project_id'],task['task_run_id'])
        self.assertEqual({s['status'] for s in steps},{'skipped'})
        events=self.ledger.events(task['project_id'],task['task_run_id'])
        self.assertEqual(sum(e['event_type']=='step_skipped' for e in events),2)

    def test_retry_is_new_attempt_and_keeps_first_failure(self):
        first=self.begin(); self.ledger.fail_step(self.project,self.tid,first['step_run_id'],code='operation_failed',idempotency_key='failed')
        second=self.ledger.begin_step(self.project,self.tid,'input_validation',parameters={'paths':[]},
            parent_attempt_ref=first['step_run_id'],retry_reason='Explicit safe retry',idempotency_key='retry')['step']
        self.assertNotEqual(first['step_run_id'],second['step_run_id']); self.assertEqual(second['attempt_number'],2)
        self.assertEqual(second['parent_attempt_ref'],first['step_run_id'])
        self.assertEqual(self.ledger.steps(self.project,self.tid)[0]['status'],'failed')

    def test_contract_rejects_unknown_fields_booleans_and_secrets(self):
        bad=copy.deepcopy(self.task); bad['pretend_proved']=True
        with self.assertRaises(ValueError):TaskRun.from_dict(bad)
        step=self.begin(); step['attempt_number']=True
        with self.assertRaises(ValueError):StepRun.from_dict(step)
        with self.assertRaises(ValueError):
            self.ledger.create_task(project_id=str(uuid4()),task_type='test',task_title='test',research_question='safe',
                workflow_profile=self.task['workflow_profile'],source_roots=[str(self.root)],output_root=str(self.root/'no-write'),
                config={'password':'do-not-store'},idempotency_key='secret')

    def test_projection_tampering_is_detected_by_replay(self):
        with closing(sqlite3.connect(self.ledger.path)) as db, db:
            db.execute('UPDATE task_runs SET projection_json=? WHERE task_run_id=?',('{}',self.tid))
        self.assertFalse(self.ledger.verify(self.project,self.tid)['valid'])

    def test_existing_database_cannot_be_overwritten_or_migrated(self):
        before=self.ledger.path.read_bytes()
        with self.assertRaises(FileExistsError):TaskLedger.initialize(self.ledger.path)
        self.assertEqual(before,self.ledger.path.read_bytes())
        with self.assertRaises(FileNotFoundError):TaskLedger(self.root/'absent.sqlite3')
