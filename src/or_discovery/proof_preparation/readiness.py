"""Strict proof-handoff permission and source-consistency gate; never writes M4.4."""
import copy
import hashlib
from pathlib import Path

from ..conjectures import validation as v
from ..conjectures.ast import validate_ast,ASTError
from ..conjectures.generation_models import walk
from .models import validate_candidate,version_ref,record_ref,STATUSES
from ..conjectures.refinement.models import validate_versioned_critic
from .models import read

EDGES={(None,'draft'),('draft','generated'),('draft','schema_validated'),('generated','schema_validated'),
    ('schema_validated','critic_reviewed'),('critic_reviewed','human_reviewed'),('human_reviewed','queued_for_counterexample'),
    ('queued_for_counterexample','counterexample_tested'),('counterexample_tested','queued_for_counterexample'),
    ('counterexample_tested','approved_for_proof_handoff')}


def checked_leaf_count(evaluation):
    """Count actual certificate leaves; empty quantified domains contribute zero."""
    certificates=evaluation.get('certificates',[])
    def count(cert,depth=0):
        if depth>64: raise ValueError('Certificate depth exceeded')
        if cert is None: return 1
        if isinstance(cert,int): cert=certificates[cert]
        if 'quantifier' in cert: return sum(count(case['child'],depth+1) for case in cert['cases'])
        if 'children' in cert: return sum(count(child,depth+1) for child in cert['children'])
        return 1 if cert.get('truth') is not None else 0
    return count(evaluation['certificate'])


def symbol_catalog(candidate):
    return {b['symbol_id']:{'semantic_key':b['semantic_key'],'definition_ref':b['definition_ref_ids'][0],
        'allowed_calls':{v.canonical_hash(n['arguments']) for _,n in walk(candidate['payload']['formal_ast']['expression'])
            if n['node_type']=='FunctionApplication' and n['function_id']==b['symbol_id']}}
        for b in candidate['payload']['model_scope']['semantic_bindings']}


def authorization_fingerprint(snapshot):
    return v.canonical_hash({'candidate':version_ref(snapshot['candidate']),'head':snapshot['head_candidate'],
        'event_tip':snapshot['events'][-1]['content_sha256'] if snapshot['events'] else None,
        'critics':[record_ref(r) for r in snapshot['critic_reports']],
        'counterexamples':[{k:x for k,x in r['payload'].items()} for r in snapshot['counterexample_results']],
        'reviews':[record_ref(r) for r in snapshot['human_reviews']],'evidence':snapshot['evidence'],
        'source_context':snapshot.get('source_context'),'fixture_only':snapshot['fixture_only']})


