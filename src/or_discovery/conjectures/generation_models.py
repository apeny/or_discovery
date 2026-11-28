"""Phase 2 closed contracts, AST projections and a non-executing renderer."""
import copy
import re

from .contracts import _Contract
from . import validation as v
from .ast import validate_ast

RECORD_TYPES={'evidence_bundle','pattern_candidate','mathematical_assumption','conjecture_candidate',
              'conjecture_generation_run','conjecture_state_transition'}
ASSUMPTION_CATEGORIES={'model_definition','distribution','feasibility','parameter_condition',
                      'quantifier_domain','numerical_precision','proposed_restriction'}
SECRET=re.compile(r'(?i)(?:\bsk-[A-Za-z0-9_-]{12,}|\bBearer\s+[^\s"\u0027,}]{8,}|'
                  r'(?:api[_-]?key|authorization|access[_-]?token)\s*["\u0027]?\s*[:=]\s*["\u0027]?[^\s"\u0027,}]{8,})')


def secret_present(value):
    if isinstance(value,str): return bool(SECRET.search(value))
    if isinstance(value,dict): return any(secret_present(k) or secret_present(x) for k,x in value.items())
    if isinstance(value,list): return any(secret_present(x) for x in value)
    return False


def sanitized(text): return SECRET.sub('[REDACTED]',text)


def record_ref(record):
    return {key:record[key] for key in ('record_type','record_id','content_sha256')}


def validate_record_ref(ref,kind=None):
    v._obj(ref,{'record_type','record_id','content_sha256'},'RecordRef')
    v._enum(ref['record_type'],RECORD_TYPES,'record_type')
    if kind: v._literal(ref['record_type'],kind,'reference type')
    v._uuid(ref['record_id'],'record_id'); v._sha(ref['content_sha256'],'record hash')


def safe_error(code,stage,retryable=False):
    # Messages are fixed host text, never exception/provider body interpolation.
    return {'code':code,'stage':stage,'retryable':retryable,
            'safe_message':'Phase 2 '+stage+' validation did not complete; inspect the safe audit code.'}


def validate_error(error):
    v._obj(error,{'code','stage','retryable','safe_message'},'SafeError')
    for key in ('code','safe_message'): v._text(error[key],key)
    v._enum(error['stage'],{'collect','mine','prompt','provider','parse','schema','references','critic','registry','counterexample','refinement'},'error stage')
    if type(error['retryable']) is not bool: raise ValueError('retryable must be bool.')


def walk(node,path='/expression'):
    if isinstance(node,dict):
        if 'node_type' in node: yield path,node
        for key,value in node.items():
            if isinstance(value,dict): yield from walk(value,path+'/'+key)
            elif isinstance(value,list):
                for i,item in enumerate(value): yield from walk(item,path+'/'+key+'/'+str(i))


def projections(ast):
    variables=[copy.deepcopy(s) for s in ast['symbols'] if s['kind']=='variable']
    quantifiers=[{'node_path':path,'binder_id':node['binder_id'],'quantifier':node['node_type'],
                  'symbol_id':node['symbol_id'],'domain_ast_hash':v.canonical_hash(node['domain'])}
                 for path,node in walk(ast['expression']) if node['node_type'] in {'ForAll','Exists'}]
    path='/expression'; node=ast['expression']
    while node['node_type'] in {'ForAll','Exists'}:
        path+='/body'; node=node['body']
    if node['node_type']=='Implication': path+='/consequent'; node=node['consequent']
    return variables,quantifiers,{'node_path':path,'subtree_sha256':v.canonical_hash(node)}


RENDERER_VERSION='finite-ast-text-v1'


