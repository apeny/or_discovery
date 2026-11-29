"""Bounded stable file references and exclusive writes; no source is rewritten."""
import hashlib
import json
from pathlib import Path
from uuid import uuid4

from ..conjectures.paths import SourcePolicy
from ..conjectures.generation_models import secret_present
from ..conjectures import validation as v
from .models import ArtifactRef,LedgerError,canonical,now,safe_path,safe_json

MAX_FILES=10000
MAX_BYTES=128*1024*1024


def policy(task,paths):
    roots=[*task['io_policy']['source_roots'],task['io_policy']['output_root']]
    return SourcePolicy(roots,[str(safe_path(p)) for p in paths],None,max_total_bytes=MAX_BYTES)


def screen(raw):
    if raw.startswith(b'SQLite format 3\0'):return None
    try:text=raw.decode('utf-8-sig')
    except UnicodeError:return None
    try:data=v.strict_json_loads(text)
    except ValueError:data=text
    if secret_present(data):raise LedgerError('credential_like_source_rejected')
    def keys(value):
        if isinstance(value,dict):
            for name,child in value.items():
                normalized=name.lower().replace('_','').replace('-','')
                if normalized in {'password','apikey','accesstoken','refreshtoken','privatekey'}:
                    raise LedgerError('credential_like_source_rejected')
                if normalized=='authorization' and isinstance(child,str):raise LedgerError('credential_like_source_rejected')
                keys(child)
        elif isinstance(value,list):
            for child in value:keys(child)
    keys(data);return data


def read_bytes(task,path):
    path=authorize_path(task,path);return path,policy(task,[path]).read(str(path))


def authorize_path(task,value):
    from ..conjectures.paths import _path
    candidate=_path(value)  # syntax and lexical scope before metadata/file reads
    roots=[Path(p) for p in [*task['io_policy']['source_roots'],*task['io_policy']['source_root_aliases'],task['io_policy']['output_root']]]
    if not any(candidate==root or candidate.is_relative_to(root) for root in roots):raise LedgerError('source_outside_approved_roots')
    path=safe_path(candidate)
    if not any(path==root or path.is_relative_to(root) for root in roots):raise LedgerError('resolved_source_outside_approved_roots')
    return path


def read_json(task,path):
    path,raw=read_bytes(task,path);screen(raw)
    return v.strict_json_loads(raw),path,raw


def source_file(task,path):
    path,raw=read_bytes(task,path);data=screen(raw)
    return {'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'size_bytes':len(raw)},data


def capture_artifact(task,step_run_id,path,artifact_type,*,source_refs=()):
    location,raw=read_bytes(task,path);data=screen(raw)
    if isinstance(data,dict):
        project=data.get('project_id') or data.get('metadata',{}).get('project_id')
        if project is None and isinstance(data.get('project'),dict):project=data['project'].get('id')
        if project not in (None,'unknown',task['project_id']):raise LedgerError('cross_project_artifact_rejected')
        fixture=data.get('fixture_only') or data.get('verification_scope')=='isolated_test_fixture'
        if fixture and not task['fixture_only']:raise LedgerError('fixture_reference_in_real_task')
    if not task['fixture_only'] and any('TEST_ONLY' in part.upper() for part in location.parts):
        raise LedgerError('fixture_reference_in_real_task')
    record={'schema_version':1,'record_type':'task_artifact','artifact_id':str(uuid4()),'task_run_id':task['task_run_id'],
        'step_run_id':step_run_id,'artifact_type':artifact_type,'path':str(location),'sha256':hashlib.sha256(raw).hexdigest(),
        'size_bytes':len(raw),'created_at':now(),'source_refs':list(source_refs),'fixture_only':task['fixture_only'],
        'verification_status':'file_hash_checked'}
    ArtifactRef.from_dict(record);return record


def verify_artifact(task,artifact):
    ArtifactRef.from_dict(artifact)
    if artifact['task_run_id']!=task['task_run_id'] or artifact['fixture_only']!=task['fixture_only']:
        raise LedgerError('artifact_scope_invalid')
    _,raw=read_bytes(task,artifact['path'])
    if len(raw)!=artifact['size_bytes'] or hashlib.sha256(raw).hexdigest()!=artifact['sha256']:
        raise LedgerError('artifact_changed')
    return {'valid':True,'artifact_id':artifact['artifact_id']}


def output_path(task,path):
    path=owned_path(task,path)
    for artifact in task['input_artifacts']:
        source=Path(artifact['path'])
        if path==source or source.is_relative_to(path):raise LedgerError('input_output_overlap')
    return path


def owned_path(task,path):
    path=safe_path(path);root=safe_path(task['io_policy']['output_root'])
    if not path.is_relative_to(root):raise LedgerError('output_outside_task_root')
    return path


def write_new(task,path,data):
    path=output_path(task,path)
    raw=data if isinstance(data,bytes) else (json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')
    screen(raw);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(raw);stream.flush()
    return path


def tree_files(task,root):
    root=owned_path(task,root);files=[];total=0
    if not root.exists():return []
    for index,path in enumerate(sorted(root.rglob('*'))):
        if index>MAX_FILES:raise LedgerError('output_file_limit')
        owned_path(task,path)
        if path.is_file():
            total+=path.stat().st_size
            if total>MAX_BYTES:raise LedgerError('output_byte_limit')
            files.append(path)
    return files


def validate_inputs(task,parameters):
    v._obj(parameters,{'paths'},'input parameters')
    paths=v._array(parameters['paths'],'input paths',1,1000,unique=True)
    return {'status':'completed','checked_paths':[source_file(task,p)[0] for p in paths]}


def snapshot_inputs(task,parameters,root):
    v._obj(parameters,{'paths'},'snapshot parameters')
    paths=v._array(parameters['paths'],'snapshot paths',1,1000,unique=True);copied=[]
    for value in paths:
        path,raw=read_bytes(task,value);screen(raw);digest=hashlib.sha256(raw).hexdigest()
        if raw.startswith(b'SQLite format 3\0'):
            target=write_new(task,Path(root)/(digest+'.json'),{'source_path':str(path),'sha256':digest,
                'omission':'Shared SQLite bytes are not copied; only the source hash is retained.'})
        else:
            suffix=path.suffix if path.suffix else '.bin';target=write_new(task,Path(root)/(digest+suffix),raw)
        copied.append({'source_path':str(path),'sha256':digest,'snapshot_path':str(target)})
    return {'status':'completed','snapshots':copied}
