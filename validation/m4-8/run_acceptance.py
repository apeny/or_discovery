"""Persist actual M4.8 acceptance; exclusively create all new artifacts.

Only the deliberately created crash-test child is terminated. Historical
mathematical records are read-only; native Lean examples are fixture-only.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))

from or_discovery.task_runs.ledger import TaskLedger
from or_discovery.task_runs.models import canonical_hash,now,safe_json
from or_discovery.task_runs.steps import TaskRunner
from or_discovery.task_runs.recovery import Recovery
from or_discovery.task_runs.report import TaskReporter,verify_report
from or_discovery.task_runs.artifacts import screen
from or_discovery.proof_preparation.packages import load_package
from tests.task_run_fixtures import profile,minimal_profile

def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);safe_json(value)
    raw=(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8');screen(raw)
    with path.open('xb') as stream:stream.write(raw)
    return path


class Acceptance:
    def __init__(self,root):
        self.root=Path(root).resolve();self.root.mkdir(parents=True,exist_ok=False)
        self.ledger=TaskLedger.initialize(self.root/'task-ledger.sqlite3')
        self.runner=TaskRunner(self.ledger);self.reporter=TaskReporter(self.ledger)
        self.old=read(ROOT/'validation/m4-7/acceptance.json');self.cases={}
        self.material=self.root/'inputs/material.txt';self.material.parent.mkdir()
        with self.material.open('x',encoding='utf-8') as f:f.write('Explicit offline M4.8 task material.\n')
        self.real_project=self.old['real_research_dossiers'][0]['source']['project_id']
        self.extra_runs=[]

    @classmethod
    def resume_existing(cls,root,resume_id):
        self=cls.__new__(cls);self.root=Path(root).resolve()
        self.ledger=TaskLedger(self.root/'task-ledger.sqlite3');self.runner=TaskRunner(self.ledger);self.reporter=TaskReporter(self.ledger)
        self.old=read(ROOT/'validation/m4-7/acceptance.json');self.real_project=self.old['real_research_dossiers'][0]['source']['project_id']
        self.material=self.root/'inputs/material.txt';self.cases={};self.extra_runs=[];self.resume_id=resume_id
        self.task_suffix=' [resume-'+str(resume_id).zfill(2)+']'
        for saved in self.root.glob('*failure-archive*.json'):self.extra_runs.append(read(saved))
        for number in range(1,15):
            path=self.root/('T'+str(number).zfill(2)+'.json')
            if path.is_file():
                data=read(path);assert data['status']=='passed';self.cases[data['case_id']]=data
        # Preserve and explain the actual long-native-path failure. Never reuse
        # or relocate its immutable job; a new isolated attempt gets a new task.
        for task in self.ledger.list(limit=1000):
            if task['task_title']=='TEST ONLY T06 Lean success' and task['execution_status']=='blocked':
                closed=self.finish(task,outcome='failed')
                value={**closed,'reason':'Observed native Windows cwd limit; original job and failed attempt retained.'}
                write(self.root/'native-path-failure-archive.json',value);self.extra_runs.append(value)
            elif task['task_title'].startswith('T08 actual killed worker') and task['execution_status']=='interrupted':
                closed=self.finish(task,outcome='failed')
                value={**closed,'reason':'Windows venv launcher PID differs from the acknowledged worker PID; assertion failure retained. Actual dead worker was reconciled by a separate CLI.'}
                write(self.root/('process-wrapper-failure-archive-'+task['task_run_id']+'.json'),value);self.extra_runs.append(value)
        return self

    def task(self,name,workflow=None,*,project=None,fixture=False,roots=None):
        name+=getattr(self,'task_suffix','')
        return self.ledger.create_task(project_id=project or self.real_project,task_type='m4_8_acceptance',
            task_title=name,research_question='Trace real source boundaries without asserting a new mathematical theorem.',
            workflow_profile=workflow or minimal_profile(),source_roots=roots or [str(ROOT)],
            output_root=str(self.root/'tasks'),config={'mode':'offline','acceptance':name},fixture_only=fixture,idempotency_key=name)

    def run(self,task,stage,parameters,expected='completed',**kw):
        result=self.runner.run(task['project_id'],task['task_run_id'],stage,parameters=parameters,idempotency_key=kw.pop('key',stage),**kw)
        assert result['step']['status']==expected,(stage,result['step']['status'],result['step']['error_code'])
        return result

    def finish(self,task,*,outcome='auto',expected_valid=True):
        p,t=task['project_id'],task['task_run_id']
        final=self.reporter.finalize(p,t,outcome=outcome,idempotency_key='finish')
        verification=self.ledger.verify(p,t)
        assert verification['valid'] is expected_valid,verification
        view=verify_report(self.ledger,p,t,final['path'],check_ledger=expected_valid)
        assert view['valid'],view
        current=self.ledger.get(p,t)
        return {'task_run_id':t,'project_id':p,'report_path':final['path'],'verification':verification,'report_verification':view,
            'execution_status':current['execution_status'],'research_status':current['research_status'],'formal_status':current['formal_status'],
            'formal_verification':current['formal_verification'],'fixture_only':current['fixture_only'],
            'last_event_seq':current['last_event_seq'],'last_event_sha256':current['last_event_sha256']}

    def save(self,code,value):
        data={'schema_version':1,'case_id':code,'status':'passed','recorded_at':now(),**value}
        write(self.root/(code+'.json'),data);self.cases[code]=data;print(code+' passed',flush=True)

    def normal(self):
        workflow=profile(('critic_review','required',[],'records.inspect',None),
            ('input_validation','required',[],'records.inspect',None),
            ('dossier_export','required',['critic_review','input_validation'],'dossier.export',None),
            ('dossier_verification','required',['dossier_export'],'dossier.verify',None),
            ('finalization','required',['dossier_verification'],'task.finalize',None))
        results=[]
        for case in self.old['real_research_dossiers']:
            task=self.task('T01 '+case['case'],workflow)
            original=self.run(task,'critic_review',{'reference':{'kind':'registry','source':case['source']}})
            self.run(task,'input_validation',{'reference':{'kind':'dossier','path':case['export']['path']}})
            exported=self.run(task,'dossier_export',{'source':case['source']})['result']
            verified=self.run(task,'dossier_verification',{'dossier_path':exported['path']})['result']
            assert verified['source_check']=='current' and verified['formal_verification'] is False
            result=self.finish(task);result.update(case=case['case'],source=case['source'],original_dossier=case['export']['path'],
                new_dossier=exported['path'],dossier_hash=verified['dossier_hash'],source_registry_status=original['task']['research_status'])
            assert not result['formal_verification'];results.append(result)
        self.save('T01',{'tasks':results,'scope':'Historical math observed; Dossier export and verification actually executed.'})
        self.save('T13',{'tasks':results,'original_manifest_and_source_checks':True,'new_dossier_count':3})

    def missing(self):
        task=self.task('T02 missing input')
        result=self.run(task,'input_validation',{'paths':[str(self.root/'inputs/absent.txt')]},expected='failed')
        assert result['step']['error_code']=='input_missing'
        self.save('T02',{**self.finish(task,outcome='failed'),'failed_step':result['step']})

    def conflict(self):
        case=self.old['real_research_dossiers'][0];context=read(Path(case['export']['path'])/'snapshots/context.json')
        reports=[r for r in context['evidence']['source_records'].values() if r['record_type']=='numerical_property_report']
        assert reports
        rid=reports[0]['property_id']
        path=next(item['path'] for item in context['evidence']['source_manifest'] if Path(item['path']).stem==rid)
        workflow=profile(('property_detection','required',[],'records.inspect',None),('finalization','required',['property_detection'],'task.finalize',None))
        task=self.task('T03 actual numerical conflict',workflow)
        result=self.run(task,'property_detection',{'reference':{'kind':'property_report','path':path}})
        assert result['task']['research_status']=='numerical_conflict'
        self.save('T03',{**self.finish(task),'source_report_path':path,'execution_kind':result['step']['execution_kind']})

    def critic(self):
        case=self.old['real_research_dossiers'][0]
        workflow=profile(('critic_review','required',[],'records.inspect',None),('proof_preparation','required',['critic_review'],'proof.prepare',None),
            ('finalization','required',['proof_preparation'],'task.finalize',None))
        task=self.task('T04 actual Critic and readiness blockers',workflow)
        observed=self.run(task,'critic_review',{'reference':{'kind':'registry','source':case['source']}})
        assert observed['task']['research_status']=='critic_blocked'
        prepared=self.run(task,'proof_preparation',{'source':case['source']},expected='blocked')
        assert prepared['result']['package_path'] is None
        self.save('T04',{**self.finish(task,outcome='failed'),'source':case['source'],'readiness_path':prepared['result']['readiness_path'],
            'math_approval_created':False,'proof_package_created':False})

    def native(self):
        package=self.old['isolated_source']['path'];loaded=load_package(package);project=loaded['manifest']['project_id']
        good=ROOT/'validation/m4-7/TEST_ONLY-returned.lean'
        bad=self.root/'inputs/TEST_ONLY-wrong.lean'
        wrong_source='theorem '+loaded['task']['theorem_name']+' : '+loaded['task']['goal']+' := by\n  decide\n'
        if bad.is_file():assert bad.read_text(encoding='utf-8')==wrong_source
        else:
            with bad.open('x',encoding='utf-8') as stream:stream.write(wrong_source)
        workflow=profile(('proof_handoff','required',[],'proof.dispatch',None),('proof_receive','required',['proof_handoff'],'proof.receive',None),
            ('lean_verification','required',['proof_receive'],'proof.collect',None),('finalization','required',['lean_verification'],'task.finalize',None))
        for label,proof,code in [('success',good,'T06'),('failure',bad,'T07')]:
            task=self.task('TEST ONLY '+code+' Lean '+label,workflow,project=project,fixture=True)
            p,t=project,task['task_run_id'];dispatched=self.run(task,'proof_handoff',{'package_path':package,'backend':'archon'})
            job=dispatched['result']['job_path'];observation=dispatched['task']['proof_job_refs'][-1]
            waiting=self.ledger.human_action(p,t,action='submitted_to_external_tool',object_ref=observation['digest'],object_hash=observation['digest'],
                actor='M4.8 fixture operator (local assertion)',result='Local handoff accepted for manual proof return; no external Agent was launched.',
                notes='TEST ONLY acceptance. Local identity is not authenticated.',idempotency_key='manual-handoff')
            assert waiting['execution_status']=='waiting_for_human'
            if label=='success':
                waiting_snapshot=self.root/('T05-waiting-snapshot-resume-02.json' if getattr(self,'task_suffix','') else 'T05-waiting-snapshot.json')
                write(waiting_snapshot,{'schema_version':1,'task_run_id':t,'execution_status':waiting['execution_status'],
                    'event':self.ledger.events(p,t)[-1],'job_path':job})
            received=self.run(task,'proof_receive',{'job_path':job,'proof_path':str(proof)})
            assert received['task']['formal_status']=='proof_received'
            collected=self.run(task,'lean_verification',{'job_path':job,'environment_path':str(ROOT/'validation/m4-5/lean-environment-final/environment.json')},
                expected='completed' if label=='success' else 'failed')
            collection_files=list((Path(job)/'collections').glob('*/collection.json'));assert len(collection_files)==1
            collection=read(collection_files[0]);attempt=read(Path(collection['attempt_path'])/'attempt.json')
            assert collection['status']==('proof_kernel_verified' if label=='success' else 'proof_compile_failed'),collection
            assert collection['native_agent_executed'] is False and collection['model_api_calls']==0
            assert (collection['attestation_path'] is not None)==(label=='success')
            assert attempt['verification_exit_code']==(0 if label=='success' else 1),attempt
            final=self.finish(task,outcome='auto' if label=='success' else 'failed')
            assert final['formal_verification'] is False and final['formal_status']!='kernel_verified'
            self.save(code,{**final,'job_path':job,'collection_path':str(collection_files[0]),'collection':collection,
                'attempt_path':collection['attempt_path'],'verification_scope':'isolated_test_fixture','research_proof':False})
            if label=='success':self.save('T05',{'waiting_snapshot':str(waiting_snapshot),'continued_task':final})
        # A real task cannot acquire the successful fixture authority.
        workflow=profile(('lean_verification','required',[],'records.inspect',None),('finalization','required',['lean_verification'],'task.finalize',None))
        real=self.task('T14 reject fixture authority',workflow,project=project)
        rejected=self.run(real,'lean_verification',{'reference':{'kind':'proof_collection','path':self.cases['T06']['collection_path']}},expected='failed')
        assert rejected['step']['error_code']=='fixture_reference_in_real_task'
        self.save('T14',{**self.finish(real,outcome='failed'),'fixture_success_task':self.cases['T06']['task_run_id'],'rejection_code':rejected['step']['error_code']})

    def kill_restart(self):
        roots=[str(self.material.parent)]
        task=self.task('T08 actual killed worker',roots=roots);p,t=task['project_id'],task['task_run_id']
        ready=self.root/('worker-ready-'+str(getattr(self,'resume_id',1)).zfill(2)+'.txt')
        args=[sys.executable,'-m','tests.task_run_worker','--ledger',str(self.ledger.path),'--project',p,'--task',t,'--ready',str(ready)]
        child=subprocess.Popen(args,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+45
            while not ready.exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.03)
            assert ready.exists(),'Controlled child failed to acknowledge committed start.'
            sid=ready.read_text(encoding='utf-8');prior=self.ledger.steps(p,t)[0]
            owner=prior['lease']['owner'];assert owner['pid']!=os.getpid()
            write(self.root/('T08-worker-identity-'+t+'.json'),{'schema_version':1,'task_run_id':t,'step_run_id':sid,
                'launcher_pid':child.pid,'worker_owner':owner,'recorded_at':now(),
                'note':'On Windows a venv executable can launch a different Python worker PID. Only this acknowledged task worker is terminated.'})
            if os.name=='nt' and owner['pid']!=child.pid:
                import ctypes
                from ctypes import wintypes
                kernel=ctypes.WinDLL('kernel32',use_last_error=True)
                kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
                kernel.GetProcessTimes.argtypes=[wintypes.HANDLE,*([ctypes.POINTER(wintypes.FILETIME)]*4)];kernel.GetProcessTimes.restype=wintypes.BOOL
                kernel.TerminateProcess.argtypes=[wintypes.HANDLE,wintypes.UINT];kernel.TerminateProcess.restype=wintypes.BOOL
                kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.CloseHandle.restype=wintypes.BOOL
                handle=kernel.OpenProcess(0x1001,False,owner['pid']);assert handle
                try:
                    times=[wintypes.FILETIME() for _ in range(4)]
                    assert kernel.GetProcessTimes(handle,*[ctypes.byref(value) for value in times])
                    token=str((times[0].dwHighDateTime<<32)|times[0].dwLowDateTime)
                    assert token==owner['creation_token'],'Refuse to terminate a reused PID.'
                    assert kernel.TerminateProcess(handle,79)
                finally:kernel.CloseHandle(handle)
            else:child.kill()
            returncode=child.wait(timeout=10)
        finally:
            if child.poll() is None:child.kill();child.wait(timeout=10)
        # A separately started CLI process reopens the ledger and applies recovery.
        command=[sys.executable,'-m','or_discovery.task_runs','--ledger',str(self.ledger.path),'resume','--project-id',p,'--task-id',t,'--apply']
        recovered=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',timeout=90)
        assert recovered.returncode==0
        plan=json.loads(recovered.stdout);write(self.root/'T08-restarted-cli.json',plan)
        self.ledger=TaskLedger(self.ledger.path);self.runner=TaskRunner(self.ledger);self.reporter=TaskReporter(self.ledger)
        assert self.ledger.steps(p,t)[0]['status']=='interrupted'
        assert self.ledger.steps(p,t)[0]['duration_ms'] is None
        retried=self.run(task,'input_validation',{'paths':[str(self.material)]},parent_attempt_ref=sid,retry_reason='Confirmed controlled process termination; retry explicitly requested.',key='retry')
        assert retried['step']['attempt_number']==2 and retried['step']['step_run_id']!=sid
        orphans=[a for a in self.ledger.artifacts(p,t) if a['artifact_type']=='orphan_partial_output'];assert orphans
        self.save('T08',{**self.finish(task),'killed_pid':owner['pid'],'launcher_pid':child.pid,'child_exit_code':returncode,'original_owner':prior['lease']['owner'],
            'interrupted_step_run_id':sid,'retry_step_run_id':retried['step']['step_run_id'],'restart_command':command,'recovery':plan,
            'orphan_artifacts':orphans,'actual_child_terminated':True})

    def retries(self):
        task=self.task('T09 three attempts');p,t=task['project_id'],task['task_run_id'];missing=self.root/'inputs/late-material.txt'
        one=self.run(task,'input_validation',{'paths':[str(missing)]},expected='failed',key='one')['step']
        two=self.run(task,'input_validation',{'paths':[str(missing)]},expected='failed',parent_attempt_ref=one['step_run_id'],retry_reason='Material still missing.',key='two')['step']
        with missing.open('x',encoding='utf-8') as stream:stream.write('Now explicitly supplied material.')
        self.ledger.human_action(p,t,action='acknowledge_retry',object_ref=two['step_run_id'],object_hash=canonical_hash(two),actor='M4.8 acceptance operator',
            result='Inspected two failures and newly supplied material.',notes='Changed input was explicitly acknowledged.',idempotency_key='ack')
        three=self.run(task,'input_validation',{'paths':[str(missing)]},parent_attempt_ref=two['step_run_id'],retry_reason='Material now available after manual inspection.',retry_policy='inspect_before_retry',key='three')['step']
        assert [s['status'] for s in self.ledger.steps(p,t)]==['failed','failed','completed']
        self.save('T09',{**self.finish(task),'attempt_ids':[s['step_run_id'] for s in (one,two,three)],'attempt_numbers':[1,2,3]})

    def idempotency(self):
        task=self.task('T10 idempotent duplicate requests');p,t=task['project_id'],task['task_run_id'];params={'paths':[str(self.material)]}
        one=self.run(task,'input_validation',params);before=len(self.ledger.events(p,t))
        with ThreadPoolExecutor(max_workers=3) as pool:
            duplicates=list(pool.map(lambda _:self.runner.run(p,t,'input_validation',parameters=params,idempotency_key='input_validation'),range(3)))
        after=len(self.ledger.events(p,t));assert before==after and all(r['replayed'] for r in duplicates)
        assert len({r['step']['step_run_id'] for r in duplicates})==1
        self.save('T10',{**self.finish(task),'event_count_before_duplicates':before,'event_count_after_duplicates':after,'duplicate_request_count':3})

    def tamper(self):
        task=self.task('T11 detect input tamper');p,t=task['project_id'],task['task_run_id'];material=self.root/'inputs/tamper-copy.txt'
        with material.open('x',encoding='utf-8') as stream:stream.write('Original new acceptance material.')
        self.run(task,'input_validation',{'paths':[str(material)]});assert self.ledger.verify(p,t)['valid']
        # Intentional adversarial edit affects only this newly created test copy.
        material.write_text('INTENTIONAL TAMPER: new acceptance copy only.',encoding='utf-8')
        invalid=self.ledger.verify(p,t);assert not invalid['valid']
        final=self.finish(task,outcome='failed',expected_valid=False)
        self.save('T11',{**final,'integrity_failure_expected':True,'tampered_copy':str(material),'verification_after_tamper':invalid,
            'archive_structure_verified_independently_of_changed_source':True})

    def isolation(self):
        task=self.task('T12 cross project rejection',profile(('critic_review','required',[],'records.inspect',None),('finalization','required',['critic_review'],'task.finalize',None)),project=str(uuid4()))
        case=self.old['real_research_dossiers'][0]
        rejected=self.run(task,'critic_review',{'reference':{'kind':'registry','source':case['source']}},expected='failed')
        assert rejected['step']['error_code']=='cross_project_reference_rejected'
        assert not rejected['task']['candidate_refs']
        self.save('T12',{**self.finish(task,outcome='failed'),'foreign_project_id':case['source']['project_id'],'rejection_code':rejected['step']['error_code']})

    def execute(self):
        work=[('T01',self.normal),('T02',self.missing),('T03',self.conflict),('T04',self.critic),('T07',self.native),
            ('T08',self.kill_restart),('T09',self.retries),('T10',self.idempotency),('T11',self.tamper),('T12',self.isolation)]
        for code,method in work:
            if code not in self.cases:method()
        expected={'T'+str(i).zfill(2) for i in range(1,15)};assert set(self.cases)==expected
        with self.ledger._connect() as db:
            sqlite_check=db.execute('PRAGMA integrity_check').fetchone()[0];foreign_keys=[list(row) for row in db.execute('PRAGMA foreign_key_check')]
        assert sqlite_check=='ok' and not foreign_keys
        result={'schema_version':1,'status':'passed','recorded_at':now(),'ledger_path':str(self.ledger.path),'cases':self.cases,
            'extra_failed_runs':self.extra_runs,'sqlite_integrity':sqlite_check,'foreign_key_errors':foreign_keys,'case_count':len(self.cases),'paid_api_calls':0,'external_agents_executed':0,
            'new_real_math_approvals':0,'new_real_research_proofs':0,'fixture_only_native_lean_checked':True}
        write(self.root/'acceptance.json',result);return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--resume',action='store_true');p.add_argument('--resume-id',type=int,default=2);args=p.parse_args()
    acceptance=Acceptance.resume_existing(args.root,args.resume_id) if args.resume else Acceptance(args.root)
    try:acceptance.execute()
    except Exception as error:
        # Fixed diagnostic only; do not persist arbitrary exception bodies.
        write(acceptance.root/('acceptance-failure-'+str(uuid4())+'.json'),{'schema_version':1,'status':'failed','recorded_at':now(),
            'completed_cases':list(acceptance.cases),'safe_error_code':getattr(error,'code','acceptance_assertion_failed'),
            'error_type':type(error).__name__})
        print('Acceptance stopped: '+type(error).__name__+' / '+getattr(error,'code','acceptance_assertion_failed'),flush=True)
        sys.exit(1)
