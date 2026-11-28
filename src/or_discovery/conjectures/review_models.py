"""Phase 3 closed report/review contracts; numerical review is never proof."""
import copy

from .contracts import _Contract
from . import validation as v
from .generation_models import (ConjectureCandidate, candidate_hash, secret_present,
                                RECORD_TYPES, record_ref)

CHECKS=('structure','mathematical_expression','assumption_completeness','quantifiers',
        'evidence_consistency','counterexample_conflict','model_compatibility',
        'coverage_and_precision','provenance_and_freshness')
WEIGHTS=dict(zip(CHECKS,(10,15,10,10,10,20,10,10,5)))
REVIEW_TYPES=RECORD_TYPES|{'conjecture_critic_report','conjecture_human_review'}
ACTIVE={'draft','generated','schema_validated','critic_reviewed','human_reviewed'}
ACKNOWLEDGEMENT='numerical_evidence_is_not_proof'


def validate_ref(ref,kind=None):
    v._obj(ref,{'record_type','record_id','content_sha256'},'RecordRef')
    v._enum(ref['record_type'],REVIEW_TYPES,'record type')
    if kind is not None: v._literal(ref['record_type'],kind,'record type')
    v._uuid(ref['record_id'],'record id'); v._sha(ref['content_sha256'],'record hash')


def version_ref(candidate):
    p=candidate['payload']
    return {key:p[key] for key in ('conjecture_id','version','candidate_content_hash')}


def validate_version(ref):
    v._obj(ref,{'conjecture_id','version','candidate_content_hash'},'VersionRef')
    v._uuid(ref['conjecture_id'],'conjecture id'); v._literal(ref['version'],1,'version')
    v._sha(ref['candidate_content_hash'],'candidate content hash')


def validate_projection(record):
    v.validate_envelope(record,record_type='conjecture_candidate')
    p=record['payload']; status=p['status']
    if status in {'draft','generated','schema_validated'}: return ConjectureCandidate.from_dict(record)
    v._enum(status,{'critic_reviewed','human_reviewed','rejected'},'Phase 3 projection state')
    v._integer(p['as_of_event_seq'],'event sequence',3,100000)
    normalized=copy.deepcopy(record)
    normalized['payload']['status']='generated' if status=='rejected' else 'schema_validated'
    normalized['payload']['as_of_event_seq']=2 if status=='rejected' else 3
    normalized['content_sha256']=v.canonical_hash({k:x for k,x in normalized.items() if k!='content_sha256'})
    ConjectureCandidate.from_dict(normalized)
    if p['candidate_content_hash']!=candidate_hash(p): raise ValueError('Review changed candidate content.')
    return record


class ReviewedCandidate(_Contract): _validate=staticmethod(validate_projection)


def validate_critic(record):
    v.validate_envelope(record,record_type='conjecture_critic_report')
    p=v._obj(record['payload'],{'critic_report_id','candidate','bundle_ref','checks','findings','verdict',
        'recommendation','counterexample_result_ref','critic_version','critic_source_hash','method',
        'advisory_generation_run_ref','evidence_level','formal_verification'},'CriticReport')
    v._literal(p['critic_report_id'],record['record_id'],'critic id'); validate_version(p['candidate'])
    validate_ref(p['bundle_ref'],'evidence_bundle'); v._obj(p['checks'],CHECKS,'critic checks')
    ids=set()
    for f in v._array(p['findings'],'findings',maximum=1000):
        v._obj(f,{'finding_id','code','severity','ast_path','evidence_ref_ids','message','recommendation'},'Finding')
        for key in ('finding_id','code','message','recommendation'): v._text(f[key],key)
        if f['finding_id'] in ids: raise ValueError('Duplicate finding ID.')
        ids.add(f['finding_id']); v._enum(f['severity'],{'info','warning','error','blocking'},'severity')
        if f['ast_path'] is not None: v._pointer_tokens(f['ast_path'])
        for rid in v._array(f['evidence_ref_ids'],'finding evidence',maximum=100,unique=True): v._refid(rid,'evidence ref')
    used=set()
    for check in p['checks'].values():
        v._obj(check,{'status','finding_ids','reason'},'CheckResult')
        v._enum(check['status'],{'pass','fail','inconclusive','not_applicable'},'check status'); v._text(check['reason'],'check reason')
        for finding in v._array(check['finding_ids'],'check findings',maximum=1000,unique=True):
            if finding not in ids: raise ValueError('Dangling finding.')
            used.add(finding)
    if used!=ids: raise ValueError('Every finding must belong to a check.')
    v._enum(p['verdict'],{'pass_with_limits','needs_revision','reject','inconclusive'},'verdict')
    if p['verdict']=='pass_with_limits' and any(c['status'] in {'fail','inconclusive'} for c in p['checks'].values()):
        raise ValueError('Incomplete/failed checks cannot pass.')
    if p['verdict']=='pass_with_limits' and any(f['severity'] in {'blocking','error'} for f in p['findings']):
        raise ValueError('Blockers cannot pass.')
    v._text(p['recommendation'],'recommendation'); v._text(p['critic_version'],'critic version'); v._sha(p['critic_source_hash'],'critic source hash')
    for key in ('counterexample_result_ref','advisory_generation_run_ref'): v._literal(p[key],None,key)
    v._literal(p['method'],'deterministic_rules','method'); v._literal(p['evidence_level'],'experimentally_observed','evidence level')
    v._literal(p['formal_verification'],False,'formal verification')
    if secret_present(record): raise ValueError('Credential-like data cannot enter a review record.')
    return record


