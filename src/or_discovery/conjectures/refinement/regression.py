"""Version-aware bridge to the unchanged Critic rules and Phase 4A engine.

Automated regression is a separate, narrowly scoped controller capability. It
never creates a HumanReviewRecord or labels an automatically tested version as
human_reviewed. The old search entry still enforces its original v1 policy.
"""
import copy
import hashlib
from pathlib import Path
from uuid import uuid4

from ...agent_models import now
from .. import validation as v
from ..critic import ConjectureCritic
from ..generation_models import record_ref
from ..review_models import quality_for
from ..counterexample_search.search import CounterexampleSearchService
from ..counterexample_search.models import validate_spec, SearchIssue
from ..paths import SourcePolicy
from .models import (validate_versioned_candidate, validate_versioned_critic, validate_versioned_search,
    validation_view, version_ref, rehash)
from .analysis import read, verify_search, CounterexampleAnalyzer, RestrictionCatalog
from .registry import RefinementRegistry


def witness_membership(candidate,analysis):
    root=candidate['payload']['formal_ast']['expression']; name=root['symbol_id']
    domain={int(n['value']) for n in root['domain']['elements']}; result=[]
    for witness in analysis['payload']['witnesses']:
        assignment=witness['assignment']; point=assignment.get(name)
        if type(point) is not int: raise ValueError('Cannot safely decide witness domain membership.')
        result.append({'witness_id':witness['witness_id'],'assignment':assignment,'in_new_domain':point in domain,
            'reason':'Exact finite stencil index membership; model, predicate, quantifiers and tolerance unchanged.',
            'source_artifact':witness['source_artifact'],'formal_verification':False})
    return result


class VersionedCritic:
    def evaluate(self,candidate,data,source_snapshot):
        validate_versioned_candidate(candidate)
        assumptions=[]
        if candidate['payload']['assumptions']:
            source=RefinementRegistry(data['registry_root']).base(candidate['project_id'],candidate['payload']['conjecture_id'])
            from ..review_registry import ReviewRegistry
            reg=ReviewRegistry(source['payload']['source_registry_path'])
            assumptions=[reg.get_record(candidate['project_id'],r) for r in candidate['payload']['assumptions']]
        audited=ConjectureCritic().evaluate(validation_view(candidate),data['context'],assumptions=assumptions)
        report=copy.deepcopy(audited['report']); report['payload']['candidate']=version_ref(candidate)
        report['payload']['counterexample_result_ref']=record_ref(source_snapshot)
        membership=witness_membership(candidate,data['analysis'])
        inside=[m for m in membership if m['in_new_domain']]
        if inside:
            p=report['payload']; finding={'finding_id':'f:'+v.canonical_hash(inside)[:24],
                'code':'validated_search_witness_still_in_refined_domain','severity':'blocking','ast_path':'/expression/domain',
                'evidence_ref_ids':[], 'message':'A retained, independently recomputed numerical witness still belongs to this exact unchanged predicate.',
                'recommendation':'Retain this witness; do not claim the condition resolves the conflict.'}
            p['findings'].append(finding); check=p['checks']['counterexample_conflict']; check['status']='fail'
            check['finding_ids'].append(finding['finding_id']); check['reason']=finding['message']; p['verdict']='reject'
        rehash(report); validate_versioned_critic(report)
        return {'report':report,'quality':quality_for(report),'witness_membership':membership,
            'rule_compatibility_view':{'candidate_version':1,'actual_candidate':version_ref(candidate),'persisted_as_version_one':False}}


