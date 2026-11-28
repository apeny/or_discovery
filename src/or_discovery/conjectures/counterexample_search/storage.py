"""Exclusive JSON artifacts and self-contained, scoped integrity verification."""
from pathlib import Path
from uuid import uuid4

from ...agent_models import now
from ...storage import write_json_new
from ..paths import SourcePolicy
from .. import validation as v
from .models import validate_search_record


class SearchStorage:
    def __init__(self,root,input_roots):
        root=Path(root).absolute()
        self.policy=SourcePolicy([str(p) for p in input_roots],[str(p) for p in input_roots],str(root))
        self.root=self.policy.output(root); self.root.mkdir(parents=True,exist_ok=False); self.artifacts=[]

    def save(self,relative,data,kind):
        path=self.policy.output(self.root/relative); write_json_new(path,data)
        item={'path':str(path),'file_sha256':v.file_sha256(path),'kind':kind}
        self.artifacts.append(item); return item

    def register_tree(self,folder):
        # Only this run's explicitly created optimizer directory, not repository discovery.
        for path in sorted(Path(folder).rglob('*.json')):
            checked=self.policy.output(path)
            if not any(a['path']==str(checked) for a in self.artifacts):
                self.artifacts.append({'path':str(checked),'file_sha256':v.file_sha256(checked),'kind':'isolated_optimizer_artifact'})


def make_search_record(kind,metadata,status,payload,record_id=None):
    record={'schema_version':1,'record_type':kind,'record_id':record_id or str(uuid4()),
        **metadata,'created_at':now(),'search_status':status,'payload':payload}
    record['result_hash']=v.canonical_hash(record); validate_search_record(record); return record


def verify_run(run_path):
    result={'valid':False,'errors':[],'formal_verification':False}
    try:
        path=Path(run_path).absolute()
        if path.parent.name!='search-runs': raise ValueError('Run must be in its isolated search-runs directory.')
        root=path.parent.parent; policy=SourcePolicy([str(root)],[str(root)],None)
        run=v.strict_json_loads(policy.read(path)); validate_search_record(run)
        if run['record_type']!='counterexample_search_run' or path.stem!=run['record_id']: raise ValueError('Run identity mismatch.')
        count=0
        for item in run['payload']['artifact_manifest']:
            raw=policy.read(item['path'])
            import hashlib
            if hashlib.sha256(raw).hexdigest()!=item['file_sha256']: raise ValueError('Stored artifact hash changed.')
            if item['kind'] in {'counterexample_witness','search_audit'}:
                record=v.strict_json_loads(raw); validate_search_record(record)
                for key in ('project_id','candidate_ref','bundle_ref','pattern_ref','search_spec_hash','search_domain_hash'):
                    if record[key]!=run[key]: raise ValueError('Artifact scope mismatch.')
            count+=1
        result.update(valid=True,search_status=run['search_status'],record_id=run['record_id'],
                      checked_artifacts=count,witnesses=run['payload']['witness_refs'],
                      interpretation='Saved artifact integrity only; no new solve or mathematical proof.')
    except (ValueError,OSError,KeyError,TypeError) as exc:
        result['errors'].append({'code':'search_artifact_verification_failed','safe_message':'A saved artifact, scope, identity or content hash no longer matches.'})
    return result

