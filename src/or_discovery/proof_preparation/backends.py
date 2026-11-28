"""Internal backend protocol. External agents are never proof authorities."""
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from ..conjectures import validation as v
from ..conjectures.paths import SourcePolicy
from ..storage import write_json_new
from .models import read,PreparationError
from .packages import load_package


class ProofBackend(Protocol):
    def capabilities(self): ...
    def prepare_request(self,proof_package): ...
    def submit(self,request): ...
    def collect_result(self,submission): ...


class _ManualAdapter:
    name='unknown'

    def __init__(self,audit_path=None):
        self.audit=read(audit_path) if audit_path else None
        if self.audit:
            for source in self.audit['sources']:
                if v.file_sha256(source['path'])!=source['sha256']: raise PreparationError('backend_audit_source_changed','stale')

    def capabilities(self):
        return {'backend':self.name,'backend_status':'unsupported','dry_run':True,'native_proof_package_protocol':'unconfirmed',
            'manual_package_export':True,'installed_version':'unknown','executed':False,
            'audited_commit':self.audit['commit_hash'] if self.audit else 'unknown',
            'reason':'Reviewed agent entrypoints do not establish a bounded secret-free native ProofPackage protocol. Native invocation is disabled.'}

    def prepare_request(self,proof_package):
        package=load_package(proof_package)
        request={'schema_version':1,'backend':self.name,'dry_run':True,'package_path':package['path'],
            'proof_package_hash':package['proof_package_hash'],'capabilities':self.capabilities()}
        request['request_hash']=v.canonical_hash(request); return request

    def submit(self,request):
        if request.get('request_hash')!=v.canonical_hash({k:x for k,x in request.items() if k!='request_hash'}): raise PreparationError('backend_request_hash_mismatch')
        if request.get('backend')!=self.name or request.get('dry_run') is not True: raise PreparationError('native_backend_execution_unsupported')
        package=load_package(request['package_path'])
        if package['proof_package_hash']!=request['proof_package_hash']: raise PreparationError('backend_package_hash_mismatch','stale')
        return {'backend':self.name,'backend_status':'unsupported','dry_run':True,'executed':False,'exit_code':None,
            'request_hash':request['request_hash'],'package_path':package['path'],'proof_path':None,'kernel_checked':False}

    def collect_result(self,submission): return dict(submission)


class DanusAdapter(_ManualAdapter): name='danus'
class ArchonAdapter(_ManualAdapter): name='archon'


class FakeProofBackend:
    """TEST ONLY: emits a proof candidate in a new directory; never a verification."""
    def __init__(self,output_root): self.output_root=Path(output_root).absolute()
    def capabilities(self): return {'backend':'fake','fixture_only':True,'dry_run':True,'kernel_checked':False}

    def prepare_request(self,proof_package):
        package=load_package(proof_package)
        if not package['obligation']['fixture_only']: raise PreparationError('fake_backend_requires_isolated_fixture','blocked')
        request={'schema_version':1,'backend':'fake','dry_run':True,'package_path':package['path'],'proof_package_hash':package['proof_package_hash']}
        request['request_hash']=v.canonical_hash(request); return request

    def submit(self,request):
        if request.get('request_hash')!=v.canonical_hash({k:x for k,x in request.items() if k!='request_hash'}): raise PreparationError('backend_request_hash_mismatch')
        package=load_package(request['package_path'])
        if not package['obligation']['fixture_only'] or request['backend']!='fake' or request['dry_run'] is not True: raise PreparationError('fake_request_scope_invalid')
        if request['proof_package_hash']!=package['proof_package_hash']: raise PreparationError('backend_package_hash_mismatch','stale')
        root=self.output_root/str(uuid4()); policy=SourcePolicy([package['path']],[package['path']],str(root))
        root=policy.output(root); root.mkdir(parents=True,exist_ok=False); task=package['task']
        body='intro x hx\n  rfl'  # Only the explicit independent equality fixture; not a general prover.
        source='theorem '+task['theorem_name']+' : '+task['goal']+' := by\n  '+body+'\n'
        path=policy.output(root/'candidate.lean')
        with path.open('x',encoding='utf-8',newline='\n') as stream: stream.write(source)
        result={'schema_version':1,'backend':'fake','status':'proof_candidate_received','dry_run':True,
            'executed':False,'exit_code':None,'kernel_checked':False,'fixture_only':True,'request_hash':request['request_hash'],
            'package_path':package['path'],'proof_package_hash':package['proof_package_hash'],'proof_path':str(path),'proof_source_hash':v.file_sha256(path)}
        write_json_new(policy.output(root/'submission.json'),result); return result

    def collect_result(self,submission):
        path=Path(submission['proof_path']).absolute()
        policy=SourcePolicy([str(self.output_root)],[str(self.output_root)],None)
        try: actual=__import__('hashlib').sha256(policy.read(path)).hexdigest()
        except (OSError,ValueError): raise PreparationError('backend_proof_file_missing_or_outside_output') from None
        if actual!=submission['proof_source_hash']: raise PreparationError('backend_proof_hash_mismatch','stale')
        package=load_package(submission['package_path'])
        if package['proof_package_hash']!=submission['proof_package_hash']: raise PreparationError('backend_package_hash_mismatch','stale')
        return dict(submission)