def render_ast(ast):
    def render(n):
        k=n['node_type']
        if k=='Variable': return n['symbol_id']
        if k=='Constant':
            if n['kind']=='rational': return n['numerator']+'/'+n['denominator']
            return str(n['value']).lower()
        if k in {'ForAll','Exists'}:
            return ('forall' if k=='ForAll' else 'exists')+' '+n['symbol_id']+' in '+render(n['domain'])+': ('+render(n['body'])+')'
        if k=='FiniteSet': return '{'+', '.join(render(x) for x in n['elements'])+'}'
        if k=='Tuple': return '('+', '.join(render(x) for x in n['items'])+')'
        if k in {'Addition','Multiplication'}:
            return '('+(' + ' if k=='Addition' else ' * ').join(render(x) for x in n['terms' if k=='Addition' else 'factors'])+')'
        if k=='Subtraction': return '('+render(n['left'])+' - '+render(n['right'])+')'
        if k in {'Comparison','Inequality'}:
            return '('+render(n['left'])+' '+{'eq':'=','ne':'!=','lt':'<','le':'<=','gt':'>','ge':'>='}[n['operator']]+' '+render(n['right'])+')'
        if k=='Implication': return '('+render(n['antecedent'])+' => '+render(n['consequent'])+')'
        if k in {'LogicalAnd','LogicalOr'}: return '('+(' and ' if k=='LogicalAnd' else ' or ').join(render(x) for x in n['operands'])+')'
        if k=='FunctionApplication': return n['function_id']+'('+', '.join(render(x) for x in n['arguments'])+')'
        if k=='IndexedVariable': return render(n['base'])+'['+render(n['index'])+']'
        if k=='SetMembership': return '('+render(n['element'])+' in '+render(n['set'])+')'
        raise ValueError('Unsupported renderer node.')
    result=render(ast['expression']); v._text(result,'mathematical statement')
    return result


def _refs(items,label,kind=None,maximum=100):
    for ref in v._array(items,label,maximum=maximum,unique=True): validate_record_ref(ref,kind)


def _ids(items,label,maximum=1000):
    for rid in v._array(items,label,maximum=maximum,unique=True): v._refid(rid,label)


def candidate_hash(payload):
    return v.canonical_hash({k:x for k,x in payload.items() if k not in {'status','as_of_event_seq','candidate_content_hash'}})


def validate_scope(scope,domain):
    v._obj(scope,{'scope_kind','model_id','model_versions','model_hashes','definition_ref_ids','configuration_refs',
                 'assumption_ids','semantic_bindings','precision','scope_status'},'ModelScope')
    v._enum(scope['scope_kind'],{'single_model','explicit_model_family'},'scope kind'); v._text(scope['model_id'],'model id')
    for text in v._array(scope['model_versions'],'versions',1,16,unique=True): v._text(text,'version')
    for sha in v._array(scope['model_hashes'],'model hashes',1,100,unique=True): v._sha(sha,'model hash')
    if scope['scope_kind']=='single_model' and len(scope['model_hashes'])!=1: raise ValueError('Single model has multiple hashes.')
    _ids(scope['definition_ref_ids'],'definition refs',100); _ids(scope['configuration_refs'],'configuration refs',100)
    if not scope['definition_ref_ids'] or not scope['configuration_refs']: raise ValueError('Model sources are required.')
    for aid in v._array(scope['assumption_ids'],'assumption ids',maximum=100,unique=True): v._uuid(aid,'assumption id')
    v._enum(scope['scope_status'],{'resolved','unresolved'},'scope status')
    seen=set()
    for b in v._array(scope['semantic_bindings'],'semantic bindings',1,128):
        v._obj(b,{'symbol_id','semantic_key','definition_ref_ids','parameter_path','bound_value'},'SemanticBinding')
        if b['symbol_id'] in seen: raise ValueError('Duplicate semantic binding.')
        seen.add(b['symbol_id']); v._text(b['symbol_id'],'symbol id'); v._text(b['semantic_key'],'semantic key')
        _ids(b['definition_ref_ids'],'semantic refs',16)
        if not b['definition_ref_ids'] or not set(b['definition_ref_ids'])<=set(scope['definition_ref_ids']): raise ValueError('Unbound model definition.')
        if b['parameter_path'] is not None: raise ValueError('Additional symbolic parameters are unsupported in Phase 2.')
        v._json_tree(b['bound_value'])
    precision=v._obj(scope['precision'],{'semantics','source_tolerances','comparison_tolerance','certified_error_bound'},'Precision')
    v._literal(precision['semantics'],'binary64_observation','precision semantics'); v._literal(precision['certified_error_bound'],False,'error bound')
    def tolerance(x):
        if type(x) not in (int,float) or not 0<=x<=.01: raise ValueError('Invalid tolerance.')
    tolerance(precision['comparison_tolerance'])
    exps={p['experiment_ref_id']:{'binding':{'model_hash':p['model_hash']}} for p in domain['tested_points']}
    v._validate_domain(domain,exps)
    if set(exps)!=set(scope['configuration_refs']) or set(scope['model_hashes'])!={p['model_hash'] for p in domain['tested_points']}: raise ValueError('Model/parameter identities differ.')
    source_refs=[]
    for item in v._array(precision['source_tolerances'],'source tolerances',1,100):
        v._obj(item,{'experiment_ref_id','absolute_tolerance'},'SourceTolerance'); tolerance(item['absolute_tolerance'])
        source_refs.append(item['experiment_ref_id'])
    if len(set(source_refs))!=len(source_refs) or set(source_refs)!=set(exps): raise ValueError('Precision source identity mismatch.')


