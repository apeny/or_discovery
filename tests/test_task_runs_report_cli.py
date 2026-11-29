import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.task_run_fixtures import create,profile
from or_discovery.task_runs.ledger import TaskLedger
from or_discovery.task_runs.steps import TaskRunner
from or_discovery.task_runs.report import TaskReporter,verify_report

ROOT=Path(__file__).resolve().parents[1]
FILES={'task-report.json','task-report.md','events.jsonl','artifacts.json','task-manifest.json'}


class TaskReportTests(FileTestCase):
    def setUp(self):
        super().setUp();self.ledger=TaskLedger.initialize(self.root/'ledger.sqlite3')
        self.task=create(self.ledger,self.root);self.project=self.task['project_id'];self.tid=self.task['task_run_id']
        self.file=self.write('inputs/material.txt','offline material')

    def run_input(self):
        return TaskRunner(self.ledger).run(self.project,self.tid,'input_validation',parameters={'paths':[str(self.file)]},idempotency_key='run-input')

    def finalize(self):return TaskReporter(self.ledger).finalize(self.project,self.tid,idempotency_key='finish')

    def test_final_report_has_all_files_and_publication_binding(self):
        self.run_input();result=self.finalize();path=Path(result['path'])
        self.assertEqual({p.name for p in path.iterdir()},FILES)
        task=self.ledger.get(self.project,self.tid)
        self.assertEqual(task['execution_status'],'completed');self.assertEqual(task['archive_status'],'published')
        self.assertEqual(task['formal_status'],'not_requested');self.assertTrue(verify_report(self.ledger,self.project,self.tid,path)['valid'])
        self.assertTrue(self.ledger.verify(self.project,self.tid)['valid'])
        events=self.ledger.events(self.project,self.tid);self.assertEqual(events[-1]['event_type'],'report_published')
        manifest=json.loads((path/'task-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['as_of_event_seq'],events[-2]['sequence'])
        self.assertEqual(len(task['report_refs']),1)

    def test_required_steps_cannot_be_replaced_by_a_completed_report(self):
        with self.assertRaises(ValueError):self.finalize()
        self.assertNotIn(self.ledger.get(self.project,self.tid)['execution_status'],{'completed','completed_with_warnings'})

    def test_failed_or_cancelled_archive_cannot_close_a_live_step(self):
        self.ledger.begin_step(self.project,self.tid,'input_validation',parameters={'paths':[str(self.file)]},idempotency_key='live')
        for outcome in ('failed','cancelled'):
            with self.assertRaises(ValueError):
                TaskReporter(self.ledger).finalize(self.project,self.tid,outcome=outcome,idempotency_key='finish-'+outcome)
        self.assertEqual(self.ledger.steps(self.project,self.tid)[0]['status'],'running')
        self.assertFalse(self.ledger.get(self.project,self.tid)['report_refs'])

    def test_optional_skip_is_warning_and_keeps_reason(self):
        workflow=profile(('input_validation','optional',[],'inputs.validate',None),
            ('lean_verification','not_applicable',[],'proof.collect','No proof requested.'),
            ('finalization','required',[],'task.finalize',None))
        task=create(self.ledger,self.root/'optional',workflow=workflow)
        self.ledger.skip_step(task['project_id'],task['task_run_id'],'input_validation',reason='No material required.',idempotency_key='skip')
        result=TaskReporter(self.ledger).finalize(task['project_id'],task['task_run_id'],idempotency_key='finish')
        self.assertEqual(result['task']['execution_status'],'completed_with_warnings')
        self.assertIn('No material required.',(Path(result['path'])/'events.jsonl').read_text(encoding='utf-8'))

    def test_failure_has_a_final_report_without_faking_required_success(self):
        result=TaskRunner(self.ledger).run(self.project,self.tid,'input_validation',parameters={'paths':[str(self.root/'inputs/missing.txt')]},idempotency_key='missing')
        self.assertEqual(result['step']['status'],'failed')
        final=TaskReporter(self.ledger).finalize(self.project,self.tid,outcome='failed',issues=['Missing input prevents required validation.'],idempotency_key='failed-final')
        self.assertEqual(final['task']['execution_status'],'failed')
        self.assertTrue(verify_report(self.ledger,self.project,self.tid,final['path'])['valid'])
        body=json.loads((Path(final['path'])/'task-report.json').read_text(encoding='utf-8'))
        self.assertTrue(any(s['status']=='failed' for s in body['steps']))

    def test_report_rehashing_does_not_change_bound_publication(self):
        self.run_input();path=Path(self.finalize()['path']);md=path/'task-report.md';md.write_text('completed and proved',encoding='utf-8')
        manifest=json.loads((path/'task-manifest.json').read_text(encoding='utf-8'))
        manifest['file_hashes']['task-report.md']=hashlib.sha256(md.read_bytes()).hexdigest()
        (path/'task-manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
        self.assertFalse(verify_report(self.ledger,self.project,self.tid,path)['valid'])
        self.assertFalse(self.ledger.verify(self.project,self.tid)['valid'])

    def test_repeat_finalize_is_idempotent_and_does_not_overwrite(self):
        self.run_input();first=self.finalize();events=self.ledger.events(self.project,self.tid)
        before={p.name:p.read_bytes() for p in Path(first['path']).iterdir()}
        second=self.finalize();self.assertEqual(first['path'],second['path'])
        self.assertEqual(events,self.ledger.events(self.project,self.tid))
        self.assertEqual(before,{p.name:p.read_bytes() for p in Path(first['path']).iterdir()})

    def test_interim_view_is_not_task_completion_and_export_conflicts(self):
        output=self.root/'interim';reporter=TaskReporter(self.ledger)
        view=reporter.export_view(self.project,self.tid,output)
        self.assertEqual(self.ledger.get(self.project,self.tid)['execution_status'],'created')
        self.assertEqual(view['view_kind'],'interim')
        with self.assertRaises(FileExistsError):reporter.export_view(self.project,self.tid,output)
        self.assertTrue(verify_report(self.ledger,self.project,self.tid,output)['valid'])

    def test_report_write_failure_rolls_back_terminal_events(self):
        self.run_input()
        with patch('or_discovery.task_runs.report.write_bundle',side_effect=OSError('TEST ONLY private details withheld')):
            with self.assertRaises(OSError):self.finalize()
        task=self.ledger.get(self.project,self.tid)
        self.assertNotIn(task['execution_status'],{'completed','completed_with_warnings'})
        self.assertFalse(any(e['event_type']=='task_finished' for e in self.ledger.events(self.project,self.tid)))
        self.assertNotIn('private details',json.dumps(self.ledger.events(self.project,self.tid)))


class TaskCliTests(FileTestCase):
    def call(self,*args):
        system=os.environ.get('SystemRoot',r'C:\Windows')
        env={'SystemRoot':system,'WINDIR':system,'PATH':str(Path(sys.executable).parent)+os.pathsep+str(Path(system)/'System32'),
            'PATHEXT':'.COM;.EXE;.BAT;.CMD','TEMP':str(self.root),'TMP':str(self.root),
            'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','PYTHONPATH':str(ROOT/'src')}
        return subprocess.run([sys.executable,'-m','or_discovery.task_runs','--ledger',str(self.root/'cli.sqlite3'),*args],
            cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',timeout=60)

    def test_help_lists_all_monitoring_commands(self):
        result=self.call('--help');self.assertEqual(result.returncode,0,result.stderr)
        for command in ('list','show','timeline','steps','artifacts','report','verify','resume','health'):
            self.assertIn(command,result.stdout)

    def test_create_run_finish_and_all_monitoring_views_are_json(self):
        self.assertEqual(self.call('init').returncode,0)
        from uuid import uuid4
        project=str(uuid4());material=self.write('inputs/material.txt','CLI material')
        workflow=self.write('profile.json',json.dumps(profile(('input_validation','required',[],'inputs.validate',None),
            ('finalization','required',['input_validation'],'task.finalize',None))))
        made=self.call('create','--project-id',project,'--title','CLI task','--question','Read selected material.',
            '--profile',str(workflow),'--source-root',str(self.root/'inputs'),'--output-root',str(self.root/'output'),'--key','create')
        self.assertEqual(made.returncode,0,made.stdout+made.stderr);task=json.loads(made.stdout);tid=task['task_run_id']
        parameters=self.write('parameters.json',json.dumps({'paths':[str(material)]}))
        run=self.call('run','--project-id',project,'--task-id',tid,'--step','input_validation','--params',str(parameters),'--key','run')
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        for command in ('show','timeline','steps','artifacts','verify','resume'):
            result=self.call(command,'--project-id',project,'--task-id',tid)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr);json.loads(result.stdout)
        listed=self.call('list','--project-id',project);self.assertEqual(listed.returncode,0);self.assertEqual(len(json.loads(listed.stdout)),1)
        finished=self.call('finish','--project-id',project,'--task-id',tid,'--key','finish')
        self.assertEqual(finished.returncode,0,finished.stdout+finished.stderr)
        report=self.call('report','--project-id',project,'--task-id',tid)
        self.assertEqual(report.returncode,0,report.stdout+report.stderr)
        self.assertEqual(json.loads(finished.stdout)['task']['execution_status'],'completed')

    def test_invalid_inputs_are_safe_errors_without_tracebacks(self):
        self.assertEqual(self.call('init').returncode,0)
        result=self.call('show','--project-id','bad-id','--task-id','bad-id')
        self.assertEqual(result.returncode,2);self.assertNotIn('Traceback',result.stderr+result.stdout)
        self.assertFalse(json.loads(result.stdout)['formal_verification'])
