"""Pure event replay. Only the ledger appends; no event executes a command."""
from .models import (TaskRun,StepRun,ArtifactRef,TaskEvent,LedgerError,TERMINAL,detached,
                     validate_profile,canonical_hash,RESEARCH,FORMAL)
from ..conjectures import validation as v

EVENT_PAYLOADS={
 'task_created':{'task'},'task_queued':{'reason'},'step_started':{'step'},'step_skipped':{'step','reason'},
 'step_inputs':{'artifacts'},'step_failed':{'code','duration_ms','artifacts','observations'},
 'step_completed':{'artifacts','observations','warnings','duration_ms','marker','recovered','status'},
 'heartbeat':{'lease'},'step_interrupted':{'reason','duration_ms'},'task_resumed':{'reason'},
 'orphans_recorded':{'artifacts'},
 'human_action':{'action','object_ref','object_hash','result','notes'},
 'source_integrity_failed':{'issues'},
 'task_finished':{'status','issues'},'report_published':{'artifacts','report_ref'},
}


def latest(state,name):
    return next((state['steps'][sid] for sid in reversed(state['task']['step_run_refs'])
                 if state['steps'][sid]['step_name']==name),None)


def specification(task,name):
    try:return next(s for s in task['workflow_profile']['steps'] if s['step_name']==name)
    except StopIteration:raise LedgerError('stage_not_in_profile') from None


def add_artifacts(state,artifacts,step,direction):
    task=state['task']
    for artifact in artifacts:
        ArtifactRef.from_dict(artifact)
        if artifact['task_run_id']!=task['task_run_id'] or artifact['step_run_id']!=step['step_run_id']:
            raise LedgerError('artifact_task_step_binding_invalid')
        if artifact['fixture_only']!=task['fixture_only']:raise LedgerError('artifact_fixture_scope_invalid')
        aid=artifact['artifact_id']
        if aid in state['artifacts']:raise LedgerError('artifact_identity_collision')
        state['artifacts'][aid]=detached(artifact)
        step[direction+'_refs'].append(aid);step[direction+'_hashes'][aid]=artifact['sha256']
        task['input_artifacts' if direction=='input' else 'output_artifacts'].append(detached(artifact))


def observe(state,observation):
    task=state['task']
    if observation['project_id']!=task['project_id']:raise LedgerError('cross_project_reference_rejected')
    if observation['fixture_only'] and not task['fixture_only']:raise LedgerError('fixture_reference_in_real_task')
    digest=canonical_hash(observation)
    if any(canonical_hash(old)==digest for old in task['source_observations']):return
    task['source_observations'].append(detached(observation))
    facts=observation['facts']
    if facts.get('candidate_ref') is not None:
        if observation not in task['candidate_refs']:task['candidate_refs'].append(detached(observation))
    if facts.get('job_id') is not None:
        if observation not in task['proof_job_refs']:task['proof_job_refs'].append(detached(observation))
    if facts.get('dossier_hash') is not None:
        if observation not in task['dossier_refs']:task['dossier_refs'].append(detached(observation))
    for issue in facts.get('issues',[]):
        detail={'source_digest':observation['digest'],'issue':issue}
        if detail not in task['unresolved_issues']:task['unresolved_issues'].append(detail)
    # These are source observations, never candidate state transitions.
    ranking=['not_started','evidence_collected','numerical_analysis_completed','conjecture_generated',
        'schema_validated','critic_reviewed','finite_counterexample_tested','waiting_for_human_review',
        'insufficient_evidence','numerical_conflict','critic_blocked','readiness_blocked','proof_handoff_allowed']
    research=facts.get('research_status')
    if research is not None:
        v._enum(research,RESEARCH,'observed research status')
        if ranking.index(research)>ranking.index(task['research_status']):task['research_status']=research
    formal=facts.get('formal_status')
    if formal is not None:
        v._enum(formal,FORMAL,'observed formal status')
        if formal=='kernel_verified':
            if observation['kind']!='proof_collection' or observation['fixture_only'] or facts.get('trusted_attestation_scope')!='approved_research_candidate':
                formal='proof_received'
        task['formal_status']=formal
    if task['formal_status']=='kernel_verified':
        proof_jobs={o['facts'].get('job_id') for o in task['source_observations'] if o['facts'].get('job_id')}
        verified_jobs={o['facts'].get('job_id') for o in task['source_observations'] if o['kind']=='proof_collection' and
            o['facts'].get('trusted_attestation_scope')=='approved_research_candidate' and o['facts'].get('source_status')=='proof_kernel_verified'}
        targets={canonical_hash(o['facts']['candidate_ref']) for o in task['source_observations'] if o['facts'].get('job_id') and o['facts'].get('candidate_ref')}
        if not proof_jobs or proof_jobs-verified_jobs or len(targets)!=1:
            task['formal_status']='unsupported'
            issue={'issue':'multiple_or_unverified_proof_targets_cannot_be_collapsed_to_one_verified_task'}
            if issue not in task['unresolved_issues']:task['unresolved_issues'].append(issue)
    task['formal_verification']=task['formal_status']=='kernel_verified' and not task['fixture_only']


