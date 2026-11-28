"""Strict Phase 4A contracts, independent of frozen lifecycle/result contracts."""
from ...conjectures import validation as v
from ..contracts import _Contract
from ..generation_models import secret_present
from ..review_models import validate_ref, validate_version

STATUSES={'counterexample_found','witness_validated','no_counterexample_in_tested_domain',
          'inconclusive','unsupported','stale','failed'}
SPEC_KEYS={'schema_version','candidate_id','project_id','bundle_ref','pattern_ref','search_mode',
    'variable_domains','parameter_domains','period_scope','numerical_tolerance','max_evaluations',
    'max_solver_runs','timeout_seconds','random_seed','stop_on_first_witness','authorization',
    'approved_source_roots','extension_acknowledged'}
COMMON={'schema_version','record_type','record_id','project_id','candidate_ref','bundle_ref','pattern_ref',
        'search_spec_hash','model_hash','search_domain_hash','source_hashes','result_hash','created_at','search_status','payload'}


class SearchIssue(ValueError):
    def __init__(self,code,status='failed'):
        self.code=code; self.status=status
        super().__init__(code)


def validate_spec(value):
    v._obj(value,SPEC_KEYS,'SearchSpec'); v._literal(value['schema_version'],1,'schema_version')
    v._uuid(value['candidate_id'],'candidate id'); v._uuid(value['project_id'],'project id')
    validate_ref(value['bundle_ref'],'evidence_bundle'); validate_ref(value['pattern_ref'],'pattern_candidate')
    v._enum(value['search_mode'],{'conjecture_domain','exploratory_extension'},'search mode')
    for key in ('variable_domains','parameter_domains'):
        if type(value[key]) is not dict or len(value[key])>12: raise ValueError('At most 12 explicitly typed finite search axes.')
    for name,domain in value['variable_domains'].items():
        v._text(name,'symbol id',limit=64); v._obj(domain,{'sort','values'},'variable domain')
        v._array(domain['values'],'finite values',maximum=1024,unique=True)
    for name,values in value['parameter_domains'].items():
        v._text(name,'parameter path',limit=100); v._array(values,'finite parameter values',1,100,unique=True)
    for period in v._array(value['period_scope'],'periods',1,31,unique=True): v._integer(period,'period',0,30)
    tolerance=value['numerical_tolerance']
    if type(tolerance) not in (float,int) or not 0<=tolerance<=.01: raise ValueError('Finite tolerance must be in [0,.01].')
    v._integer(value['max_evaluations'],'max evaluations',1,1000000)
    v._integer(value['max_solver_runs'],'max solver runs',1,100)
    timeout=value['timeout_seconds']
    if type(timeout) not in (float,int) or not 0<timeout<=120: raise ValueError('Timeout must be in (0,120] seconds.')
    if value['random_seed'] is not None and type(value['random_seed']) is not int: raise ValueError('Random seed is an integer or null.')
    for key in ('stop_on_first_witness','extension_acknowledged'):
        if type(value[key]) is not bool: raise ValueError('Search flags must be booleans.')
    auth=v._obj(value['authorization'],{'mode','registry_path','critic_report_ref','human_review_ref'},'search authorization')
    v._enum(auth['mode'],{'human_reviewed','diagnostic_existing_conflict'},'authorization mode')
    v._text(auth['registry_path'],'registry path')
    validate_ref(auth['critic_report_ref'],'conjecture_critic_report')
    if auth['human_review_ref'] is not None: validate_ref(auth['human_review_ref'],'conjecture_human_review')
    for root in v._array(value['approved_source_roots'],'approved roots',1,32,unique=True): v._text(root,'approved root')
    if value['search_mode']=='exploratory_extension' and not value['extension_acknowledged']:
        raise ValueError('Exploratory extension requires an explicit acknowledgement.')
    if secret_present(value): raise ValueError('Credential-like search inputs cannot be persisted.')
    return value


class SearchSpec(_Contract): _validate=staticmethod(validate_spec)


def validate_search_record(record):
    v._obj(record,COMMON,'Phase 4A record'); v._literal(record['schema_version'],1,'schema version')
    v._enum(record['record_type'],{'counterexample_search_run','counterexample_witness','counterexample_search_audit'},'record type')
    for key in ('record_id','project_id'): v._uuid(record[key],key)
    validate_version(record['candidate_ref']); validate_ref(record['bundle_ref'],'evidence_bundle'); validate_ref(record['pattern_ref'],'pattern_candidate')
    for key in ('search_spec_hash','search_domain_hash','result_hash'): v._sha(record[key],key)
    if record['model_hash']!='unknown': v._sha(record['model_hash'],'model hash')
    v._time(record['created_at'],'created_at'); v._enum(record['search_status'],STATUSES,'search status')
    if type(record['source_hashes']) is not dict or type(record['payload']) is not dict: raise ValueError('Invalid record metadata.')
    v._json_tree(record)
    if record['payload'].get('formal_verification') is not False: raise ValueError('Numerical search never formally verifies a theorem.')
    if record['result_hash']!=v.canonical_hash({k:x for k,x in record.items() if k!='result_hash'}): raise ValueError('Search record content hash mismatch.')
    return record


class CounterexampleSearchRun(_Contract): _validate=staticmethod(validate_search_record)
class CounterexampleWitness(_Contract): _validate=staticmethod(validate_search_record)
class SearchAuditReport(_Contract): _validate=staticmethod(validate_search_record)

