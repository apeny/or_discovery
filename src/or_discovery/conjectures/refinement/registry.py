"""Append-only JSON version overlay; existing SQLite registries stay untouched.

One atomic exclusive hard-link publishes a complete version transaction. Staged
JSON is retained, never deleted. A per-conjecture OS lock serializes head CAS.
"""
from contextlib import contextmanager
import copy
import os
from pathlib import Path
from uuid import uuid4

from ...storage import write_json_new
from .. import validation as v
from ..paths import _path, _no_links
from ..review_registry import ReviewRegistry
from ..generation_models import record_ref, candidate_hash
from .models import (RefinementError, version_ref, rehash, validate_versioned_candidate,
    validate_refinement, validate_versioned_critic, validate_generation)
from .analysis import read


@contextmanager
def _lock(path):
    path.parent.mkdir(parents=True,exist_ok=True); _no_links(path)
    try:
        with path.open('xb') as stream: stream.write(b'0')
    except FileExistsError: pass
    with path.open('r+b') as stream:
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError: raise RefinementError('concurrent_version_write','stale') from None
        try: yield
        finally:
            stream.seek(0)
            if os.name=='nt': msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(stream,fcntl.LOCK_UN)


class RefinementRegistry:
    def __init__(self,root):
        self.root=_path(root); _no_links(self.root); self.root.mkdir(parents=True,exist_ok=True)
        path=self.root/'registry.json'
        if not path.exists():
            try: write_json_new(path,{'schema_version':1,'kind':'conjecture_refinement_json_registry','registry_id':str(uuid4())})
            except FileExistsError: pass
        meta=read(path); v._obj(meta,{'schema_version','kind','registry_id'},'Registry')
        v._literal(meta['schema_version'],1,'schema version'); v._literal(meta['kind'],'conjecture_refinement_json_registry','registry kind')
        v._uuid(meta['registry_id'],'registry id')

    def folder(self,project,cid):
        v._uuid(project,'project'); v._uuid(cid,'conjecture')
        path=self.root/'projects'/project/'conjectures'/cid; _no_links(path); return path

    def commit_path(self,project,cid,version):
        v._integer(version,'version',2,128)
        return self.folder(project,cid)/'versions'/f'{version:03d}.json'

    def register_base(self,data):
        candidate=data['candidate']; p=candidate['payload']; project=candidate['project_id']; cid=p['conjecture_id']
        if p['version']!=1: return self.current(project,cid)
        original=ReviewRegistry(data['source_spec']['authorization']['registry_path'])
        current=original.get_candidate(project,cid)
        if current['payload']!=p: raise RefinementError('original_candidate_stale','stale')
        critic=original.latest_critic(project,cid)['report']
        if record_ref(critic)!=data['source_spec']['authorization']['critic_report_ref']:
            raise RefinementError('original_critic_stale','stale')
        folder=self.folder(project,cid)
        with _lock(folder/'write.lock'):
            path=folder/'base.json'
            if path.exists():
                base=read(path)
                if base['payload']['candidate']['payload']!=p: raise RefinementError('different_registry_base','stale')
            else:
                base=v.make_record('refinement_registry_base',project,{'candidate':candidate,'events':original.events(project,cid),
                    'source_registry_path':str(original.path),'source_registry_sha256':v.file_sha256(original.path),
                    'critic_ref':record_ref(critic),'formal_verification':False})
                write_json_new(path,base)
        return self.current(project,cid)

    def base(self,project,cid):
        path=self.folder(project,cid)/'base.json'
        if not path.is_file(): raise ValueError('Conjecture is not registered in this project.')
        base=read(path); v.validate_envelope(base,record_type='refinement_registry_base')
        if base['project_id']!=project or base['payload']['candidate']['payload']['conjecture_id']!=cid: raise ValueError('Base scope mismatch.')
        validate_versioned_candidate(base['payload']['candidate']); return base

    def validate_originals(self,project,cid):
        p=self.base(project,cid)['payload']; source=ReviewRegistry(p['source_registry_path'])
        if v.file_sha256(source.path)!=p['source_registry_sha256'] or source.get_candidate(project,cid)['payload']!=p['candidate']['payload']:
            raise RefinementError('original_registry_or_candidate_changed','stale')
        if record_ref(source.latest_critic(project,cid)['report'])!=p['critic_ref']: raise RefinementError('original_critic_changed','stale')

    def commits(self,project,cid):
        base=self.base(project,cid); result=[]; last=base['payload']['events'][-1]
        parent=base['payload']['candidate']
        paths=sorted((self.folder(project,cid)/'versions').glob('*.json'))
        if len(paths)>127: raise ValueError('Version history limit exceeded.')
        for number,path in enumerate(paths,2):
            if path.name!=f'{number:03d}.json': raise ValueError('Noncontiguous version history.')
            commit=read(path); v.validate_envelope(commit,record_type='refinement_version_transaction'); p=commit['payload']
            child=p['candidate']; validate_versioned_candidate(child); validate_versioned_critic(p['critic'])
            validate_refinement(p['refinement']); validate_generation(p['generation_outcome'])
            if commit['project_id']!=project or child['project_id']!=project or child['payload']['version']!=number or child['payload']['parent_version']!=version_ref(parent):
                raise ValueError('Project, version or parent lineage mismatch.')
            if p['refinement']['payload']['new_version']!=version_ref(child) or p['refinement']['payload']['original_version']!=version_ref(parent): raise ValueError('Refinement target mismatch.')
            for event in p['events']:
                v.validate_envelope(event,record_type='conjecture_state_transition'); ep=event['payload']
                if event['project_id']!=project or ep['conjecture_id']!=cid or ep['sequence']!=last['payload']['sequence']+1 or ep['previous_event_sha256']!=last['content_sha256']:
                    raise ValueError('Broken cross-version audit chain.')
                last=event
            if child['payload']['as_of_event_seq']!=last['payload']['sequence'] or child['payload']['status']!=last['payload']['to']:
                raise ValueError('Candidate status projection is not its actual event tip.')
            parent=child; result.append(commit)
        return result

    def current(self,project,cid):
        items=self.commits(project,cid)
        return copy.deepcopy(items[-1]['payload']['candidate'] if items else self.base(project,cid)['payload']['candidate'])

    def get_candidate(self,project,cid,version=None):
        if version is None: return self.current(project,cid)
        if version==1: return copy.deepcopy(self.base(project,cid)['payload']['candidate'])
        for commit in self.commits(project,cid):
            if commit['payload']['candidate']['payload']['version']==version: return copy.deepcopy(commit['payload']['candidate'])
        raise ValueError('Version does not exist in this project.')

    def history(self,project,cid):
        return [version_ref(self.base(project,cid)['payload']['candidate']),
            *[version_ref(c['payload']['candidate']) for c in self.commits(project,cid)]]

    def commit(self,*,parent,candidate,refinement,critic,generation_outcome,restrictions,analysis,source_snapshot):
        project=parent['project_id']; cid=parent['payload']['conjecture_id']; folder=self.folder(project,cid)
        with _lock(folder/'write.lock'):
            self.validate_originals(project,cid); current=self.current(project,cid)
            if version_ref(current)!=version_ref(parent) or current['payload']['as_of_event_seq']!=parent['payload']['as_of_event_seq']:
                raise RefinementError('stale_parent_version','stale')
            old=self.commits(project,cid); prior=(old[-1]['payload']['events'][-1] if old else self.base(project,cid)['payload']['events'][-1])
            pp,cp=parent['payload'],candidate['payload']
            if not set(pp['contradicting_evidence'])<=set(cp['contradicting_evidence']): raise ValueError('Original conflicts may never be removed.')
            if cp['parent_version']!=version_ref(parent) or cp['version']!=pp['version']+1 or cp['conjecture_id']!=cid: raise ValueError('Incorrect version increment.')
            if cp['model_scope']!=pp['model_scope'] or cp['parameter_domain']!=pp['parameter_domain'] or cp['formal_ast']['symbols']!=pp['formal_ast']['symbols'] or cp['formal_ast']['expression']['body']!=pp['formal_ast']['expression']['body']:
                raise ValueError('This controller may only narrow the finite source domain.')
            if critic['payload']['candidate']!=version_ref(candidate) or generation_outcome['payload']['candidate_versions']!=[version_ref(candidate)]: raise ValueError('Generation/Critic targets differ from the committed version.')
            events=[]; seq=prior['payload']['sequence']; previous=prior['content_sha256']
            def event(version,source,target,ref,guards):
                nonlocal seq,previous
                seq+=1; eid=str(uuid4())
                entry=v.make_record('conjecture_state_transition',project,{'event_id':eid,'conjecture_id':cid,'version':version,
                    'candidate_content_hash':ref['candidate_content_hash'],'sequence':seq,'previous_event_sha256':previous,
                    'from':source,'to':target,'actor':{'kind':'system','identifier':'phase4b-refinement-controller'},
                    'reason':'Evidence-grounded new version; no approval or proof.','guard_record_refs':guards,
                    'idempotency_key':f'{cid}:{version}:{target}','expected_previous_sequence':seq-1},eid)
                events.append(entry); previous=entry['content_sha256']
            if parent['payload']['status']!='rejected': event(parent['payload']['version'],parent['payload']['status'],'refined',version_ref(parent),[record_ref(refinement)])
            for source,target in [(None,'draft'),('draft','generated'),('generated','schema_validated'),('schema_validated','critic_reviewed')]:
                event(candidate['payload']['version'],source,target,version_ref(candidate),[record_ref(refinement),record_ref(critic)])
            candidate=copy.deepcopy(candidate); candidate['payload'].update(status='critic_reviewed',as_of_event_seq=seq); rehash(candidate)
            record=v.make_record('refinement_version_transaction',project,{'registry_root':str(self.root),'candidate':candidate,
                'refinement':refinement,'critic':critic,'generation_outcome':generation_outcome,'events':events,
                'restrictions':restrictions,'analysis':analysis,'source_snapshot':source_snapshot,
                'policy':'bounded_refinement_regression_not_human_approval','formal_verification':False})
            validate_versioned_candidate(candidate); validate_refinement(refinement); validate_generation(generation_outcome); validate_versioned_critic(critic)
            target=self.commit_path(project,cid,candidate['payload']['version']); _no_links(target); target.parent.mkdir(parents=True,exist_ok=True)
            stage=folder/'staged'/f'{uuid4()}.json'; stage.parent.mkdir(parents=True,exist_ok=True)
            with stage.open('xb') as stream:
                stream.write(v.canonical(record).encode('utf-8')); stream.flush(); os.fsync(stream.fileno())
            os.link(stage,target)  # exclusive atomic publication; retained stage is immutable
        return {'commit':record,'commit_path':str(target),'candidate':candidate}