class VersionedCounterexampleSearchService(CounterexampleSearchService):
    def _candidate_contract(self,candidate): return validate_versioned_candidate(candidate)

    def _spec_contract(self,spec):
        if spec['authorization']['mode']!='refinement_regression': raise ValueError('This bridge only accepts explicit refinement regression requests.')
        normalized=copy.deepcopy(spec); normalized['authorization']['mode']='diagnostic_existing_conflict'
        validate_spec(normalized)
        if spec['authorization']['human_review_ref'] is not None or spec['search_mode']!='conjecture_domain' or spec['parameter_domains'] or spec['variable_domains'] or spec['extension_acknowledged']:
            raise ValueError('Automatic regression cannot fabricate approval or change the refined domain/model.')
        return copy.deepcopy(spec)

    def _record(self,kind,metadata,status,payload,record_id=None):
        record={'schema_version':1,'record_type':kind,'record_id':record_id or str(uuid4()),
            **metadata,'created_at':now(),'search_status':status,'payload':payload}
        record['result_hash']=v.canonical_hash(record); validate_versioned_search(record); return record

    def _authorize(self,candidate,spec):
        path=Path(spec['authorization']['registry_path']).absolute()
        policy=SourcePolicy(spec['approved_source_roots'],spec['approved_source_roots'],None)
        transaction=read(policy.source(path)); v.validate_envelope(transaction,record_type='refinement_version_transaction')
        registry=RefinementRegistry(transaction['payload']['registry_root']); p=candidate['payload']; project=candidate['project_id']
        if registry.commit_path(project,p['conjecture_id'],p['version'])!=path: raise SearchIssue('regression_commit_path_mismatch','stale')
        registry.validate_originals(project,p['conjecture_id'])
        if registry.current(project,p['conjecture_id'])['payload']!=p: raise SearchIssue('regression_target_not_current','stale')
        stored=transaction['payload']; critic=stored['critic']; validate_versioned_critic(critic)
        if critic['payload']['candidate']!=version_ref(candidate) or record_ref(critic)!=spec['authorization']['critic_report_ref'] or critic['payload']['verdict']!='pass_with_limits':
            raise SearchIssue('regression_requires_exact_passing_critic')
        if stored['policy']!='bounded_refinement_regression_not_human_approval': raise SearchIssue('regression_policy_missing')
        parent_run=stored['source_snapshot']['payload']['search_run_artifact']['path']
        parent=CounterexampleAnalyzer().analyze(parent_run)
        current_catalog={r['restriction_id']:r for r in RestrictionCatalog().build(parent)}
        rules=stored['restrictions']
        if any(current_catalog.get(r['restriction_id'])!=r for r in rules): raise SearchIssue('restriction_basis_changed','stale')
        expected=RestrictionCatalog.apply(parent['candidate']['payload']['formal_ast'],rules)
        if p['formal_ast']!=expected or p['model_scope']!=parent['candidate']['payload']['model_scope'] or p['parameter_domain']!=parent['candidate']['payload']['parameter_domain']:
            raise SearchIssue('regression_is_not_the_validated_finite_restriction')
        return registry,parent['pattern'],path


def verify_versioned_run(run_path):
    result={'valid':False,'errors':[],'formal_verification':False}
    try:
        path=Path(run_path).absolute(); root=path.parent.parent
        if path.parent.name!='search-runs': raise ValueError('Not an isolated run path.')
        policy=SourcePolicy([str(root)],[str(root)],None)
        record=v.strict_json_loads(policy.read(path)); validate_versioned_search(record)
        if record['record_type']!='counterexample_search_run' or path.stem!=record['record_id']: raise ValueError('Run identity mismatch.')
        for ref in record['payload']['artifact_manifest']:
            raw=policy.read(ref['path'])
            if hashlib.sha256(raw).hexdigest()!=ref['file_sha256']: raise ValueError('Changed regression artifact.')
            if ref['kind'] in {'counterexample_witness','search_audit'}:
                child=v.strict_json_loads(raw); validate_versioned_search(child)
                for key in ('project_id','candidate_ref','bundle_ref','pattern_ref','search_spec_hash','search_domain_hash'):
                    if child[key]!=record[key]: raise ValueError('Regression artifact scope mismatch.')
        result.update(valid=True,record_id=record['record_id'],search_status=record['search_status'],
            interpretation='Integrity of version-aware Phase 4A numerical artifacts, not a mathematical proof.')
    except (ValueError,OSError,KeyError,TypeError): result['errors'].append({'code':'regression_artifact_invalid'})
    return result
