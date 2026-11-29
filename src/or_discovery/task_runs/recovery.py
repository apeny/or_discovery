"""Confirm dead owners, reconcile bounded outputs, never rerun a proof dispatch."""
import hashlib
from pathlib import Path
from uuid import uuid4

from .models import LedgerError,TERMINAL,canonical_hash,provenance,safe_path
from .steps import process_state,host_identity
from .artifacts import (read_json,read_bytes,verify_artifact,capture_artifact,tree_files,
                        owned_path,write_new)
from .adapters import RecordInspector
from ..conjectures import validation as v

COMPLETION_KEYS={'schema_version','record_type','project_id','task_run_id','step_run_id','operation',
    'config_fingerprint','input_hashes','result_file','output_artifacts','observations','warnings','duration_ms','status'}


def inspect_owner(step):
    if step['status']!='running':return {'status':'not_running','reason':'step_has_terminal_or_waiting_record'}
    owner=step['lease']['owner']
    if owner['host_id']!=host_identity():return {'status':'manual_required','reason':'owner_is_on_another_host'}
    actual=process_state(owner['pid'])
    if actual['status']=='dead':return {'status':'confirmed_interrupted','reason':'owner_process_not_running'}
    if actual['status']=='unknown':return {'status':'manual_required','reason':'process_identity_cannot_be_checked'}
    if actual['creation_token']!='unknown' and owner['creation_token']!='unknown' and actual['creation_token']!=owner['creation_token']:
        return {'status':'confirmed_interrupted','reason':'pid_reused_by_different_process'}
    if actual['creation_token']=='unknown' or owner['creation_token']=='unknown':return {'status':'manual_required','reason':'creation_identity_unavailable'}
    return {'status':'active','reason':'matching_process_is_alive_even_if_lease_expired'}


def validate_completion(task,step,marker):
    path=owned_path(task,marker['path']);raw=read_bytes(task,path)[1]
    if path.parent!=Path(step['output_root']).resolve() or hashlib.sha256(raw).hexdigest()!=marker['sha256']:
        raise LedgerError('completion_marker_binding_invalid')
    data=read_json(task,path)[0];v._obj(data,COMPLETION_KEYS,'completion marker')
    v._literal(data['schema_version'],1,'schema');v._literal(data['record_type'],'task_step_completion','record type')
    for key,expected in [('project_id',task['project_id']),('task_run_id',task['task_run_id']),('step_run_id',step['step_run_id']),
                         ('operation',step['operation']),('config_fingerprint',step['config_fingerprint']),('input_hashes',step['input_hashes'])]:
        if data[key]!=expected:raise LedgerError('completion_input_or_operation_mismatch')
    v._enum(data['status'],{'completed','blocked','waiting_for_human'},'completion status')
    if data['duration_ms'] is not None:v._integer(data['duration_ms'],'duration')
    identities=set();paths=set()
    for artifact in data['output_artifacts']:
        if artifact['step_run_id']!=step['step_run_id']:raise LedgerError('completion_output_step_mismatch')
        owned_path(task,artifact['path']);verify_artifact(task,artifact)
        if artifact['artifact_id'] in identities or artifact['path'] in paths:raise LedgerError('duplicate_completion_output')
        identities.add(artifact['artifact_id']);paths.add(artifact['path'])
    result=data['result_file'];result_path=owned_path(task,result['path'])
    if result_path.parent!=path.parent or result['path'] not in paths or hashlib.sha256(read_bytes(task,result_path)[1]).hexdigest()!=result['sha256']:
        raise LedgerError('completion_result_file_invalid')
    for artifact in task['input_artifacts']:
        if artifact['artifact_id'] in step['input_refs']:verify_artifact(task,artifact)
    inspector=RecordInspector()
    for observation in data['observations']:inspector.verify(task,observation)
    operation=step['operation'];output_base=Path(step['output_root'])/'module-output'
    if operation in {'proof.dispatch','dossier.export','conjecture.generate','experiment.run','property.detect','evidence.collect','patterns.mine'}:
        expected={'proof.dispatch':'proof_job','dossier.export':'dossier','conjecture.generate':'generation_registry',
            'experiment.run':'experiment','property.detect':'property_report','evidence.collect':'evidence_bundle','patterns.mine':'pattern'}[operation]
        products=[o for o in data['observations'] if o['kind']==expected and
                  Path(o['spec'].get('path','')).is_relative_to(output_base)]
        if not products and data['status']=='completed':raise LedgerError('completion_requires_bound_service_output')
        if operation=='proof.dispatch':
            if len(products)!=1:raise LedgerError('one_dispatch_job_required')
            request=read_json(task,Path(products[0]['spec']['path'])/'request.json')[0]
            if Path(request['package_path']).resolve()!=Path(step['parameters']['package_path']).resolve() or request['backend']!=step['parameters']['backend']:
                raise LedgerError('recovered_job_does_not_match_dispatch')
    if operation=='proof.receive':
        receipts=[o for o in data['observations'] if o['kind']=='proof_receipt']
        expected=Path(step['parameters']['job_path'])/'response/response.json'
        if len(receipts)!=1 or Path(receipts[0]['spec']['path']).resolve()!=expected.resolve():raise LedgerError('receipt_binding_required')
    if operation=='proof.collect' and data['status']=='completed':
        collections=[o for o in data['observations'] if o['kind']=='proof_collection']
        job=Path(step['parameters']['job_path']).resolve()
        if len(collections)!=1 or not Path(collections[0]['spec']['path']).resolve().is_relative_to(job/'collections'):
            raise LedgerError('collection_binding_required')
        if collections[0]['facts']['source_status']!='proof_kernel_verified':raise LedgerError('kernel_success_cannot_come_from_marker')
    return data


