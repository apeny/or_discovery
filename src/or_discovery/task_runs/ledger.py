"""Independent SQLite event authority with atomic projections and command replay."""
from contextlib import closing,contextmanager
from datetime import datetime
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from .models import (TaskRun,StepRun,TaskEvent,ArtifactRef,LedgerError,OPERATIONS,TERMINAL,
    canonical,canonical_hash,detached,now,safe_json,safe_path,validate_profile,provenance,normalized_parameters)
from .events import reduce_event,latest,specification
from .steps import owner_identity,new_lease
from ..agent_models import identifier,timestamp
from ..conjectures import validation as v

APPLICATION_ID=0x4f52544c
SCHEMA='''
CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY,script_sha256 TEXT NOT NULL);
CREATE TABLE task_runs(task_run_id TEXT PRIMARY KEY,project_id TEXT NOT NULL,creation_key TEXT NOT NULL,
 request_sha256 TEXT NOT NULL,last_sequence INTEGER NOT NULL,last_hash TEXT,projection_json TEXT NOT NULL,
 UNIQUE(project_id,creation_key));
CREATE TABLE task_events(task_run_id TEXT NOT NULL,sequence INTEGER NOT NULL,event_id TEXT NOT NULL UNIQUE,
 event_sha256 TEXT NOT NULL,event_json TEXT NOT NULL,PRIMARY KEY(task_run_id,sequence),
 FOREIGN KEY(task_run_id) REFERENCES task_runs(task_run_id));
CREATE TABLE commands(task_run_id TEXT NOT NULL,idempotency_key TEXT NOT NULL,request_sha256 TEXT NOT NULL,
 result_json TEXT NOT NULL,PRIMARY KEY(task_run_id,idempotency_key),FOREIGN KEY(task_run_id) REFERENCES task_runs(task_run_id));
CREATE TABLE identities(identity TEXT PRIMARY KEY,kind TEXT NOT NULL,task_run_id TEXT NOT NULL,
 FOREIGN KEY(task_run_id) REFERENCES task_runs(task_run_id));
CREATE INDEX task_project_lookup ON task_runs(project_id,task_run_id);
'''
TABLES={'schema_migrations','task_runs','task_events','commands','identities'}
TRIGGERS='\n'.join("CREATE TRIGGER immutable_"+table+'_'+action.lower()+" BEFORE "+action+' ON '+table+
                  " BEGIN SELECT RAISE(ABORT,'task ledger records are append-only'); END;"
                  for table in ('schema_migrations','task_events','commands','identities') for action in ('UPDATE','DELETE'))
SCHEMA_HASH=canonical_hash({'schema':SCHEMA,'triggers':TRIGGERS})
SYSTEM={'kind':'system','identifier':'or_discovery.task_runs','authentication':'not_applicable'}


