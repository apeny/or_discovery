"""Reproducible as-of views and a file/SQLite final-publication protocol."""
import hashlib
import json
from pathlib import Path
from time import perf_counter_ns

from .models import LedgerError,TERMINAL,canonical,canonical_hash,safe_json,safe_path,now
from .events import reduce_event,latest
from .artifacts import capture_artifact,tree_files,write_new,read_bytes
from ..conjectures import validation as v

FILES={'task-report.json','task-report.md','events.jsonl','artifacts.json','task-manifest.json'}
MANIFEST_KEYS={'schema_version','record_type','project_id','task_run_id','ledger_path','view_kind','producer_step_run_id',
    'as_of_event_seq','as_of_event_sha256','publication_required','expected_publication_sequence','file_hashes',
    'code_revision','config_fingerprint','environment_fingerprint','hash_scope'}


def json_bytes(value):return (json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')


def block(value):
    text=json_bytes(value).decode('utf-8');width=max([3,*[len(x)+1 for x in __import__('re').findall(r'`{3,}',text)]])
    fence='`'*width;return fence+'json\n'+text+fence+'\n'


def markdown(report):
    task=report['task'];rows=[]
    def text(value):return str(value).replace('|','\\|').replace('\r',' ').replace('\n',' ')
    for step in report['steps']:
        rows.append('| '+' | '.join(text(step[key]) for key in ('step_name','attempt_number','execution_kind','status','started_at','completed_at','duration_ms'))+' |')
    return ('# OR-Discovery Task Report\n\n'+
        block({'task_run_id':task['task_run_id'],'project_id':task['project_id'],'task_title':task['task_title'],
            'research_question':task['research_question'],'as_of_event_seq':report['as_of_event_seq'],'fixture_only':task['fixture_only']})+
        '\n## Three independent state axes\n\n'+block(report['status_axes'])+
        '\nExecution completion is not mathematical truth. Existing source authorities remain unchanged. '+
        'Numerical observations and no-counterexample results are not proofs. Fixture kernel results never verify real research.\n\n'+
        '## Steps and attempts\n\n| Stage | Attempt | Execution kind | Status | Started | Completed/confirmed | Duration ms |\n'+
        '| --- | --- | --- | --- | --- | --- | --- |\n'+'\n'.join(rows)+
        '\n\nUnknown timestamps/durations are null. Recovered completion time is confirmation time; original runtime may be unknown. '+
        'observed_existing_record means a saved result was read, not that the historical mathematical computation ran again.\n\n'+
        '## Inputs and outputs\n\nSee [artifacts.json](artifacts.json) for full paths, hashes, sizes, producing steps and source references.\n\n'+
        '## Source observations and unresolved questions\n\n'+block({'source_observations':task['source_observations'],
            'unresolved_issues':task['unresolved_issues'],'step_warnings':[{ 'step_run_id':s['step_run_id'],'warnings':s['warnings'],
                'error_code':s['error_code'],'safe_error_message':s['safe_error_message']} for s in report['steps'] if s['warnings'] or s['error_code']]})+
        '\n## Human actions, failures, retries and provenance\n\n'+block({'human_actions':report['human_actions'],
            'code_provenance':task['code_provenance'],'config_fingerprint':task['config_fingerprint'],
            'environment_fingerprint':task['environment_fingerprint'],'pre_archive_verification':report['pre_archive_verification']})+
        '\n[Machine report](task-report.json) · [Event prefix](events.jsonl) · [Manifest](task-manifest.json)\n\n'+
        'This report is an as-of view. A final archive is valid only when the ledger contains the matching subsequent '+
        'report_published event. Hashes detect integrity changes; they are not signatures.\n')


def payloads(state,events,precheck):
    task=state['task'];steps=[state['steps'][sid] for sid in task['step_run_refs']]
    artifacts=[state['artifacts'][key] for key in sorted(state['artifacts'])]
    report={'schema_version':1,'record_type':'task_report','as_of_event_seq':task['last_event_seq'],
        'task':task,'steps':steps,'artifacts':artifacts,
        'status_axes':{key:task[key] for key in ('execution_status','research_status','formal_status','formal_verification')},
        'human_actions':[event for event in events if event['event_type']=='human_action'],
        'pre_archive_verification':precheck}
    files={'task-report.json':json_bytes(report),'task-report.md':markdown(report).encode('utf-8'),
        'events.jsonl':''.join(canonical(event)+'\n' for event in events).encode('utf-8'),
        'artifacts.json':json_bytes({'schema_version':1,'task_run_id':task['task_run_id'],'as_of_event_seq':task['last_event_seq'],'artifacts':artifacts})}
    return report,files


def write_bundle(ledger_path,state,events,root,*,producer_step_run_id,view_kind,precheck):
    root=safe_path(root);root.mkdir(parents=True,exist_ok=False)
    report,files=payloads(state,events,precheck);task=state['task']
    manifest={'schema_version':1,'record_type':'task_report_manifest','project_id':task['project_id'],'task_run_id':task['task_run_id'],
        'ledger_path':str(ledger_path),'view_kind':view_kind,'producer_step_run_id':producer_step_run_id,
        'as_of_event_seq':task['last_event_seq'],'as_of_event_sha256':task['last_event_sha256'],
        'publication_required':view_kind=='final','expected_publication_sequence':task['last_event_seq']+1 if view_kind=='final' else None,
        'file_hashes':{name:hashlib.sha256(raw).hexdigest() for name,raw in files.items()},
        'code_revision':task['code_revision'],'config_fingerprint':task['config_fingerprint'],
        'environment_fingerprint':task['environment_fingerprint'],
        'hash_scope':'Four report payloads; the manifest hash is bound by the subsequent ledger publication event.'}
    files['task-manifest.json']=json_bytes(manifest)
    if sum(map(len,files.values()))>128*1024*1024:raise LedgerError('report_size_limit')
    for name,raw in files.items():
        from .artifacts import screen
        screen(raw)
        with (root/name).open('xb') as stream:stream.write(raw)
    return {'path':str(root),'manifest_path':str(root/'task-manifest.json'),
        'manifest_sha256':hashlib.sha256(files['task-manifest.json']).hexdigest(),
        'as_of_event_seq':task['last_event_seq'],'as_of_event_sha256':task['last_event_sha256'],
        'producer_step_run_id':producer_step_run_id,'view_kind':view_kind,'file_count':len(files)}


class TaskReporter:
    def __init__(self,ledger):self.ledger=ledger

    def export_view(self,project,tid,output_root):
        state=self.ledger.replay(project,tid);events=self.ledger.events(project,tid)
        root=safe_path(output_root)
        # A view may be exported elsewhere, but never over/inside an original input.
        for artifact in state['task']['input_artifacts']:
            source=Path(artifact['path'])
            if root==source or source.is_relative_to(root):raise LedgerError('report_input_output_overlap')
        return write_bundle(self.ledger.path,state,events,root,producer_step_run_id=None,
            view_kind='interim' if state['task']['execution_status'] not in TERMINAL else 'archived_task_snapshot',
            precheck=self.ledger.verify(project,tid,check_reports=False))

    def finalize(self,project,tid,*,idempotency_key,outcome='auto',issues=()):
        from .recovery import Recovery
        v._enum(outcome,{'auto','failed','cancelled'},'final outcome');safe_json(list(issues))
        task=self.ledger.get(project,tid);parameters={'outcome':outcome,'issues':list(issues)}
        if task['execution_status'] not in TERMINAL:
            state=self.ledger.replay(project,tid)
            if any(step['status']=='running' for step in state['steps'].values()):
                raise LedgerError('active_steps_prevent_finalization')
            if outcome=='auto':
                for spec in task['workflow_profile']['steps']:
                    if spec['step_name']=='finalization':continue
                    current=latest(state,spec['step_name'])
                    if spec['requirement']=='required' and (current is None or current['status']!='completed'):
                        raise LedgerError('required_steps_not_complete')
                    if current and current['status'] not in {'completed','skipped'}:raise LedgerError('unresolved_step_prevents_completion')
                if Recovery(self.ledger).inspect(project,tid)['orphan_files']:raise LedgerError('unregistered_outputs_need_inspection')
            for spec in task['workflow_profile']['steps']:
                if spec['requirement']=='optional' and latest(state,spec['step_name']) is None:
                    self.ledger.skip_step(project,tid,spec['step_name'],reason='Optional operation was not selected before explicit task finalization.',
                        idempotency_key=idempotency_key+':skip:'+spec['step_name'])
        started=self.ledger.begin_step(project,tid,'finalization',parameters=parameters,idempotency_key=idempotency_key)
        step=started['step'];sid=step['step_run_id']
        if started['replayed']:
            task=self.ledger.get(project,tid)
            ref=next((r for r in task['report_refs'] if r['producer_step_run_id']==sid),None)
            if ref:return {'task':task,**ref,'replayed':True}
            raise LedgerError('finalization_incomplete_inspect_before_retry')
        task=self.ledger.get(project,tid);root=Path(step['output_root']);root.mkdir(parents=True,exist_ok=False)
        clock=perf_counter_ns();precheck=self.ledger.verify(project,tid,check_reports=False)
        if outcome=='auto' and not precheck['valid']:
            self.ledger.fail_step(project,tid,sid,code='source_integrity_prevents_completion',idempotency_key=sid+':failure')
            raise LedgerError('source_integrity_prevents_completion')
        try:
            with self.ledger._connect(True) as db:
                state=self.ledger._state(db,project,tid,replay=True);self.ledger._owner(state['steps'][sid])
                warnings=[]
                if not precheck['valid']:
                    state,_=self.ledger._append(db,state,'source_integrity_failed',{'issues':[{'code':'pre_archive_source_integrity_failed'}]})
                    warnings.append('source_integrity_failed_task_cannot_be_successful')
                state,_=self.ledger._append(db,state,'step_completed',{'artifacts':[],'observations':[],
                    'warnings':warnings,'duration_ms':max(0,(perf_counter_ns()-clock)//1000000),'marker':None,'recovered':False,'status':'completed'},step_id=sid)
                has_warnings=bool(state['task']['unresolved_issues']) or any(s['warnings'] or s['status']=='skipped' for s in state['steps'].values())
                status=('completed_with_warnings' if has_warnings else 'completed') if outcome=='auto' else outcome
                state,_=self.ledger._append(db,state,'task_finished',{'status':status,'issues':[{'code':'operator_note','detail':item} for item in issues]})
                events=self.ledger._events_in(db,tid)
                ref=write_bundle(self.ledger.path,state,events,root/'report',producer_step_run_id=sid,view_kind='final',precheck=precheck)
                artifacts=[capture_artifact(state['task'],sid,Path(ref['path'])/name,'task_report_view') for name in sorted(FILES)]
                state,_=self.ledger._append(db,state,'report_published',{'artifacts':artifacts,'report_ref':ref},step_id=sid)
                self.ledger._save_projection(db,state)
                db.execute('INSERT INTO commands VALUES(?,?,?,?)',(tid,sid+':publication',canonical_hash(ref),canonical(ref)))
            return {'task':state['task'],**ref,'replayed':False}
        except Exception:
            files=tree_files(task,root)
            artifacts=[capture_artifact(task,sid,path,'unpublished_report_output') for path in files]
            self.ledger.fail_step(project,tid,sid,code='report_publication_failed',idempotency_key=sid+':failure',artifacts=artifacts)
            raise


def verify_report(ledger,project,tid,path,*,check_ledger=True):
    try:
        root=safe_path(path)
        if {p.name for p in root.iterdir()}!=FILES:raise LedgerError('report_file_set_invalid')
        from ..conjectures.paths import SourcePolicy
        policy=SourcePolicy([str(root)],[str(root)],None)
        manifest_raw=policy.read(str(root/'task-manifest.json'));manifest=v.strict_json_loads(manifest_raw)
        v._obj(manifest,MANIFEST_KEYS,'report manifest');v._literal(manifest['schema_version'],1,'schema version')
        v._literal(manifest['record_type'],'task_report_manifest','record type')
        v._enum(manifest['view_kind'],{'final','interim','archived_task_snapshot'},'report view kind')
        v._literal(manifest['publication_required'],manifest['view_kind']=='final','publication requirement')
        v._literal(manifest['expected_publication_sequence'],manifest['as_of_event_seq']+1 if manifest['view_kind']=='final' else None,'publication sequence')
        if manifest['project_id']!=project or manifest['task_run_id']!=tid or Path(manifest['ledger_path']).resolve()!=ledger.path:
            raise LedgerError('report_task_or_ledger_mismatch')
        if set(manifest['file_hashes'])!=FILES-{'task-manifest.json'}:raise LedgerError('report_hash_map_invalid')
        raw={name:policy.read(str(root/name)) for name in manifest['file_hashes']}
        for name,digest in manifest['file_hashes'].items():
            if hashlib.sha256(raw[name]).hexdigest()!=digest:raise LedgerError('report_file_hash_invalid')
        events=[v.strict_json_loads(line) for line in raw['events.jsonl'].decode('utf-8').splitlines()];state=None
        for event in events:state=reduce_event(state,event)
        if state is None or state['task']['task_run_id']!=tid or state['task']['project_id']!=project:raise LedgerError('report_event_scope_invalid')
        task=state['task']
        if task['last_event_seq']!=manifest['as_of_event_seq'] or task['last_event_sha256']!=manifest['as_of_event_sha256']:
            raise LedgerError('report_event_head_invalid')
        report=v.strict_json_loads(raw['task-report.json'])
        _,expected=payloads(state,events,report['pre_archive_verification'])
        if any(expected[name]!=raw[name] for name in raw):raise LedgerError('report_view_differs_from_events')
        with ledger._connect() as db:
            ledger._row(db,project,tid)
            row=db.execute('SELECT event_sha256 FROM task_events WHERE task_run_id=? AND sequence=?',(tid,manifest['as_of_event_seq'])).fetchone()
            if row is None or row[0]!=manifest['as_of_event_sha256']:raise LedgerError('report_prefix_not_in_ledger')
            if manifest['publication_required']:
                row=db.execute('SELECT event_json FROM task_events WHERE task_run_id=? AND sequence=?',(tid,manifest['expected_publication_sequence'])).fetchone()
                if row is None:raise LedgerError('report_publication_missing')
                publication=v.strict_json_loads(row[0]);ref=publication['payload'].get('report_ref')
                if publication['event_type']!='report_published' or publication['step_run_id']!=manifest['producer_step_run_id'] or ref is None or Path(ref['path']).resolve()!=root or ref['manifest_sha256']!=hashlib.sha256(manifest_raw).hexdigest():
                    raise LedgerError('report_publication_binding_invalid')
        if check_ledger and not ledger.verify(project,tid,check_reports=False)['valid']:raise LedgerError('current_ledger_or_sources_invalid')
        return {'valid':True,'path':str(root),'view_kind':manifest['view_kind'],'as_of_event_seq':manifest['as_of_event_seq'],
            'publication_checked':manifest['publication_required'],'formal_verification':task['formal_verification'] if check_ledger else False}
    except (ValueError,OSError,KeyError,TypeError,UnicodeError):
        return {'valid':False,'path':str(path),'error_code':'report_or_source_verification_failed','formal_verification':False}