def validate_candidate(record):
    v.validate_envelope(record,record_type='conjecture_candidate')
    p=v._obj(record['payload'],{'conjecture_id','title','natural_language','mathematical_statement','formal_ast','variables',
        'quantifiers','assumptions','assumption_bindings','conclusion','model_scope','parameter_domain','supporting_evidence',
        'contradicting_evidence','related_theorems','bundle_ref','pattern_refs','generation_run_id','origin','version',
        'parent_version','status','as_of_event_seq','candidate_content_hash','renderer_version','open_questions',
        'uncertainties','evidence_level','formal_verification'},'ConjectureCandidate')
    v._uuid(p['conjecture_id'],'conjecture id'); v._uuid(p['generation_run_id'],'generation run id')
    for key in ('title','natural_language','mathematical_statement'): v._text(p[key],key)
    v._literal(p['origin'],'llm','origin'); v._literal(p['version'],1,'version')
    v._literal(p['parent_version'],None,'parent_version')
    v._enum(p['status'],{'draft','generated','schema_validated'},'Phase 2 status'); v._integer(p['as_of_event_seq'],'event sequence',1,3)
    if p['as_of_event_seq']!={'draft':1,'generated':2,'schema_validated':3}[p['status']]: raise ValueError('Status projection does not match its event sequence.')
    v._literal(p['evidence_level'],'experimentally_observed','evidence level'); v._literal(p['formal_verification'],False,'formal verification')
    validate_record_ref(p['bundle_ref'],'evidence_bundle'); _refs(p['pattern_refs'],'patterns','pattern_candidate')
    _refs(p['assumptions'],'assumptions','mathematical_assumption'); _ids(p['supporting_evidence'],'supporting evidence')
    _ids(p['contradicting_evidence'],'contradicting evidence',10000); v._literal(p['related_theorems'],[],'unavailable graph theorems')
    validate_scope(p['model_scope'],p['parameter_domain'])
    known={rid:None for rid in set(p['supporting_evidence']+p['contradicting_evidence']+p['model_scope']['definition_ref_ids'])}
    catalog={b['symbol_id']:{'semantic_key':b['semantic_key'],'definition_ref':b['definition_ref_ids'][0]} for b in p['model_scope']['semantic_bindings']}
    validate_ast(p['formal_ast'],sources=known,catalog=catalog,_structure_only=True)
    variables,quantifiers,conclusion=projections(p['formal_ast'])
    v._array(p['variables'],'variables',maximum=128); v._array(p['quantifiers'],'quantifiers',maximum=32)
    if p['variables']!=variables or p['quantifiers']!=quantifiers or p['conclusion']!=conclusion: raise ValueError('AST projections differ.')
    v._literal(p['renderer_version'],RENDERER_VERSION,'renderer version')
    if p['mathematical_statement']!=render_ast(p['formal_ast']): raise ValueError('Rendered statement differs from AST.')
    for binding in v._array(p['assumption_bindings'],'assumption bindings',maximum=100):
        v._obj(binding,{'assumption_id','node_path','subtree_sha256'},'AssumptionBinding')
        v._uuid(binding['assumption_id'],'assumption id'); v._sha(binding['subtree_sha256'],'subtree hash')
        if not isinstance(binding['node_path'],str) or not binding['node_path'].endswith('/antecedent'):
            raise ValueError('Assumption bindings must point to an implication antecedent.')
        parent=v.resolve_pointer(p['formal_ast'],binding['node_path'].rsplit('/',1)[0])
        if parent.get('node_type')!='Implication': raise ValueError('Assumption binding parent is not an implication.')
        if binding['assumption_id'] not in p['model_scope']['assumption_ids'] or v.canonical_hash(v.resolve_pointer(p['formal_ast'],binding['node_path']))!=binding['subtree_sha256']:
            raise ValueError('Assumption binding differs from the actual AST.')
    if {r['record_id'] for r in p['assumptions']}!=set(p['model_scope']['assumption_ids']): raise ValueError('Assumption records and model scope differ.')
    if p['status']=='schema_validated' and {b['assumption_id'] for b in p['assumption_bindings']}!=set(p['model_scope']['assumption_ids']):
        raise ValueError('Unbound assumptions cannot enter schema_validated.')
    for key,minimum in (('open_questions',0),('uncertainties',1)):
        for text in v._array(p[key],key,minimum,100): v._text(text,key)
    if p['candidate_content_hash']!=candidate_hash(p): raise ValueError('Candidate content hash mismatch.')
    return record