def reduce_event(state,event):
    TaskEvent.from_dict(event); kind=event['event_type']; p=event['payload']
    if kind not in EVENT_PAYLOADS:raise LedgerError('unknown_event_type')
    v._obj(p,EVENT_PAYLOADS[kind],'event payload')
    state=detached(state) if state is not None else None
    if kind=='task_created':
        if state is not None or event['sequence']!=1 or event['previous_event_sha256'] is not None:
            raise LedgerError('invalid_task_creation')
        TaskRun.from_dict(p['task']);state={'task':detached(p['task']),'steps':{},'artifacts':{}}
    elif state is None:raise LedgerError('missing_creation_event')
    task=state['task']
    if task['task_run_id']!=event['task_run_id'] or event['sequence']!=task['last_event_seq']+1 or event['previous_event_sha256']!=task['last_event_sha256']:
        raise LedgerError('event_chain_binding_invalid')
    if task['execution_status'] in TERMINAL and kind!='report_published':raise LedgerError('task_already_finalized')
    step=None
    if event['step_run_id'] is not None and kind not in {'step_started','step_skipped'}:
        step=state['steps'].get(event['step_run_id'])
        if step is None:raise LedgerError('unknown_step')
    if kind=='task_queued':
        if task['execution_status'] not in {'created','queued'}:raise LedgerError('cannot_queue_active_task')
        v._text(p['reason'],'queue reason');task['execution_status']='queued'
    elif kind in {'step_started','step_skipped'}:
        new=p['step'];StepRun.from_dict(new);spec=specification(task,new['step_name'])
        if new['task_run_id']!=task['task_run_id'] or new['step_run_id']!=event['step_run_id'] or new['operation']!=spec['operation']:
            raise LedgerError('step_binding_invalid')
        prior=latest(state,new['step_name'])
        if prior:
            if prior['status'] not in {'failed','interrupted','blocked','waiting_for_human'} or new['parent_attempt_ref']!=prior['step_run_id'] or new['attempt_number']!=prior['attempt_number']+1:
                raise LedgerError('invalid_retry_parent')
        elif new['parent_attempt_ref'] is not None or new['attempt_number']!=1:raise LedgerError('initial_attempt_invalid')
        if kind=='step_skipped':
            if spec['requirement']=='required' or new['status']!='skipped':raise LedgerError('required_step_cannot_be_skipped')
            v._text(p['reason'],'skip reason')
        else:
            if spec['requirement']=='not_applicable' or new['status']!='running':raise LedgerError('stage_not_executable')
            for dependency in spec['depends_on']:
                if new['operation']=='task.finalize' and new['parameters'].get('outcome') in {'failed','cancelled'}:continue
                parent=latest(state,dependency)
                if parent is None or parent['status'] not in {'completed','skipped'}:raise LedgerError('step_dependencies_not_completed')
            if new['operation']!='task.create':
                if task['started_at'] is None:task['started_at']=event['occurred_at']
                if task['execution_status']!='waiting_for_human' or new['operation']=='proof.receive':task['execution_status']='running'
        if new['step_run_id'] in state['steps']:raise LedgerError('step_identity_collision')
        state['steps'][new['step_run_id']]=detached(new);task['step_run_refs'].append(new['step_run_id'])
    elif kind=='step_inputs':
        if step['status']!='running':raise LedgerError('step_not_running')
        add_artifacts(state,p['artifacts'],step,'input')
    elif kind in {'step_failed','step_interrupted'}:
        if step['status']!='running':raise LedgerError('step_not_running')
        step.update(status='failed' if kind=='step_failed' else 'interrupted',completed_at=event['occurred_at'],duration_ms=p['duration_ms'])
        if kind=='step_failed':
            add_artifacts(state,p['artifacts'],step,'output')
            for observation in p['observations']:observe(state,observation)
            v._text(p['code'],'error code',limit=80);step.update(error_code=p['code'],safe_error_message='Task step did not complete; inspect the safe error code and recorded inputs.')
            task['execution_status']='blocked'
        else:
            step.update(error_code='process_interrupted',safe_error_message='The recorded owner is confirmed no longer running.',recovery_status='confirmed_interrupted')
            step['completed_at']=None;step['duration_ms']=None
            step['warnings'].append('interruption_detection_time_is_not_the_original_finish_time')
            task['execution_status']='interrupted'
    elif kind=='step_completed':
        if step['status']!='running':raise LedgerError('step_not_running')
        v._enum(p['status'],{'completed','blocked','waiting_for_human'},'operation outcome')
        add_artifacts(state,p['artifacts'],step,'output')
        for item in p['observations']:observe(state,item)
        step.update(status=p['status'],completed_at=event['occurred_at'],duration_ms=p['duration_ms'],
            warnings=p['warnings'],completion_marker=p['marker'],recovery_status='reconciled' if p['recovered'] else 'not_required')
        if step['status']=='blocked':task['execution_status']='blocked'
        elif step['status']=='waiting_for_human' or step['operation']=='proof.dispatch':task['execution_status']='waiting_for_human'
    elif kind=='heartbeat':
        if step['status']!='running' or step['lease']['owner']!=p['lease']['owner']:raise LedgerError('lease_owner_mismatch')
        step['lease']=detached(p['lease'])
    elif kind=='orphans_recorded':
        if step['status'] not in {'interrupted','failed','blocked','waiting_for_human'}:raise LedgerError('orphan_step_state_invalid')
        add_artifacts(state,p['artifacts'],step,'output')
        step['warnings'].append('orphan_files_hash_registered_not_completion_evidence')
    elif kind=='task_resumed':
        if task['execution_status'] not in {'blocked','interrupted','waiting_for_human','running'}:raise LedgerError('task_not_resumable')
        v._text(p['reason'],'resume reason');task['execution_status']='running'
    elif kind=='human_action':
        if event['actor']['kind']!='human':raise LedgerError('human_identity_declaration_required')
        allowed={'confirm_input','accept','reject','request_changes','select_proof_tool','submitted_to_external_tool',
                 'returned_proof','confirm_task_end','resume','acknowledge_retry'}
        v._enum(p['action'],allowed,'human action');v._sha(p['object_hash'],'human object hash')
        if p['action']=='submitted_to_external_tool':task['execution_status']='waiting_for_human'
        elif p['action']=='resume':task['execution_status']='running'
        elif p['action']=='reject':task['execution_status']='blocked'
        # No mathematical or formal authority is conferred by a local assertion.
    elif kind=='task_finished':
        v._enum(p['status'],TERMINAL,'terminal status')
        if any(s['status']=='running' for s in state['steps'].values()):raise LedgerError('active_steps_prevent_finalization')
        if p['status'] in {'completed','completed_with_warnings'}:
            for spec in task['workflow_profile']['steps']:
                current=latest(state,spec['step_name'])
                if current is None or current['status'] not in {'completed','skipped'} or (spec['requirement']=='required' and current['status']!='completed'):
                    raise LedgerError('workflow_not_complete')
        task.update(execution_status=p['status'],completed_at=event['occurred_at'])
        task['unresolved_issues'].extend(p['issues'])
    elif kind=='source_integrity_failed':
        task['formal_status']='unsupported';task['formal_verification']=False
        task['unresolved_issues'].extend(p['issues'])
    elif kind=='report_published':
        if step is None or step['step_name']!='finalization' or step['status']!='completed':raise LedgerError('report_finalization_binding_invalid')
        add_artifacts(state,p['artifacts'],step,'output');task['report_refs'].append(detached(p['report_ref']));task['archive_status']='published'
    task['last_event_seq']=event['sequence'];task['last_event_sha256']=event['event_sha256']
    TaskRun.from_dict(task)
    for value in state['steps'].values():StepRun.from_dict(value)
    return state
