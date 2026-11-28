"""Phase 0 version/refinement contracts extended beyond the frozen v1 slice.

Compatibility views exist ONLY to reuse frozen validators/rules. Persisted
candidates and reports always carry their actual version and content hashes.
"""
import copy

from .. import validation as v
from ..generation_models import candidate_hash, record_ref, secret_present, validate_run
from ..review_models import validate_projection, validate_critic
from ..counterexample_search.models import validate_search_record


class RefinementError(ValueError):
    def __init__(self,code,status='output_invalid'):
        self.code=code; self.status=status; super().__init__(code)


def rehash(record):
    record['content_sha256']=v.canonical_hash({k:x for k,x in record.items() if k!='content_sha256'})
    return record


def version_ref(candidate):
    return {k:candidate['payload'][k] for k in ('conjecture_id','version','candidate_content_hash')}


def validate_version(ref):
    v._obj(ref,{'conjecture_id','version','candidate_content_hash'},'VersionRef')
    v._uuid(ref['conjecture_id'],'conjecture id'); v._integer(ref['version'],'version',1,128)
    v._sha(ref['candidate_content_hash'],'candidate hash')


def validation_view(candidate):
    result=copy.deepcopy(candidate); p=result['payload']
    p.update(origin='llm',version=1,parent_version=None,status='schema_validated',as_of_event_seq=3)
    p['candidate_content_hash']=candidate_hash(p)
    return rehash(result)


def validate_versioned_candidate(record):
    if record['payload']['version']==1: return validate_projection(record)
    v.validate_envelope(record,record_type='conjecture_candidate'); p=record['payload']
    v._literal(p['origin'],'refinement','origin'); v._integer(p['version'],'version',2,128)
    validate_version(p['parent_version'])
    if p['parent_version']['conjecture_id']!=p['conjecture_id'] or p['parent_version']['version']!=p['version']-1:
        raise ValueError('Refinement must advance the same conjecture by exactly one version.')
    v._enum(p['status'],{'draft','generated','schema_validated','critic_reviewed'},'refinement state')
    v._integer(p['as_of_event_seq'],'event sequence',4,100000)
    if p['candidate_content_hash']!=candidate_hash(p): raise ValueError('Versioned candidate hash mismatch.')
    validate_projection(validation_view(record))
    if secret_present(record): raise ValueError('Credential-like candidate rejected.')
    return record


def validate_versioned_critic(record):
    v.validate_envelope(record,record_type='conjecture_critic_report'); validate_version(record['payload']['candidate'])
    normalized=copy.deepcopy(record); normalized['payload']['candidate']['version']=1
    normalized['payload']['counterexample_result_ref']=None
    validate_critic(rehash(normalized))
    return record


def validate_generation(record):
    v.validate_envelope(record,record_type='conjecture_generation_run')
    validate_version(record['payload']['input_candidate'])
    normalized=copy.deepcopy(record); normalized['payload']['input_candidate']=None
    for ref in normalized['payload']['candidate_versions']:
        validate_version(ref); ref['version']=1
    validate_run(rehash(normalized)); return record


def validate_refinement(record):
    v.validate_envelope(record,record_type='conjecture_refinement')
    p=v._obj(record['payload'],{'refinement_id','conjecture_id','original_version','new_version','changes','reason','trigger',
        'triggering_record_refs','original_bundle_ref','new_bundle_ref','new_evidence_ref_ids','retained_conflict_ref_ids',
        'generation_run_id','author','new_status'},'RefinementRecord')
    v._literal(p['refinement_id'],record['record_id'],'refinement id')
    for key in ('original_version','new_version'): validate_version(p[key])
    if p['original_version']['conjecture_id']!=p['conjecture_id'] or p['new_version']['conjecture_id']!=p['conjecture_id'] or p['new_version']['version']!=p['original_version']['version']+1:
        raise ValueError('Broken refinement lineage.')
    for change in v._array(p['changes'],'changes',1,100):
        v._obj(change,{'path','before_subtree_hash','after_subtree_hash','change_kind','reason'},'RefinementChange')
        v._pointer_tokens(change['path']); v._text(change['reason'],'reason')
        v._enum(change['change_kind'],{'assumption','quantifier','conclusion','model_scope','parameter_domain','evidence','wording'},'change kind')
        for k in ('before_subtree_hash','after_subtree_hash'):
            if change[k] is not None: v._sha(change[k],k)
    v._literal(p['trigger'],'counterexample','trigger'); v._literal(p['new_status'],'draft','initial status')
    v._text(p['reason'],'reason'); v._uuid(p['generation_run_id'],'generation run')
    v._obj(p['author'],{'kind','identifier'},'author'); v._literal(p['author']['kind'],'system','author')
    v._text(p['author']['identifier'],'author')
    for key in ('retained_conflict_ref_ids','new_evidence_ref_ids'):
        for rid in v._array(p[key],key,maximum=10000,unique=True): v._refid(rid,key)
    for ref in [p['original_bundle_ref'],p['new_bundle_ref'],*v._array(p['triggering_record_refs'],'triggers',1,100)]:
        v._obj(ref,{'record_type','record_id','content_sha256'},'RecordRef'); v._uuid(ref['record_id'],'record id'); v._sha(ref['content_sha256'],'content hash')
    return record


def validate_versioned_search(record):
    # Phase 4A numerical record format is unchanged; VersionRef is now PosInt.
    validate_version(record['candidate_ref'])
    normalized=copy.deepcopy(record); normalized['candidate_ref']['version']=1
    normalized['result_hash']=v.canonical_hash({k:x for k,x in normalized.items() if k!='result_hash'})
    validate_search_record(normalized)
    if record['result_hash']!=v.canonical_hash({k:x for k,x in record.items() if k!='result_hash'}): raise ValueError('Search hash mismatch.')
    return record