class ConjectureCandidate(_Contract): _validate=staticmethod(validate_candidate)


def validate_assumption(record):
    v.validate_envelope(record,record_type='mathematical_assumption')
    p=v._obj(record['payload'],{'assumption_id','statement','formal_ast','category','source_ref_ids','source_claim_locator',
        'confirmation_status','confirmation_record_ref','introduced_by','model_scope_hash','assumption_content_hash','limitations'},'MathematicalAssumption')
    v._literal(p['assumption_id'],record['record_id'],'assumption id'); v._text(p['statement'],'statement')
    v._enum(p['category'],ASSUMPTION_CATEGORIES,'category'); _ids(p['source_ref_ids'],'source refs',32)
    v._literal(p['confirmation_status'],'proposed','confirmation'); v._literal(p['confirmation_record_ref'],None,'confirmation ref')
    v._literal(p['introduced_by'],'generator','introduced_by'); v._literal(p['source_claim_locator'],None,'source claim')
    v._sha(p['model_scope_hash'],'model scope hash')
    if p['formal_ast'] is not None: v._json_tree(p['formal_ast'])
    for text in v._array(p['limitations'],'limitations',maximum=32): v._text(text,'limitation')
    projection={k:p[k] for k in ('statement','formal_ast','category','source_ref_ids','source_claim_locator','model_scope_hash')}
    if p['assumption_content_hash']!=v.canonical_hash(projection): raise ValueError('Assumption content hash mismatch.')
    return record


class MathematicalAssumption(_Contract): _validate=staticmethod(validate_assumption)