class ProofReadinessValidator:
    def __init__(self,registry): self.registry=registry

    def inspect(self,project_id,conjecture_id,version):
        v._uuid(project_id,'project'); v._uuid(conjecture_id,'conjecture'); v._integer(version,'version',1,128)
        try:
            snapshot=self.registry.snapshot(project_id,conjecture_id,version)
            return self.validate(snapshot['candidate'],snapshot,snapshot['evidence'])
        except (ValueError,KeyError,TypeError,OSError):
            return v.make_record('proof_readiness_report',project_id,{'status':'blocked','candidate':{'conjecture_id':conjecture_id,'version':version,'candidate_content_hash':None},
                'findings':[{'code':'registry_or_version_unavailable','severity':'blocking','category':'permission'}],
                'source_context':None,'source_context_hash':None,'fixture_only':False,'observation_taint':None,'formal_verification':False})

    def validate(self,candidate,registry,evidence):
        findings=[]; p=candidate['payload']; project=candidate['project_id']; taint=None
        def issue(code,category='permission',severity='blocking'): findings.append({'code':code,'severity':severity,'category':category})
        try: validate_candidate(candidate)
        except (ValueError,TypeError,KeyError): issue('candidate_contract_or_content_hash_invalid')
        if p['status']!='approved_for_proof_handoff': issue('state_not_approved_for_proof_handoff')
        if registry['head_candidate']!=version_ref(candidate): issue('candidate_not_current_head')
        if evidence['bundle_ref']!=p['bundle_ref']: issue('evidence_bundle_mismatch')
        for key in ('model_scope','parameter_domain'):
            if evidence[key+'_hash']!=v.canonical_hash(p[key]): issue(key+'_hash_mismatch')
        if not evidence['source_manifest']: issue('required_source_manifest_missing','freshness')
        try:
            from ..conjectures.paths import SourcePolicy
            for ref in evidence['source_manifest']:
                policy=SourcePolicy([str(Path(ref['path']).parent)],[str(Path(ref['path']).parent)],None)
                if hashlib.sha256(policy.read(ref['path'])).hexdigest()!=ref['file_sha256']: issue('required_source_changed','freshness')
        except (ValueError,OSError,KeyError): issue('required_source_unavailable','freshness')
        critic=registry['critic_reports'][-1] if registry['critic_reports'] else None
        ce=registry['counterexample_results'][-1] if registry['counterexample_results'] else None
        if critic is None: issue('latest_critic_missing')
        else:
            try:
                validate_versioned_critic(critic)
                cp=critic['payload']
                if critic['project_id']!=project or cp['candidate']!=version_ref(candidate): issue('critic_version_or_project_mismatch')
                if cp['verdict']!='pass_with_limits' or any(c['status'] not in {'pass','not_applicable'} for c in cp['checks'].values()) or any(f['severity'] in {'blocking','error'} for f in cp['findings']): issue('critic_blocking_or_unresolved')
            except (ValueError,KeyError,TypeError): issue('critic_contract_invalid')
        if ce is None: issue('latest_counterexample_result_missing')
        else:
            try:
                v.validate_envelope(ce,record_type='proof_counterexample_view'); q=ce['payload']
                if ce['project_id']!=project or q['candidate']!=version_ref(candidate) or q['bundle_ref']!=p['bundle_ref']: issue('counterexample_target_mismatch')
                if q['outcome']!='none_on_tested_domain' or q['error'] is not None: issue('counterexample_not_clear')
                if q['complete'] is not True: issue('counterexample_search_incomplete')
                if type(q['checked_point_count']) is not int or q['checked_point_count']<=0: issue('counterexample_zero_or_unknown_coverage')
                artifact=q['source_artifact']
                if artifact not in evidence['source_manifest']: issue('counterexample_source_not_in_manifest')
                original=read(artifact['path'])
                if registry['fixture_only'] and 'certificate' in original:
                    evaluations=[original]
                else:
                    from ..conjectures.refinement.analysis import verify_search
                    if not verify_search(artifact['path'])['valid']: raise ValueError('Invalid search lineage')
                    evaluations=[read(item['evaluation_artifact']['path']) for item in original['payload']['evaluations']]
                actual=sum(checked_leaf_count(e) for e in evaluations)
                if actual<=0 or actual!=q['checked_point_count'] or any(e['truth'] is not True or e['complete'] is not True for e in evaluations):
                    issue('counterexample_effective_coverage_not_confirmed')
                if q['unresolved_conflicts']!=0: issue('unresolved_numerical_conflict')
                for key,expected in [('target_ast_hash',v.canonical_hash(p['formal_ast'])),('model_scope_hash',v.canonical_hash(p['model_scope'])),
                    ('parameter_domain_hash',v.canonical_hash(p['parameter_domain'])),('assumptions_hash',v.canonical_hash(p['assumptions']))]:
                    if q[key]!=expected: issue('counterexample_semantics_hash_mismatch')
            except (ValueError,KeyError,TypeError): issue('counterexample_contract_invalid')
        review=registry['human_reviews'][-1] if registry['human_reviews'] else None
        if review is None or review['payload'].get('scope')!='proof_handoff' or review['payload'].get('decision')!='accept': issue('proof_handoff_acceptance_missing')
        else:
            try:
                v.validate_envelope(review,record_type='conjecture_human_review'); rp=review['payload']
                if review['project_id']!=project or rp['candidate']!=version_ref(candidate) or rp['bundle_ref']!=p['bundle_ref']: issue('handoff_review_version_project_or_bundle_mismatch')
                if critic is None or rp['critic_report_ref']!=record_ref(critic): issue('handoff_review_not_latest_critic')
                if ce is None or rp['counterexample_result_ref']!=record_ref(ce): issue('handoff_review_not_latest_counterexample_result')
                if rp['acknowledgement']!='numerical_evidence_is_not_proof' or rp['reviewer']['authentication'] not in {'local_assertion','verified_identity'}: issue('handoff_review_identity_or_acknowledgement_invalid')
                if rp['requested_state_change']!={'from':'counterexample_tested','to':'approved_for_proof_handoff'}: issue('handoff_review_transition_invalid')
            except (ValueError,KeyError,TypeError): issue('handoff_review_contract_invalid')
        previous=None; states={}
        try:
            for seq,event in enumerate(registry['events'],1):
                v.validate_envelope(event,record_type='conjecture_state_transition'); ep=event['payload']; number=ep['version']
                if event['project_id']!=project or ep['conjecture_id']!=p['conjecture_id'] or ep['sequence']!=seq or ep['previous_event_sha256']!=previous or ep['expected_previous_sequence']!=seq-1: raise ValueError('Broken event chain')
                pair=(ep['from'],ep['to'])
                if pair not in EDGES and ep['to'] not in {'refined','rejected'}: raise ValueError('Illegal proof lifecycle jump')
                if ep['from']!=states.get(number): raise ValueError('Broken version state predecessor')
                states[number]=ep['to']; previous=event['content_sha256']
            final=registry['events'][-1]['payload']
            if final['version']!=p['version'] or final['sequence']!=p['as_of_event_seq'] or final['to']!=p['status'] or final['candidate_content_hash']!=p['candidate_content_hash']: issue('state_projection_or_version_mismatch')
            if p['status']=='approved_for_proof_handoff' and (review is None or record_ref(review) not in final['guard_record_refs'] or final['actor']['kind']!='human'): issue('handoff_event_not_bound_to_human_review')
        except (ValueError,KeyError,TypeError,IndexError): issue('lifecycle_event_chain_invalid')
        try:
            typed=validate_ast(p['formal_ast'],sources=evidence['source_records'],catalog=symbol_catalog(candidate)); taint=typed['observation_taint']
            if taint: issue('observational_ast_requires_exact_mathematical_definitions','formalization')
        except ASTError as exc: issue(exc.issue['code'],'unsupported')
        supplied={a['record_id']:a for a in evidence['assumptions']}
        if set(supplied)!={r['record_id'] for r in p['assumptions']}: issue('assumption_records_incomplete','formalization')
        for ref in p['assumptions']:
            a=supplied.get(ref['record_id'])
            if not a or record_ref(a)!=ref or a['project_id']!=project or a['payload'].get('confirmation_status') not in {'source_confirmed','human_confirmed'} or a['payload'].get('formal_ast') is None:
                issue('assumption_not_confirmed_or_formalized','formalization')
        if {r['record_id'] for r in p['assumptions']}!=set(p['model_scope']['assumption_ids']): issue('model_assumption_ids_mismatch','formalization')
        if {b['assumption_id'] for b in p['assumption_bindings']}!=set(supplied): issue('assumption_ast_bindings_incomplete','formalization')
        for binding in p['assumption_bindings']:
            try:
                path=binding['node_path']; subtree=v.resolve_pointer(p['formal_ast'],path)
                parent=v.resolve_pointer(p['formal_ast'],path.rsplit('/',1)[0]); a=supplied[binding['assumption_id']]
                exact=a['payload']['formal_ast']; exact=exact.get('expression',exact)
                if not path.endswith('/antecedent') or parent['node_type']!='Implication' or subtree!=exact or v.canonical_hash(subtree)!=binding['subtree_sha256']:
                    issue('assumption_ast_binding_mismatch','formalization')
            except (ValueError,KeyError,TypeError): issue('assumption_ast_binding_mismatch','formalization')
        for rid in p['model_scope']['configuration_refs']:
            source=evidence['source_records'].get(rid)
            point=next((x for x in p['parameter_domain']['tested_points'] if x['experiment_ref_id']==rid),None)
            if not source or not point or source.get('project_id')!=project or source.get('model_hash')!=point['model_hash'] or source.get('configuration')!=point['configuration']:
                issue('model_scope_source_or_parameter_domain_mismatch')
        if any(f['category']=='freshness' for f in findings): status='stale'
        elif any(f['category']=='permission' for f in findings): status='blocked'
        elif any(f['category']=='unsupported' for f in findings): status='unsupported'
        elif findings: status='needs_formalization'
        else: status='ready_for_preparation'
        return v.make_record('proof_readiness_report',project,{'status':status,'candidate':version_ref(candidate),
            'findings':findings,'source_context':registry.get('source_context'),
            'source_context_hash':authorization_fingerprint(registry),'fixture_only':registry['fixture_only'],'observation_taint':taint,'formal_verification':False})