class CriticReport(_Contract): _validate=staticmethod(validate_critic)


def validate_reviewer(value):
    v._obj(value,{'reviewer_id','display_name','authentication','identity_evidence'},'Reviewer')
    for key in ('reviewer_id','display_name'): v._text(value[key],key,limit=200)
    v._literal(value['authentication'],'local_assertion','authentication')
    v._literal(value['identity_evidence'],None,'identity evidence')


def validate_review(record):
    v.validate_envelope(record,record_type='conjecture_human_review')
    p=v._obj(record['payload'],{'human_review_id','reviewer','reviewed_at','candidate','bundle_ref','critic_report_ref',
        'counterexample_result_ref','scope','decision','comments','requested_changes','requested_state_change',
        'policy_version','acknowledgement'},'HumanReviewRecord')
    v._literal(p['human_review_id'],record['record_id'],'human review id'); validate_reviewer(p['reviewer']); v._time(p['reviewed_at'],'reviewed_at')
    validate_version(p['candidate']); validate_ref(p['bundle_ref'],'evidence_bundle'); validate_ref(p['critic_report_ref'],'conjecture_critic_report')
    v._literal(p['counterexample_result_ref'],None,'counterexample result'); v._literal(p['scope'],'review_for_testing','scope')
    v._enum(p['decision'],{'accept','reject','request_changes'},'decision'); v._text(p['comments'],'comments')
    for change in v._array(p['requested_changes'],'requested changes',1 if p['decision']=='request_changes' else 0,100):
        v._obj(change,{'path','comment'},'RequestedChange'); v._pointer_tokens(change['path']); v._text(change['comment'],'change comment')
        if not any(change['path']==path or change['path'].startswith(path+'/') for path in
                   ('/title','/natural_language','/formal_ast','/assumptions','/model_scope','/parameter_domain',
                    '/supporting_evidence','/contradicting_evidence','/uncertainties')):
            raise ValueError('Requested change must locate immutable candidate content, not permissions or status.')
    change=p['requested_state_change']
    if p['decision']=='request_changes': v._literal(change,None,'request changes state')
    else:
        v._obj(change,{'from','to'},'requested state change')
        v._enum(change['from'],ACTIVE,'previous state')
        v._literal(change['to'],'human_reviewed' if p['decision']=='accept' else 'rejected','requested state')
        if p['decision']=='accept' and change['from']!='critic_reviewed': raise ValueError('Acceptance requires critic_reviewed.')
    v._text(p['policy_version'],'policy version'); v._literal(p['acknowledgement'],ACKNOWLEDGEMENT,'acknowledgement')
    if secret_present(record): raise ValueError('Credential-like data cannot be persisted.')
    return record


class HumanReviewRecord(_Contract): _validate=staticmethod(validate_review)


def quality_for(report):
    p=report['payload']; components={key:{'weight':WEIGHTS[key],'status':p['checks'][key]['status'],
        'points':WEIGHTS[key] if p['checks'][key]['status'] in {'pass','not_applicable'} else 0} for key in CHECKS}
    score=sum(c['points'] for c in components.values())
    if any(f['severity']=='blocking' for f in p['findings']): score=min(score,39)
    elif any(c['status']=='inconclusive' for c in p['checks'].values()): score=min(score,59)
    classification=('numerical_conflict' if p['checks']['counterexample_conflict']['status']=='fail' else
                    'invalid' if p['checks']['structure']['status']=='fail' else
                    'ready_for_human_review' if p['verdict']=='pass_with_limits' else
                    'insufficient_evidence' if p['verdict']=='inconclusive' else 'needs_revision')
    return {'schema_version':1,'critic_report_ref':record_ref(report),'candidate':p['candidate'],
        'rubric_version':'nine-check-completeness-v1','components':components,'score':score,
        'classification':classification,'score_interpretation':'rule_completeness_not_probability_of_truth',
        'formal_verification':False,'limitations':['A quality score cannot authorize acceptance or prove a conjecture.']}