def validate_run(record):
    v.validate_envelope(record,record_type='conjecture_generation_run')
    p=v._obj(record['payload'],{'generation_run_id','parent_run_ref','attempt','run_event_seq','previous_run_event_ref',
        'research_question_hash','bundle_ref','pattern_refs','assumption_refs','input_candidate','provider','model_requested',
        'model_returned','prompt_version','prompt_template_sha256','adapter_source_hash','request_payload_sha256','input_artifact',
        'output_artifact','input_summary','output_summary','rendered_ref_ids','omitted_ref_ids','character_budget','usage','status',
        'started_at','completed_at','error','candidate_versions','formal_verification'},'GenerationRun')
    v._uuid(p['generation_run_id'],'run id'); v._integer(p['attempt'],'attempt',1,3); v._integer(p['run_event_seq'],'run seq',1,2)
    for key in ('parent_run_ref','previous_run_event_ref'):
        if p[key] is not None: validate_record_ref(p[key],'conjecture_generation_run')
    validate_record_ref(p['bundle_ref'],'evidence_bundle'); _refs(p['pattern_refs'],'pattern refs','pattern_candidate')
    if not p['pattern_refs']: raise ValueError('A run requires a pattern.')
    _refs(p['assumption_refs'],'assumption refs','mathematical_assumption'); v._literal(p['input_candidate'],None,'input candidate')
    v._enum(p['provider'],{'mock','openai-compatible'},'provider')
    for key in ('model_requested','prompt_version','input_summary'): v._text(p[key],key)
    for key in ('research_question_hash','prompt_template_sha256','adapter_source_hash','request_payload_sha256'): v._sha(p[key],key)
    for key in ('model_returned','output_summary'): v._fact(p[key],key)
    v.validate_artifact(p['input_artifact'])
    if p['output_artifact'] is not None: v.validate_artifact(p['output_artifact'])
    _ids(p['rendered_ref_ids'],'rendered refs',12000); _ids(p['omitted_ref_ids'],'omitted refs',12000)
    if not p['rendered_ref_ids'] or set(p['rendered_ref_ids'])&set(p['omitted_ref_ids']): raise ValueError('Invalid visible references.')
    v._obj(p['character_budget'],{'max_total','max_per_source','actual_total'},'character budget')
    for key in ('max_total','max_per_source'): v._integer(p['character_budget'][key],key,1,1000000)
    v._integer(p['character_budget']['actual_total'],'actual_total')
    v._obj(p['usage'],{'input_tokens','output_tokens','reported_by_provider'},'usage')
    for key in ('input_tokens','output_tokens'):
        if p['usage'][key] is not None: v._integer(p['usage'][key],key)
    if type(p['usage']['reported_by_provider']) is not bool: raise ValueError('Usage provenance must be bool.')
    v._enum(p['status'],{'started','completed','output_invalid','provider_failed','budget_failed'},'run status')
    if p['status']!='budget_failed' and p['character_budget']['actual_total']>p['character_budget']['max_total']:
        raise ValueError('A model call cannot exceed the serialized-message budget.')
    v._time(p['started_at'],'started_at')
    if p['completed_at'] is not None: v._time(p['completed_at'],'completed_at')
    if p['error'] is not None: validate_error(p['error'])
    for version in v._array(p['candidate_versions'],'candidate versions',maximum=20):
        v._obj(version,{'conjecture_id','version','candidate_content_hash'},'VersionRef')
        v._uuid(version['conjecture_id'],'conjecture id'); v._literal(version['version'],1,'version'); v._sha(version['candidate_content_hash'],'candidate hash')
    v._literal(p['formal_verification'],False,'formal verification')
    if p['status']=='started':
        if p['run_event_seq']!=1 or p['previous_run_event_ref'] is not None or p['completed_at'] is not None or p['error'] is not None or p['candidate_versions']: raise ValueError('Started event is not terminal.')
    else:
        if p['completed_at'] is None: raise ValueError('Terminal run needs completed_at.')
        if p['run_event_seq']==1 and p['status']!='budget_failed': raise ValueError('Only budget failure may be terminal first event.')
        if p['run_event_seq']==2 and p['previous_run_event_ref'] is None: raise ValueError('Outcome must reference start event.')
        if p['status']=='completed' and (p['error'] is not None or not p['candidate_versions']): raise ValueError('Completed run must have candidates.')
        if p['status']!='completed' and (p['error'] is None or p['candidate_versions']): raise ValueError('Failed run cannot have candidates.')
    return record


class GenerationRun(_Contract): _validate=staticmethod(validate_run)