class TaskLedger:
    def __init__(self,path='.or-discovery/task-runs.sqlite3'):
        self.path=safe_path(path)
        if not self.path.is_file():raise FileNotFoundError('Task ledger does not exist; initialize explicitly.')
        with self._connect() as db:
            if db.execute('PRAGMA application_id').fetchone()[0]!=APPLICATION_ID or db.execute('PRAGMA user_version').fetchone()[0]!=1:
                raise LedgerError('ledger_schema_unsupported')
            if {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}!=TABLES:
                raise LedgerError('ledger_schema_unsupported')
            row=db.execute('SELECT script_sha256 FROM schema_migrations WHERE version=1').fetchone()
            if row is None or row[0]!=SCHEMA_HASH:raise LedgerError('ledger_migration_hash_invalid')

    @classmethod
    def initialize(cls,path='.or-discovery/task-runs.sqlite3'):
        path=safe_path(path);path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb'):pass
        with closing(sqlite3.connect(path)) as db:
            db.executescript('BEGIN IMMEDIATE;\n'+SCHEMA+TRIGGERS+
                f'\nPRAGMA application_id={APPLICATION_ID};\nPRAGMA user_version=1;')
            db.execute('INSERT INTO schema_migrations VALUES(1,?)',(SCHEMA_HASH,));db.commit()
        return cls(path)

    @contextmanager
    def _connect(self,write=False):
        safe_path(self.path)
        with closing(sqlite3.connect(self.path.as_uri()+('?mode=rw' if write else '?mode=ro'),uri=True,timeout=10)) as db:
            db.row_factory=sqlite3.Row;db.execute('PRAGMA foreign_keys=ON')
            if not write:db.execute('PRAGMA query_only=ON')
            try:
                if write:db.execute('BEGIN IMMEDIATE')
                yield db
                if write:db.commit()
            except BaseException:
                if write:db.rollback()
                raise

    @staticmethod
    def _row(db,project,tid):
        identifier(project);identifier(tid)
        row=db.execute('SELECT * FROM task_runs WHERE project_id=? AND task_run_id=?',(project,tid)).fetchone()
        if row is None:raise LedgerError('task_not_in_project')
        return row

    @staticmethod
    def _replay_rows(db,tid):
        rows=db.execute('SELECT sequence,event_sha256,event_json FROM task_events WHERE task_run_id=? ORDER BY sequence LIMIT 100001',(tid,)).fetchall()
        if len(rows)>100000:raise LedgerError('event_limit_exceeded')
        state=None
        for row in rows:
            event=v.strict_json_loads(row['event_json'])
            if event['sequence']!=row['sequence'] or event['event_sha256']!=row['event_sha256']:raise LedgerError('event_row_binding_invalid')
            state=reduce_event(state,event)
        if state is None:raise LedgerError('missing_task_history')
        return state

    @classmethod
    def _state(cls,db,project,tid,*,replay=False):
        row=cls._row(db,project,tid);state=v.strict_json_loads(row['projection_json']);TaskRun.from_dict(state['task'])
        if state['task']['last_event_seq']!=row['last_sequence'] or state['task']['last_event_sha256']!=row['last_hash']:
            raise LedgerError('projection_head_binding_invalid')
        if replay and cls._replay_rows(db,tid)!=state:raise LedgerError('projection_replay_mismatch')
        return state

    def _save_projection(self,db,state):
        task=state['task']
        db.execute('UPDATE task_runs SET last_sequence=?,last_hash=?,projection_json=? WHERE task_run_id=? AND project_id=?',
            (task['last_event_seq'],task['last_event_sha256'],canonical(state),task['task_run_id'],task['project_id']))

    @staticmethod
    def _identity(db,value,kind,tid):db.execute('INSERT INTO identities VALUES(?,?,?)',(value,kind,tid))

    def _append(self,db,state,kind,payload,*,tid=None,step_id=None,actor=None):
        task=state['task'] if state else None;tid=task['task_run_id'] if task else tid
        event={'schema_version':1,'record_type':'task_event','event_id':str(uuid4()),'task_run_id':tid,
            'sequence':task['last_event_seq']+1 if task else 1,'event_type':kind,'step_run_id':step_id,
            'actor':actor or SYSTEM,'occurred_at':now(),'payload':detached(payload),
            'previous_event_sha256':task['last_event_sha256'] if task else None}
        event['event_sha256']=canonical_hash(event);result=reduce_event(state,event)
        self._identity(db,event['event_id'],'event',tid)
        if kind in {'step_started','step_skipped'}:self._identity(db,step_id,'step',tid)
        for artifact in payload.get('artifacts',[]):self._identity(db,artifact['artifact_id'],'artifact',tid)
        db.execute('INSERT INTO task_events VALUES(?,?,?,?,?)',(tid,event['sequence'],event['event_id'],event['event_sha256'],canonical(event)))
        return result,event

    def _command(self,project,tid,key,request,action):
        v._text(key,'idempotency key',limit=160);safe_json(request);digest=canonical_hash(request)
        with self._connect(True) as db:
            state=self._state(db,project,tid,replay=True)
            prior=db.execute('SELECT * FROM commands WHERE task_run_id=? AND idempotency_key=?',(tid,key)).fetchone()
            if prior:
                if prior['request_sha256']!=digest:raise LedgerError('idempotency_content_conflict')
                return state,v.strict_json_loads(prior['result_json']),True
            state,result=action(db,state)
            self._save_projection(db,state)
            db.execute('INSERT INTO commands VALUES(?,?,?,?)',(tid,key,digest,canonical(result)))
        return state,result,False

    def create_task(self,*,project_id,task_type,task_title,research_question,workflow_profile,source_roots,
                    output_root,config=None,fixture_only=False,idempotency_key):
        identifier(project_id);validate_profile(workflow_profile)
        if type(fixture_only) is not bool:raise LedgerError('fixture_flag_invalid')
        for key,value in [('task_type',task_type),('task_title',task_title),('research_question',research_question)]:v._text(value,key)
        roots=[str(safe_path(p)) for p in v._array(source_roots,'source roots',1,32)]
        from ..conjectures.paths import _path
        aliases=[str(_path(p)) for p in source_roots]
        output=str(safe_path(output_root));config={} if config is None else config
        request={'project_id':project_id,'task_type':task_type,'task_title':task_title,'research_question':research_question,
            'workflow_profile':workflow_profile,'source_roots':roots,'output_root':output,'config':config,'fixture_only':fixture_only}
        safe_json(request);v._text(idempotency_key,'creation key',limit=160);digest=canonical_hash(request);code=provenance()
        with self._connect(True) as db:
            prior=db.execute('SELECT * FROM task_runs WHERE project_id=? AND creation_key=?',(project_id,idempotency_key)).fetchone()
            if prior:
                if prior['request_sha256']!=digest:raise LedgerError('idempotency_content_conflict')
                return self._state(db,project_id,prior['task_run_id'])['task']
            tid=str(uuid4());created=now()
            task={'schema_version':1,'record_type':'task_run','task_run_id':tid,'project_id':project_id,'task_type':task_type,
                'task_title':task_title,'research_question':research_question,'created_at':created,'started_at':None,'completed_at':None,
                'execution_status':'created','research_status':'not_started','formal_status':'not_requested',
                'workflow_profile':detached(workflow_profile),'input_artifacts':[],'output_artifacts':[],'step_run_refs':[],
                'candidate_refs':[],'proof_job_refs':[],'dossier_refs':[],'code_revision':code['code_revision'],
                'config_fingerprint':canonical_hash({'config':config,'profile':workflow_profile}),
                'environment_fingerprint':code['environment_fingerprint'],'last_event_seq':0,'last_event_sha256':None,
                'fixture_only':fixture_only,'io_policy':{'source_roots':roots,'source_root_aliases':aliases,'output_root':str(safe_path(Path(output)/tid))},
                'code_provenance':code,'source_observations':[],'report_refs':[],'unresolved_issues':[],
                'archive_status':'not_published','formal_verification':False}
            TaskRun.from_dict(task)
            db.execute('INSERT INTO task_runs VALUES(?,?,?,?,0,NULL,?)',(tid,project_id,idempotency_key,digest,'{}'))
            self._identity(db,tid,'task',tid)
            state,_=self._append(db,None,'task_created',{'task':task},tid=tid)
            for spec in workflow_profile['steps']:
                if spec['step_name']=='task_created':
                    from time import perf_counter_ns
                    start=perf_counter_ns();creation=self._new_step(state,'task_created',{})
                    state,_=self._append(db,state,'step_started',{'step':creation},step_id=creation['step_run_id'])
                    state,_=self._append(db,state,'step_completed',{'artifacts':[],'observations':[],'warnings':[],
                        'duration_ms':max(0,(perf_counter_ns()-start)//1000000),'marker':None,'recovered':False,'status':'completed'},step_id=creation['step_run_id'])
                elif spec['requirement']=='not_applicable':
                    skipped=self._new_step(state,spec['step_name'],{},status='skipped')
                    state,_=self._append(db,state,'step_skipped',{'step':skipped,'reason':spec['skip_reason']},step_id=skipped['step_run_id'])
            self._save_projection(db,state)
        return state['task']

    def get(self,project_id,task_run_id):
        with self._connect() as db:return detached(self._state(db,project_id,task_run_id)['task'])

    def list(self,*,project_id=None,limit=100):
        v._integer(limit,'limit',1,1000)
        with self._connect() as db:
            if project_id is None:rows=db.execute('SELECT projection_json FROM task_runs ORDER BY rowid DESC LIMIT ?',(limit,)).fetchall()
            else:
                identifier(project_id);rows=db.execute('SELECT projection_json FROM task_runs WHERE project_id=? ORDER BY rowid DESC LIMIT ?',(project_id,limit)).fetchall()
            return [v.strict_json_loads(row[0])['task'] for row in rows]

    def events(self,project_id,task_run_id,*,limit=100000):
        v._integer(limit,'limit',1,100000)
        with self._connect() as db:
            self._row(db,project_id,task_run_id)
            return [v.strict_json_loads(row[0]) for row in db.execute('SELECT event_json FROM task_events WHERE task_run_id=? ORDER BY sequence LIMIT ?',(task_run_id,limit))]

    def replay(self,project_id,task_run_id):
        with self._connect() as db:self._row(db,project_id,task_run_id);return self._replay_rows(db,task_run_id)

    def steps(self,project_id,task_run_id):
        with self._connect() as db:
            state=self._state(db,project_id,task_run_id)
            return [state['steps'][sid] for sid in state['task']['step_run_refs']]

    def artifacts(self,project_id,task_run_id):
        with self._connect() as db:return list(self._state(db,project_id,task_run_id)['artifacts'].values())

    def queue(self,project,tid,*,reason,idempotency_key):
        def action(db,state):
            state,_=self._append(db,state,'task_queued',{'reason':reason});return state,{}
        return self._command(project,tid,idempotency_key,{'operation':'queue','reason':reason},action)[0]['task']

    def _new_step(self,state,name,parameters,*,status='running',parent=None,retry_reason=None):
        task=state['task'];spec=specification(task,name);operation=spec['operation'];code=provenance();sid=str(uuid4())
        prior=latest(state,name);point=now()
        result={'schema_version':1,'record_type':'step_run','step_run_id':sid,'task_run_id':task['task_run_id'],
            'step_name':name,'module_name':OPERATIONS[operation][0],'status':status,'attempt_number':prior['attempt_number']+1 if prior else 1,
            'parent_attempt_ref':parent,'started_at':point if status=='running' else None,'completed_at':point if status=='skipped' else None,
            'duration_ms':0 if status=='skipped' else None,'input_refs':[],'input_hashes':{},'output_refs':[],'output_hashes':{},
            'error_code':None,'safe_error_message':None,'warnings':[],'code_revision':code['code_revision'],
            'config_fingerprint':canonical_hash({'task_config':task['config_fingerprint'],'operation':operation,'parameters':parameters}),
            'retry_policy':OPERATIONS[operation][1],'recovery_status':'not_required','operation':operation,'parameters':detached(parameters),
            'execution_kind':'not_executed' if status=='skipped' else 'observed_existing_record' if operation=='records.inspect' else 'executed_operation',
            # The full UUID remains authoritative in every record/marker.
            # Exclusive directory creation rejects a rare compact-name collision.
            # Saving 20 characters leaves room for the frozen Windows Lean driver.
            'output_root':str(Path(task['io_policy']['output_root'])/'steps'/sid.replace('-','')[:16]),'lease':new_lease() if status=='running' else None,
            'completion_marker':None,'code_source_hash':code['source_hash'],'retry_reason':retry_reason}
        StepRun.from_dict(result);return result

    def begin_step(self,project,tid,name,*,parameters,idempotency_key,parent_attempt_ref=None,retry_reason=None,retry_policy=None):
        parameters=normalized_parameters(parameters)
        request={'operation':'begin_step','name':name,'parameters':parameters,'parent':parent_attempt_ref,'retry_reason':retry_reason,'retry_policy':retry_policy}
        def action(db,state):
            prior=latest(state,name)
            policy=OPERATIONS[specification(state['task'],name)['operation']][1]
            if retry_policy is not None:
                v._enum(retry_policy,{'inspect_before_retry','manual_only'},'explicit retry policy')
                if prior is None:raise LedgerError('retry_policy_requires_parent_attempt')
                policy=retry_policy
            if prior:
                if not retry_reason:raise LedgerError('retry_reason_required')
                if prior['retry_policy']=='never_retry':raise LedgerError('retry_not_allowed')
                if policy in {'manual_only','inspect_before_retry'} or prior['retry_policy'] in {'manual_only','inspect_before_retry'}:
                    events=self._events_in(db,tid)
                    if not any(e['event_type']=='human_action' and e['payload']['action']=='acknowledge_retry' and e['payload']['object_ref']==prior['step_run_id'] for e in events):
                        raise LedgerError('retry_requires_side_effect_inspection')
                if policy=='safe_retry' and (prior['parameters']!=parameters or prior['code_source_hash']!=provenance()['source_hash']):
                    raise LedgerError('safe_retry_inputs_or_code_changed')
            step=self._new_step(state,name,parameters,parent=parent_attempt_ref,retry_reason=retry_reason)
            step['retry_policy']=policy
            state,_=self._append(db,state,'step_started',{'step':step},step_id=step['step_run_id'])
            return state,{'step_id':step['step_run_id']}
        state,result,replayed=self._command(project,tid,idempotency_key,request,action)
        return {'step':state['steps'][result['step_id']],'replayed':replayed}

    def heartbeat(self,project,tid,sid,*,idempotency_key):
        def action(db,state):
            step=state['steps'][sid];self._owner(step)
            state,_=self._append(db,state,'heartbeat',{'lease':new_lease(step['lease']['owner'])},step_id=sid);return state,{}
        return self._command(project,tid,idempotency_key,{'operation':'heartbeat','step':sid},action)[0]['steps'][sid]

    def human_action(self,project,tid,*,action,object_ref,object_hash,actor,result,notes,idempotency_key):
        request={'action':action,'object_ref':object_ref,'object_hash':object_hash,'result':result,'notes':notes}
        v._text(actor,'local actor',limit=200);safe_json([actor,request]);v._sha(object_hash,'human object hash')
        who={'kind':'human','identifier':actor,'authentication':'local_assertion'}
        def perform(db,state):
            matched=state['steps'].get(object_ref) or state['artifacts'].get(object_ref)
            step_id=None
            if matched is not None:
                expected=canonical_hash(matched);step_id=matched.get('step_run_id')
            else:
                matched=next((r for r in state['task']['source_observations'] if r['digest']==object_ref),None)
                expected=matched['digest'] if matched else None
                if matched is not None:
                    source_event=next((event for event in reversed(self._events_in(db,tid))
                        if any(observation['digest']==object_ref for observation in event['payload'].get('observations',[]))),None)
                    step_id=source_event['step_run_id'] if source_event else None
            if expected is None or expected!=object_hash:raise LedgerError('human_object_binding_invalid')
            state,_=self._append(db,state,'human_action',request,actor=who,step_id=step_id);return state,{}
        return self._command(project,tid,idempotency_key,{'operation':'human_action','actor':who,**request},perform)[0]['task']

    @staticmethod
    def _events_in(db,tid):return [v.strict_json_loads(r[0]) for r in db.execute('SELECT event_json FROM task_events WHERE task_run_id=? ORDER BY sequence',(tid,))]

    @staticmethod
    def _owner(step):
        if step['lease'] is None or step['lease']['owner']!=owner_identity():raise LedgerError('step_owned_by_another_process')

    def fail_step(self,project,tid,sid,*,code,idempotency_key,duration_ms=None,artifacts=(),observations=()):
        code=LedgerError(code).code
        if artifacts:
            from .artifacts import verify_artifact
            for artifact in artifacts:verify_artifact(self.get(project,tid),artifact)
        if observations:
            from .adapters import RecordInspector
            for observation in observations:RecordInspector().verify(self.get(project,tid),observation)
        def action(db,state):
            step=state['steps'][sid];self._owner(step)
            duration=duration_ms if duration_ms is not None else max(0,int((timestamp(now())-timestamp(step['started_at'])).total_seconds()*1000))
            state,_=self._append(db,state,'step_failed',{'code':code,'duration_ms':duration,'artifacts':list(artifacts),'observations':list(observations)},step_id=sid);return state,{}
        return self._command(project,tid,idempotency_key,{'operation':'fail_step','step':sid,'code':code,'artifacts':list(artifacts),'observations':list(observations)},action)[0]['steps'][sid]

    def attach_inputs(self,project,tid,sid,artifacts):
        from .artifacts import verify_artifact
        task=self.get(project,tid)
        for artifact in artifacts:verify_artifact(task,artifact)
        def action(db,state):
            self._owner(state['steps'][sid]);state,_=self._append(db,state,'step_inputs',{'artifacts':artifacts},step_id=sid)
            return state,{}
        return self._command(project,tid,sid+':inputs',{'operation':'attach_inputs','step':sid,'artifacts':artifacts},action)[0]

    def _complete_step(self,project,tid,sid,*,artifacts,observations,warnings,duration_ms,marker,
                       status='completed',recovered=False):
        from .artifacts import verify_artifact,read_bytes
        from .adapters import RecordInspector
        task=self.get(project,tid)
        for artifact in artifacts:verify_artifact(task,artifact)
        inspector=RecordInspector()
        for observation in observations:inspector.verify(task,observation)
        if marker is not None:
            import hashlib
            if hashlib.sha256(read_bytes(task,marker['path'])[1]).hexdigest()!=marker['sha256']:raise LedgerError('completion_marker_changed')
            from .recovery import validate_completion
            step=next(s for s in self.steps(project,tid) if s['step_run_id']==sid)
            body=validate_completion(task,step,marker)
            if body['observations']!=observations or body['status']!=status or body['duration_ms']!=duration_ms:
                raise LedgerError('completion_payload_differs_from_marker')
            expected_ids={a['artifact_id'] for a in body['output_artifacts']}
            if len(artifacts)!=len(expected_ids)+1 or {a['artifact_id'] for a in artifacts if a['path']!=marker['path']}!=expected_ids:
                raise LedgerError('completion_artifact_set_invalid')
        payload={'artifacts':artifacts,'observations':observations,'warnings':warnings,'duration_ms':duration_ms,
                 'marker':marker,'recovered':recovered,'status':status}
        def action(db,state):
            step=state['steps'][sid]
            if not recovered:self._owner(step)
            else:
                from .recovery import inspect_owner
                if inspect_owner(step)['status']!='confirmed_interrupted':raise LedgerError('owner_not_confirmed_interrupted')
            for aid in step['input_refs']:verify_artifact(state['task'],state['artifacts'][aid])
            state,_=self._append(db,state,'step_completed',payload,step_id=sid);return state,{}
        return self._command(project,tid,sid+':complete',{'operation':'complete_step','step':sid,**payload},action)[0]

    def skip_step(self,project,tid,name,*,reason,idempotency_key):
        def action(db,state):
            step=self._new_step(state,name,{},status='skipped')
            state,_=self._append(db,state,'step_skipped',{'step':step,'reason':reason},step_id=step['step_run_id'])
            return state,{'step_id':step['step_run_id']}
        state,result,_=self._command(project,tid,idempotency_key,{'operation':'skip','name':name,'reason':reason},action)
        return state['steps'][result['step_id']]

    def verify(self,project,tid,*,check_sources=True,check_reports=True):
        try:
            with self._connect() as db:
                if db.execute('PRAGMA quick_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchall():raise LedgerError('sqlite_integrity_invalid')
                state=self._state(db,project,tid,replay=True)
            if check_sources and (state['artifacts'] or state['task']['source_observations']):
                from .artifacts import verify_artifact
                from .adapters import RecordInspector
                for artifact in state['artifacts'].values():verify_artifact(state['task'],artifact)
                inspector=RecordInspector()
                for observation in state['task']['source_observations']:inspector.verify(state['task'],observation)
            if check_sources:
                from .recovery import validate_completion
                for step in state['steps'].values():
                    if step['status']=='completed':
                        if step['completion_marker']:validate_completion(state['task'],step,step['completion_marker'])
                        elif step['operation'] not in {'task.create','task.finalize'}:raise LedgerError('completed_step_has_no_completion_protocol')
            if state['task']['execution_status'] in TERMINAL:
                if state['task']['archive_status']!='published' or not state['task']['report_refs']:raise LedgerError('terminal_task_has_no_published_archive')
                from .recovery import Recovery
                if Recovery(self).inspect(project,tid)['orphan_files']:raise LedgerError('terminal_archive_has_unregistered_files')
            if check_reports:
                from .report import verify_report
                for ref in state['task']['report_refs']:
                    if not verify_report(self,project,tid,ref['path'],check_ledger=False)['valid']:raise LedgerError('published_report_integrity_failed')
            return {'valid':True,'task_run_id':tid,'event_count':state['task']['last_event_seq'],'last_event_sha256':state['task']['last_event_sha256'],
                'sqlite_integrity':'ok','projection_matches_replay':True,'source_checks':'performed' if check_sources else 'not_requested',
                'formal_verification':state['task']['formal_verification'] if check_sources else False}
        except (ValueError,OSError,KeyError,TypeError,sqlite3.Error):
            return {'valid':False,'task_run_id':tid,'error_code':'ledger_or_source_integrity_failed','formal_verification':False}
