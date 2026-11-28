"""Read-only views over actual M4.4 registries and explicitly isolated fixtures."""
import copy
from pathlib import Path

from ..conjectures import validation as v
from ..conjectures.review_registry import ReviewRegistry
from ..conjectures.refinement.registry import RefinementRegistry
from ..conjectures.critic import CriticContext
from ..conjectures.generation_models import record_ref
from ..conjectures.refinement.analysis import verify_search
from .models import read,version_ref


class SnapshotRegistry:
    def __init__(self,path,*,allow_test_fixture=False):
        self.path=Path(path).absolute(); snapshot=read(self.path)
        v.validate_envelope(snapshot,record_type='proof_registry_snapshot')
        if not allow_test_fixture or snapshot['payload'].get('fixture_only') is not True:
            raise ValueError('Only explicitly acknowledged isolated test snapshots are supported; no approval is granted.')

    def snapshot(self,project,cid,version):
        record=read(self.path); v.validate_envelope(record,record_type='proof_registry_snapshot')
        if record['project_id']!=project: raise ValueError('Different project')
        p=record['payload']; candidate=p['candidate']
        if p.get('fixture_only') is not True or candidate['project_id']!=project: raise ValueError('Fixture scope changed')
        if candidate['payload']['conjecture_id']!=cid or candidate['payload']['version']!=version: raise ValueError('Unknown version')
        result=copy.deepcopy(p); result['source_context']={'kind':'test_snapshot','path':str(self.path),'file_sha256':v.file_sha256(self.path)}
        return result


class ExistingRegistry:
    def __init__(self,root,*,search_run=None):
        self.path=Path(root).absolute(); self.search_run=Path(search_run).absolute() if search_run else None
        if not self.path.exists(): raise FileNotFoundError('Existing registry required; never initialized here.')
        self.overlay=self.path.is_dir()
        if self.overlay and not (self.path/'registry.json').is_file(): raise ValueError('Not a refinement registry')

    def snapshot(self,project,cid,version):
        if self.overlay:
            registry=RefinementRegistry(self.path); registry.validate_originals(project,cid)
            candidate=registry.get_candidate(project,cid,version); head=registry.current(project,cid)
            base=registry.base(project,cid); commits=registry.commits(project,cid)
            original=ReviewRegistry(base['payload']['source_registry_path']); events=copy.deepcopy(base['payload']['events'])
            for entry in commits: events.extend(entry['payload']['events'])
            critic=next((entry['payload']['critic'] for entry in reversed(commits) if entry['payload']['candidate']['payload']['version']==version),None)
            if critic is None: critic=original.latest_critic(project,cid)['report']
            sources=[{'path':str(self.path/'registry.json'),'file_sha256':v.file_sha256(self.path/'registry.json')},
                {'path':str(original.path),'file_sha256':v.file_sha256(original.path)}]
            for path in [registry.folder(project,cid)/'base.json',*[registry.commit_path(project,cid,c['payload']['candidate']['payload']['version']) for c in commits]]:
                sources.append({'path':str(path),'file_sha256':v.file_sha256(path)})
        else:
            original=ReviewRegistry(self.path); candidate=original.get_candidate(project,cid,version)
            head=original.get_candidate(project,cid); events=original.events(project,cid); critic=original.latest_critic(project,cid)['report']
            sources=[{'path':str(self.path),'file_sha256':v.file_sha256(self.path)}]
        evidence={'bundle_ref':candidate['payload']['bundle_ref'],'source_records':{},'source_refs':[],
            'source_manifest':sources,'assumptions':[],'model_scope_hash':v.canonical_hash(candidate['payload']['model_scope']),
            'parameter_domain_hash':v.canonical_hash(candidate['payload']['parameter_domain'])}
        counters=[]
        if self.search_run:
            if not verify_search(self.search_run)['valid']: raise ValueError('Search artifact integrity failed')
            run=read(self.search_run); spec=run['payload']['search_spec']
            if run['project_id']!=project or run['candidate_ref']!=version_ref(candidate): raise ValueError('Search target mismatch')
            manifest=run['payload']['artifact_manifest']
            pattern=read(next(a['path'] for a in manifest if a['kind']=='input_pattern'))
            bundle_path=Path(run['source_hashes']['bundle']['location'])
            context=CriticContext.load(bundle_path,[pattern],approved_source_roots=spec['approved_source_roots'])
            if not context.health['valid'] or context.health['freshness']!='current': raise ValueError('stale original evidence')
            evidence.update(source_records=context.sources,source_refs=list(context.refs.values()))
            evidence['source_manifest'].append({'path':str(bundle_path),'file_sha256':v.file_sha256(bundle_path)})
            for ref in context.refs.values():
                for path_key,hash_key in [('path','file_sha256'),('snapshot_path','snapshot_file_sha256')]:
                    evidence['source_manifest'].append({'path':ref['artifact'][path_key],'file_sha256':ref['artifact'][hash_key]})
            checked=0
            from .readiness import checked_leaf_count
            for entry in run['payload']['evaluations']:
                evaluation=read(entry['evaluation_artifact']['path'])
                if evaluation['truth'] is not None: checked+=checked_leaf_count(evaluation)
            outcome={'no_counterexample_in_tested_domain':'none_on_tested_domain','witness_validated':'numerical_conflict_found',
                'counterexample_found':'inconclusive','failed':'failed'}.get(run['search_status'],'inconclusive')
            counters=[v.make_record('proof_counterexample_view',project,{'candidate':run['candidate_ref'],'bundle_ref':run['bundle_ref'],
                'outcome':outcome,'complete':run['payload']['complete'],'checked_point_count':checked,
                'unresolved_conflicts':run['payload']['witnesses_found'],'target_ast_hash':v.canonical_hash(candidate['payload']['formal_ast']),
                'model_scope_hash':v.canonical_hash(candidate['payload']['model_scope']),
                'parameter_domain_hash':v.canonical_hash(candidate['payload']['parameter_domain']),
                'assumptions_hash':v.canonical_hash(candidate['payload']['assumptions']),
                'source_artifact':{'path':str(self.search_run),'file_sha256':v.file_sha256(self.search_run)},
                'error':run['payload']['errors'] or None,'formal_verification':False},run['record_id'])]
            evidence['source_manifest'].extend([{'path':str(self.search_run),'file_sha256':v.file_sha256(self.search_run)},
                *[{'path':a['path'],'file_sha256':a['file_sha256']} for a in manifest]])
        assumptions=[original.get_record(project,ref) for ref in candidate['payload']['assumptions']]
        evidence['assumptions']=assumptions
        # Phase 3 currently supports review_for_testing only. Reading its real
        # records cannot conjure a proof_handoff review for a v2 overlay.
        reviews=[]
        if version==1:
            with original._connection() as db:
                rows=db.execute('SELECT r.json_text FROM review_decisions d JOIN records r ON r.project_id=d.project_id AND r.record_id=d.review_id WHERE d.project_id=? AND d.conjecture_id=? ORDER BY d.rowid',(project,cid)).fetchall()
            reviews=[v.strict_json_loads(row[0]) for row in rows]
        return {'fixture_only':False,'candidate':candidate,'head_candidate':version_ref(head),'events':events,
            'critic_reports':[critic],'counterexample_results':counters,'human_reviews':reviews,'evidence':evidence,
            'registry_origin':'Existing M4.4 read-only registry; no state transitions or approvals added.',
            'source_context':{'kind':'existing_registry','path':str(self.path),'search_run':str(self.search_run) if self.search_run else None}}
