"""Closed v1 task contracts, bounded JSON and credential-free provenance."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sqlite3
import subprocess
import sys

from ..agent_models import identifier, timestamp
from ..conjectures import validation as v
from ..conjectures.generation_models import secret_present
from ..conjectures.paths import _path, _no_links

STAGES=('task_created','input_received','input_validation','source_snapshot','evidence_collection',
        'experiment_analysis','property_detection','pattern_mining','conjecture_generation','schema_validation',
        'critic_review','counterexample_search','human_review','proof_preparation','proof_handoff','proof_receive',
        'lean_verification','dossier_export','dossier_verification','finalization')
EXECUTION={'created','queued','running','waiting_for_human','blocked','interrupted','completed',
           'completed_with_warnings','failed','cancelled'}
TERMINAL={'completed','completed_with_warnings','failed','cancelled'}
RESEARCH={'not_started','evidence_collected','numerical_analysis_completed','conjecture_generated',
          'schema_validated','critic_reviewed','critic_blocked','finite_counterexample_tested','numerical_conflict',
          'insufficient_evidence','waiting_for_human_review','readiness_blocked','proof_handoff_allowed'}
FORMAL={'not_requested','preparation_pending','package_ready','waiting_for_human','proof_received',
        'kernel_verified','proof_failed','unsupported'}
RETRIES={'safe_retry','inspect_before_retry','manual_only','never_retry'}
# Closed host operation catalog: no import paths, commands or callable names from inputs.
OPERATIONS={
 'task.create':('or_discovery.task_runs.ledger.TaskLedger.create_task','never_retry',{'task_created'}),
 'inputs.validate':('or_discovery.task_runs.artifacts.validate_inputs','safe_retry',{'input_received','input_validation'}),
 'inputs.snapshot':('or_discovery.task_runs.artifacts.snapshot_inputs','inspect_before_retry',{'source_snapshot'}),
 'records.inspect':('or_discovery.task_runs.adapters.RecordInspector.inspect','safe_retry',set(STAGES)-{'task_created','finalization'}),
 'experiment.run':('or_discovery.experiments.engine.ExperimentEngine.run','inspect_before_retry',{'experiment_analysis'}),
 'property.detect':('or_discovery.discovery.detectors','inspect_before_retry',{'property_detection'}),
 'evidence.collect':('or_discovery.conjectures.evidence.EvidenceClosureService.collect','inspect_before_retry',{'evidence_collection'}),
 'patterns.mine':('or_discovery.conjectures.patterns.MathematicalPatternMiner.save','inspect_before_retry',{'pattern_mining'}),
 'conjecture.generate':('or_discovery.conjectures.workflow.ConjectureWorkflow.generate','inspect_before_retry',{'conjecture_generation'}),
 'candidate.validate':('or_discovery.proof_preparation.models.validate_candidate','safe_retry',{'schema_validation'}),
 'critic.evaluate':('or_discovery.conjectures.critic.ConjectureCritic.evaluate','inspect_before_retry',{'critic_review'}),
 'counterexample.search':('or_discovery.conjectures.counterexample_search.search.CounterexampleSearchService.search','inspect_before_retry',{'counterexample_search'}),
 'proof.prepare':('or_discovery.proof_preparation.service.ProofPreparationService.prepare','inspect_before_retry',{'proof_preparation'}),
 'proof.dispatch':('or_discovery.proof_execution.service.ProofExecutionService.dispatch','inspect_before_retry',{'proof_handoff'}),
 'proof.receive':('or_discovery.proof_execution.service.ProofExecutionService.receive','manual_only',{'proof_receive'}),
 'proof.collect':('or_discovery.proof_execution.service.ProofExecutionService.collect','inspect_before_retry',{'lean_verification'}),
 'dossier.export':('or_discovery.research_dossier.service.ResearchDossierService.export','inspect_before_retry',{'dossier_export'}),
 'dossier.verify':('or_discovery.research_dossier.service.ResearchDossierService.verify','safe_retry',{'dossier_verification'}),
 'task.finalize':('or_discovery.task_runs.report.finalize','inspect_before_retry',{'finalization'}),
}


class LedgerError(ValueError):
    def __init__(self,code):
        self.code=code if re.fullmatch(r'[a-z][a-z0-9_]{0,79}',str(code)) else 'task_operation_failed'
        super().__init__(self.code)


def now(): return datetime.now(timezone.utc).isoformat()
def canonical(value): return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def canonical_hash(value): return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()
def detached(value): return json.loads(canonical(value))


def safe_json(value):
    v._json_tree(value)
    if len(canonical(value).encode('utf-8'))>2*1024*1024: raise LedgerError('record_size_limit')
    def check(item):
        if isinstance(item,dict):
            for key,child in item.items():
                normalized=re.sub(r'[^a-z]','',key.lower())
                if normalized in {'apikey','password','accesstoken','refreshtoken','privatekey','secret'} or (normalized=='authorization' and isinstance(child,str)):
                    raise LedgerError('credential_like_data_rejected')
                check(child)
        elif isinstance(item,list):
            for child in item:check(child)
    check(value)
    if secret_present(value): raise LedgerError('credential_like_data_rejected')
    return value


def safe_path(value):
    checked=_path(value); _no_links(checked)
    if any(part.lower() in {'.git','.aws','.codex','.agents','.venv'} for part in checked.parts):
        raise LedgerError('private_or_runtime_path_rejected')
    if checked.name.lower().startswith('.env') or checked.suffix.lower() in {'.key','.pem','.pfx','.p12'}:
        raise LedgerError('private_or_runtime_path_rejected')
    safe_json(str(checked)); return checked.resolve()


def normalized_parameters(value):
    """Normalize declared host path fields before request/attempt comparison.

    Win32 short/long aliases must not look like changed inputs after restart.
    Raw syntax is validated before resolving; mathematical strings are untouched.
    """
    safe_json(value)
    path_keys={'path','database','directory','properties_root','project_manifest_path','configuration_path',
        'experiment_path','bundle_path','candidate_path','search_spec_path','package_path','job_path','proof_path',
        'environment_path','dossier_path','graph_db','registry_path','request_path','search_run'}
    list_keys={'paths','pattern_paths','experiments_roots','approved_source_roots','source_roots'}
    def visit(item):
        if isinstance(item,dict):
            result={}
            for key,child in item.items():
                if key in path_keys and isinstance(child,str):result[key]=str(safe_path(child))
                elif key in list_keys and isinstance(child,list):result[key]=[str(safe_path(p)) for p in child]
                else:result[key]=visit(child)
            return result
        if isinstance(item,list):return [visit(child) for child in item]
        return item
    return visit(value)


def validate_profile(profile):
    v._obj(profile,{'profile_id','steps'},'workflow profile'); v._text(profile['profile_id'],'profile id',limit=100)
    specs=v._array(profile['steps'],'profile steps',1,len(STAGES)); known={s.get('step_name') for s in specs}
    if len(known)!=len(specs) or 'finalization' not in known: raise LedgerError('profile_steps_invalid')
    for spec in specs:
        v._obj(spec,{'step_name','requirement','depends_on','operation','skip_reason'},'step specification')
        v._enum(spec['step_name'],STAGES,'stage'); v._enum(spec['requirement'],{'required','optional','not_applicable'},'requirement')
        if spec['operation'] not in OPERATIONS or spec['step_name'] not in OPERATIONS[spec['operation']][2]:
            raise LedgerError('operation_stage_mismatch')
        deps=v._array(spec['depends_on'],'dependencies',maximum=len(STAGES),unique=True)
        if set(deps)-known or spec['step_name'] in deps: raise LedgerError('profile_dependency_invalid')
        if spec['requirement']=='not_applicable':v._text(spec['skip_reason'],'not applicable reason')
        elif spec['skip_reason'] is not None: raise LedgerError('unexecuted_skip_reason_invalid')
    final=next(s for s in specs if s['step_name']=='finalization')
    if final['requirement']!='required' or final['operation']!='task.finalize': raise LedgerError('finalization_required')
    if 'task_created' in known:
        creation=next(s for s in specs if s['step_name']=='task_created')
        if specs[0]!=creation or creation['requirement']!='required' or creation['depends_on']:
            raise LedgerError('task_creation_profile_binding_invalid')
    resolved=set()
    while len(resolved)<len(specs):
        ready={s['step_name'] for s in specs if set(s['depends_on'])<=resolved}
        if ready<=resolved: raise LedgerError('profile_dependency_cycle')
        resolved|=ready
    safe_json(profile); return profile


ARTIFACT_KEYS={'schema_version','record_type','artifact_id','task_run_id','step_run_id','artifact_type','path',
               'sha256','size_bytes','created_at','source_refs','fixture_only','verification_status'}
STEP_KEYS={'schema_version','record_type','step_run_id','task_run_id','step_name','module_name','status','attempt_number',
           'parent_attempt_ref','started_at','completed_at','duration_ms','input_refs','input_hashes','output_refs',
           'output_hashes','error_code','safe_error_message','warnings','code_revision','config_fingerprint',
           'retry_policy','recovery_status','operation','parameters','execution_kind','output_root','lease',
           'completion_marker','code_source_hash','retry_reason'}
TASK_KEYS={'schema_version','record_type','task_run_id','project_id','task_type','task_title','research_question',
           'created_at','started_at','completed_at','execution_status','research_status','formal_status','workflow_profile',
           'input_artifacts','output_artifacts','step_run_refs','candidate_refs','proof_job_refs','dossier_refs','code_revision',
           'config_fingerprint','environment_fingerprint','last_event_seq','last_event_sha256','fixture_only',
           'io_policy','code_provenance','source_observations','report_refs','unresolved_issues','archive_status','formal_verification'}
EVENT_KEYS={'schema_version','record_type','event_id','task_run_id','sequence','event_type','step_run_id',
            'actor','occurred_at','payload','previous_event_sha256','event_sha256'}


def base(record,keys,kind):
    v._obj(record,keys,kind); v._literal(record['schema_version'],1,'schema version')
    v._literal(record['record_type'],kind,'record type'); safe_json(record)


def validate_artifact(record):
    base(record,ARTIFACT_KEYS,'task_artifact')
    for key in ('artifact_id','task_run_id'):identifier(record[key])
    if record['step_run_id'] is not None:identifier(record['step_run_id'])
    safe_path(record['path']); v._sha(record['sha256'],'artifact hash');v._integer(record['size_bytes'],'size')
    timestamp(record['created_at']);v._array(record['source_refs'],'source refs',maximum=100)
    v._text(record['artifact_type'],'artifact type',limit=100)
    v._enum(record['verification_status'],{'file_hash_checked','authority_checked'},'artifact verification')
    if type(record['fixture_only']) is not bool:raise LedgerError('fixture_flag_invalid')


def validate_step(record):
    base(record,STEP_KEYS,'step_run')
    for key in ('step_run_id','task_run_id'):identifier(record[key])
    if record['parent_attempt_ref'] is not None:identifier(record['parent_attempt_ref'])
    v._enum(record['step_name'],STAGES,'stage');v._enum(record['operation'],OPERATIONS,'operation')
    v._enum(record['status'],{'running','completed','failed','skipped','interrupted','blocked','waiting_for_human'},'step status')
    v._integer(record['attempt_number'],'attempt',1,100)
    for key in ('started_at','completed_at'):
        if record[key] is not None:timestamp(record[key])
    if record['duration_ms'] is not None:v._integer(record['duration_ms'],'duration')
    for key in ('input_refs','output_refs'):
        for ref in v._array(record[key],key,maximum=10000,unique=True):identifier(ref)
    for key in ('input_hashes','output_hashes'):
        if type(record[key]) is not dict:raise LedgerError('step_hashes_invalid')
        for aid,digest in record[key].items():identifier(aid);v._sha(digest,'file hash')
    v._enum(record['retry_policy'],RETRIES,'retry policy')
    v._enum(record['recovery_status'],{'not_required','confirmed_interrupted','reconciled','manual_required'},'recovery status')
    safe_path(record['output_root']);v._sha(record['config_fingerprint'],'config hash')
    v._sha(record['code_source_hash'],'code source hash')
    v._enum(record['execution_kind'],{'executed_operation','observed_existing_record','not_executed'},'execution kind')
    v._array(record['warnings'],'warnings',maximum=100)
    if record['module_name']!=OPERATIONS[record['operation']][0]:raise LedgerError('module_binding_invalid')
    if record['status']=='running' and (record['completed_at'] is not None or record['duration_ms'] is not None):
        raise LedgerError('running_step_has_terminal_fields')


def validate_task(record):
    base(record,TASK_KEYS,'task_run')
    for key in ('task_run_id','project_id'):identifier(record[key])
    for key in ('task_type','task_title','research_question'):v._text(record[key],key)
    timestamp(record['created_at'])
    for key in ('started_at','completed_at'):
        if record[key] is not None:timestamp(record[key])
    v._enum(record['execution_status'],EXECUTION,'execution status');v._enum(record['research_status'],RESEARCH,'research status')
    v._enum(record['formal_status'],FORMAL,'formal status');validate_profile(record['workflow_profile'])
    for key in ('input_artifacts','output_artifacts'):
        for artifact in v._array(record[key],key,maximum=10000):validate_artifact(artifact)
    for ref in v._array(record['step_run_refs'],'steps',maximum=2000,unique=True):identifier(ref)
    for key in ('candidate_refs','proof_job_refs','dossier_refs','source_observations','report_refs','unresolved_issues'):
        v._array(record[key],key,maximum=10000)
    for key in ('config_fingerprint','environment_fingerprint'):v._sha(record[key],key)
    v._integer(record['last_event_seq'],'sequence')
    if record['last_event_sha256'] is not None:v._sha(record['last_event_sha256'],'last hash')
    for key in ('fixture_only','formal_verification'):
        if type(record[key]) is not bool:raise LedgerError('trust_flag_invalid')
    if record['fixture_only'] and record['formal_verification']:raise LedgerError('fixture_cannot_verify_research')
    v._obj(record['io_policy'],{'source_roots','source_root_aliases','output_root'},'IO policy')
    for path in v._array(record['io_policy']['source_roots'],'source roots',1,32):safe_path(path)
    for path in v._array(record['io_policy']['source_root_aliases'],'source aliases',1,32):safe_path(path)
    safe_path(record['io_policy']['output_root'])
    v._enum(record['archive_status'],{'not_published','published'},'archive status')


def validate_event(record):
    base(record,EVENT_KEYS,'task_event')
    for key in ('event_id','task_run_id'):identifier(record[key])
    if record['step_run_id'] is not None:identifier(record['step_run_id'])
    v._integer(record['sequence'],'sequence',1);timestamp(record['occurred_at'])
    if record['previous_event_sha256'] is not None:v._sha(record['previous_event_sha256'],'previous event')
    v._obj(record['actor'],{'kind','identifier','authentication'},'actor')
    v._enum(record['actor']['kind'],{'system','human'},'actor kind');v._text(record['actor']['identifier'],'actor')
    expected='local_assertion' if record['actor']['kind']=='human' else 'not_applicable'
    v._literal(record['actor']['authentication'],expected,'authentication')
    if canonical_hash({k:x for k,x in record.items() if k!='event_sha256'})!=record['event_sha256']:
        raise LedgerError('event_hash_invalid')


@dataclass(frozen=True,slots=True)
class _Record:
    _json:str
    def __post_init__(self):self._validate(v.strict_json_loads(self._json))
    @classmethod
    def from_dict(cls,value):return cls(canonical(value))
    def to_dict(self):return json.loads(self._json)

class TaskRun(_Record):_validate=staticmethod(validate_task)
class StepRun(_Record):_validate=staticmethod(validate_step)
class TaskEvent(_Record):_validate=staticmethod(validate_event)
class ArtifactRef(_Record):_validate=staticmethod(validate_artifact)


def provenance():
    source=Path(__file__).parent; root=source.parents[2]
    manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(source.glob('*.py'))}
    revision='unknown'
    try:
        result=subprocess.run(['git','-c','safe.directory='+root.as_posix(),'-C',str(root),'rev-parse','HEAD'],
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=3,text=True,stdin=subprocess.DEVNULL,shell=False)
        if result.returncode==0 and re.fullmatch(r'[0-9a-f]{40}',result.stdout.strip()):revision=result.stdout.strip()
    except (OSError,subprocess.TimeoutExpired):pass
    environment={'python':platform.python_version(),'implementation':platform.python_implementation(),
        'executable':sys.executable,'sqlite':sqlite3.sqlite_version,'platform':sys.platform,'virtual_environment':sys.prefix!=sys.base_prefix}
    return {'code_revision':revision,'source_files':manifest,'source_hash':canonical_hash(manifest),
            'source_scope':'task_runs package bytes; revision alone does not describe uncommitted implementation',
            'environment_fingerprint':canonical_hash(environment)}