class Recovery:
    def __init__(self,ledger):self.ledger=ledger

    def inspect(self,project,tid):
        task=self.ledger.get(project,tid);steps=self.ledger.steps(project,tid);artifacts=self.ledger.artifacts(project,tid)
        registered={a['path'] for a in artifacts};orphans=[];interrupted=[];manual=[];active=[];safe=[];completed=[]
        for step in steps:
            owner=inspect_owner(step)
            if owner['status']=='confirmed_interrupted':interrupted.append(step['step_run_id'])
            elif owner['status']=='manual_required':manual.append({'step_run_id':step['step_run_id'],'reason':owner['reason']})
            elif owner['status']=='active':active.append(step['step_run_id'])
            if step['status']=='completed':completed.append(step['step_run_id'])
            if step['retry_policy']=='safe_retry' and (step['status'] in {'failed','interrupted'} or owner['status']=='confirmed_interrupted'):
                same_code=step['code_source_hash']==provenance()['source_hash'];valid_inputs=True
                for artifact in artifacts:
                    if artifact['artifact_id'] in step['input_refs']:
                        try:verify_artifact(task,artifact)
                        except (ValueError,OSError):valid_inputs=False
                if same_code and valid_inputs:safe.append(step['step_run_id'])
                else:manual.append({'step_run_id':step['step_run_id'],'reason':'inputs_or_code_changed'})
            if Path(step['output_root']).exists():
                for file in tree_files(task,step['output_root']):
                    if str(file) not in registered:
                        raw=read_bytes(task,file)[1]
                        orphans.append({'step_run_id':step['step_run_id'],'path':str(file),'sha256':hashlib.sha256(raw).hexdigest(),
                            'size_bytes':len(raw),'interpretation':'Found in a reserved output directory; not execution completion evidence.'})
        return {'schema_version':1,'task_run_id':tid,'project_id':project,'execution_status':task['execution_status'],
            'completed_steps':completed,'interrupted_steps':interrupted,'running_steps':active,'manual_steps':manual,
            'unstarted_steps':[s['step_name'] for s in task['workflow_profile']['steps'] if not any(x['step_name']==s['step_name'] for x in steps)],
            'persisted_outputs':task['output_artifacts'],'orphan_files':orphans,'safe_retry_steps':safe,
            'retry_interpretation':'Explicit retries only; this inspection never re-executes a service.',
            'changes':[]}

    def _interrupt(self,project,tid,sid):
        def action(db,state):
            step=state['steps'][sid];status=inspect_owner(step)
            if status['status']!='confirmed_interrupted':raise LedgerError('owner_not_confirmed_interrupted')
            state,_=self.ledger._append(db,state,'step_interrupted',{'reason':status['reason'],'duration_ms':None},step_id=sid)
            return state,{}
        return self.ledger._command(project,tid,sid+':interrupted',{'operation':'confirm_interruption','step':sid},action)[0]

    def _record_orphans(self,project,tid,sid):
        task=self.ledger.get(project,tid);plan=self.inspect(project,tid)
        found=[f for f in plan['orphan_files'] if f['step_run_id']==sid]
        if not found:return
        artifacts=[capture_artifact(task,sid,f['path'],'orphan_partial_output',source_refs=[
            {'kind':'task_orphan_observation','reserved_step_run_id':sid,'interpretation':'Hash only; not completion evidence.'}]) for f in found]
        def action(db,state):
            state,_=self.ledger._append(db,state,'orphans_recorded',{'artifacts':artifacts},step_id=sid);return state,{}
        self.ledger._command(project,tid,sid+':orphans:'+canonical_hash([f['sha256'] for f in found]),
            {'operation':'record_orphans','step':sid,'artifacts':artifacts},action)

    def _complete_marker(self,project,tid,step,marker):
        task=self.ledger.get(project,tid);body=validate_completion(task,step,marker)
        artifacts=list(body['output_artifacts']);artifacts.append(capture_artifact(task,step['step_run_id'],marker['path'],'step_completion_marker'))
        self.ledger._complete_step(project,tid,step['step_run_id'],artifacts=artifacts,observations=body['observations'],
            warnings=body['warnings'],duration_ms=body['duration_ms'],marker=marker,status=body['status'],recovered=True)

    def _dispatch_marker(self,project,tid,step):
        task=self.ledger.get(project,tid);root=Path(step['output_root']);base=root/'module-output'
        requests=list(base.glob('*/request.json')) if base.is_dir() else []
        if len(requests)>1:raise LedgerError('ambiguous_dispatch_jobs_require_manual_inspection')
        if not requests:
            if base.exists() and any(base.iterdir()):raise LedgerError('unpublished_dispatch_side_effects_require_manual_inspection')
            return None
        request=read_json(task,requests[0])[0]
        if request.get('backend')!=step['parameters']['backend'] or Path(request.get('package_path','')).resolve()!=Path(step['parameters']['package_path']).resolve():
            raise LedgerError('dispatch_recovery_binding_invalid')
        observation=RecordInspector().inspect(task,{'kind':'proof_job','path':str(requests[0].parent)})
        known=[requests[0],requests[0].parent/'READY',*[requests[0].parent/name for name in request['file_hashes']]]
        token=str(uuid4());result_path=write_new(task,root/('recovered-result-'+token+'.json'),
            {'job_id':request['job_id'],'job_path':str(requests[0].parent),'request_hash':request['content_hash'],
             'status':'waiting_for_proof','recovered_existing_job':True,'native_agent_executed':False,'formal_verification':False})
        known.append(result_path)
        artifacts=[capture_artifact(task,step['step_run_id'],p,'recovered_service_output') for p in known]
        marker=write_new(task,root/('RECOVERY-COMPLETE-'+token+'.json'),{'schema_version':1,'record_type':'task_step_completion',
            'project_id':project,'task_run_id':tid,'step_run_id':step['step_run_id'],'operation':step['operation'],
            'config_fingerprint':step['config_fingerprint'],'input_hashes':step['input_hashes'],
            'result_file':{'path':str(result_path),'sha256':hashlib.sha256(result_path.read_bytes()).hexdigest()},
            'output_artifacts':artifacts,'observations':[observation],
            'warnings':['existing_job_reused_no_dispatch_executed','duration_unknown_after_interruption',
                        'recovery_completion_time_is_confirmation_time'], 'duration_ms':None,'status':'completed'})
        return {'path':str(marker),'sha256':hashlib.sha256(marker.read_bytes()).hexdigest()}

    def resume(self,project,tid,*,apply=False):
        plan=self.inspect(project,tid)
        if not apply or plan['execution_status'] in TERMINAL:return plan
        changes=[];manual=list(plan['manual_steps'])
        for sid in plan['interrupted_steps']:
            step=next(s for s in self.ledger.steps(project,tid) if s['step_run_id']==sid)
            if step['code_source_hash']!=provenance()['source_hash']:
                manual.append({'step_run_id':sid,'reason':'wrapper_source_changed_since_start'});continue
            root=Path(step['output_root']);markers=[p for p in [root/'COMPLETE.json',*root.glob('RECOVERY-COMPLETE-*.json')] if p.is_file()]
            try:
                if len(markers)>1:raise LedgerError('ambiguous_completion_markers')
                marker={'path':str(markers[0]),'sha256':hashlib.sha256(read_bytes(self.ledger.get(project,tid),markers[0])[1]).hexdigest()} if markers else None
                if marker is None and step['operation']=='proof.dispatch':marker=self._dispatch_marker(project,tid,step)
                if marker:
                    self._complete_marker(project,tid,step,marker);changes.append({'step_run_id':sid,'action':'reconciled_completed_output'})
                else:
                    self._interrupt(project,tid,sid);self._record_orphans(project,tid,sid)
                    changes.append({'step_run_id':sid,'action':'confirmed_interrupted_without_success'})
            except (ValueError,OSError,KeyError,TypeError):manual.append({'step_run_id':sid,'reason':'completion_or_side_effects_require_manual_inspection'})
        result=self.inspect(project,tid);result['changes']=changes;result['manual_steps'].extend(manual)
        return result
