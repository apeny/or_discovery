"""TEST ONLY isolated readiness records. Never approves a real registry/version."""
import copy
import json
from pathlib import Path
from uuid import uuid4

from tests.test_conjecture_evidence_sources import copied_case
from or_discovery.storage import write_json_new
from or_discovery.agent_models import now
from or_discovery.experiments.models import calculate_result_hash
from or_discovery.discovery.data import PropertyDataExtractor
from or_discovery.discovery.reports import source_reference
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.ast import integer,variable,quantified,finite_set,NAT
from or_discovery.conjectures.evidence import EvidenceClosureService
from or_discovery.conjectures.patterns import MathematicalPatternMiner
from or_discovery.conjectures.generation_models import candidate_hash,projections,render_ast,record_ref
from or_discovery.conjectures.review_models import CHECKS
from or_discovery.conjectures.counterexample_search.evaluator import SafeASTEvaluator
from or_discovery.proof_preparation.readiness import checked_leaf_count


def expression():
    symbol={'symbol_id':'x','display_name':'TEST ONLY x','kind':'variable','sort':NAT,
        'definition_ref':None,'binding':'quantified','semantic_key':None}
    return {'schema_version':1,'record_type':'mathematical_expression','symbols':[symbol],
        'expression':quantified('ForAll','x',finite_set([integer(0),integer(1)],NAT),
            {'node_type':'Comparison','operator':'eq','left':variable('x'),'right':variable('x')})}


def _replace(value,mapping):
    if isinstance(value,dict): return {k:_replace(x,mapping) for k,x in value.items()}
    if isinstance(value,list): return [_replace(x,mapping) for x in value]
    return mapping.get(value,value) if isinstance(value,str) else value


def fixture(root,ast=None,*,with_assumption=False):
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    request,report,report_path=copied_case(root)
    old_project=report['metadata']['project_id']; project=str(uuid4()); property_id=str(uuid4())
    mapping={old_project:project,report['property_id']:property_id}
    exp_paths=[]
    for source in report['tested_experiments']:
        path=Path(source['source']['record_path']); record=json.loads(path.read_text(encoding='utf-8'))
        mapping[record['experiment_id']]=str(uuid4()); record=_replace(record,mapping)
        record['project_snapshot']['description']='TEST ONLY replicated numeric context for an independent exact arithmetic fixture.'
        record['result_hash']=calculate_result_hash(record)
        new_path=path.parent/(record['experiment_id']+'.json'); write_json_new(new_path,record); exp_paths.append(new_path)
    report=_replace(report,mapping)
    sources=[source_reference(PropertyDataExtractor().from_file(path)) for path in exp_paths]
    report['tested_experiments']=sources; report['tested_parameter_domain']['points']=copy.deepcopy(sources)
    report['metadata']['fixture_origin']='TEST ONLY, not new numerical research or a real user approval.'
    new_report=report_path.parent/(property_id+'.json'); write_json_new(new_report,report)
    request.update(project_id=project,property_ids=[property_id])
    collected=EvidenceClosureService().collect(request); bundle=collected['bundle']; bundle_path=Path(collected['bundle_path'])
    pattern=MathematicalPatternMiner().mine(bundle_path,{})[0].to_dict()
    ast=copy.deepcopy(ast or expression()); variables,quantifiers,conclusion=projections(ast)
    cid=str(uuid4()); scope=copy.deepcopy(pattern['payload']['model_scope'])
    assumptions=[]; bindings=[]
    if with_assumption:
        aid=str(uuid4()); scope['assumption_ids']=[aid]
        antecedent=ast['expression']['body']['antecedent']; path='/expression/body/antecedent'
        ap={'assumption_id':aid,'statement':'TEST ONLY x is nonnegative in the scoped implication.',
            'formal_ast':copy.deepcopy(antecedent),'category':'model','source_ref_ids':[],
            'source_claim_locator':None,'confirmation_status':'human_confirmed','confirmation_record_ref':None,
            'introduced_by':'human','model_scope_hash':v.canonical_hash(scope),'limitations':['TEST ONLY synthetic confirmed assumption, not a user review.']}
        ap['assumption_content_hash']=v.canonical_hash({k:ap[k] for k in ('statement','formal_ast','category','source_ref_ids','source_claim_locator','model_scope_hash')})
        assumptions=[v.make_record('mathematical_assumption',project,ap,aid)]
        bindings=[{'assumption_id':aid,'node_path':path,'subtree_sha256':v.canonical_hash(antecedent)}]
    p={'conjecture_id':cid,'title':'TEST ONLY independent exact arithmetic goal','natural_language':render_ast(ast),
        'mathematical_statement':render_ast(ast),'formal_ast':ast,'variables':variables,'quantifiers':quantifiers,
        'assumptions':[record_ref(a) for a in assumptions],'assumption_bindings':bindings,'conclusion':conclusion,'model_scope':scope,
        'parameter_domain':pattern['payload']['parameter_domain'],'supporting_evidence':bundle['payload']['experiment_refs'],
        'contradicting_evidence':bundle['payload']['counterexample_refs'],'related_theorems':[],
        'bundle_ref':record_ref(bundle),'pattern_refs':[record_ref(pattern)],'generation_run_id':None,'origin':'human',
        'version':1,'parent_version':None,'status':'approved_for_proof_handoff','as_of_event_seq':8,
        'candidate_content_hash':'0'*64,'renderer_version':'finite-ast-text-v1','open_questions':[],
        'uncertainties':['TEST ONLY exact arithmetic; copied inventory data is context, never a definition of this proposition.'],
        'evidence_level':'experimentally_observed','formal_verification':False}
    p['candidate_content_hash']=candidate_hash(p); candidate=v.make_record('conjecture_candidate',project,p)
    version={k:p[k] for k in ('conjecture_id','version','candidate_content_hash')}
    evaluation=SafeASTEvaluator(ast).evaluate()
    eval_path=root/'TEST_ONLY-arithmetic-evaluation.json'; write_json_new(eval_path,evaluation)
    ce=v.make_record('proof_counterexample_view',project,{'candidate':version,'bundle_ref':p['bundle_ref'],
        'outcome':'none_on_tested_domain','complete':evaluation['complete'],'checked_point_count':checked_leaf_count(evaluation),
        'unresolved_conflicts':0,'target_ast_hash':v.canonical_hash(ast),'model_scope_hash':v.canonical_hash(scope),
        'parameter_domain_hash':v.canonical_hash(p['parameter_domain']),'assumptions_hash':v.canonical_hash(p['assumptions']),
        'source_artifact':{'path':str(eval_path),'file_sha256':v.file_sha256(eval_path)},'error':None,'formal_verification':False})
    critic_id=str(uuid4()); critic=v.make_record('conjecture_critic_report',project,{'critic_report_id':critic_id,
        'candidate':version,'bundle_ref':p['bundle_ref'],'checks':{key:{'status':'pass','finding_ids':[],
            'reason':'TEST ONLY legal readiness fixture, not a research Critic conclusion.'} for key in CHECKS},'findings':[],
        'verdict':'pass_with_limits','recommendation':'TEST ONLY independent bounded arithmetic goal.',
        'counterexample_result_ref':record_ref(ce),'critic_version':'TEST_ONLY','critic_source_hash':v.canonical_hash('TEST_ONLY'),
        'method':'deterministic_rules','advisory_generation_run_ref':None,'evidence_level':'experimentally_observed','formal_verification':False},critic_id)
    reviews=[]
    for scope_name in ('review_for_testing','proof_handoff'):
        rid=str(uuid4()); review=v.make_record('conjecture_human_review',project,{'human_review_id':rid,
            'reviewer':{'reviewer_id':'TEST_ONLY_NOT_USER','display_name':'TEST ONLY synthetic reviewer','authentication':'local_assertion','identity_evidence':None},
            'reviewed_at':now(),'candidate':version,'bundle_ref':p['bundle_ref'],'critic_report_ref':record_ref(critic),
            'counterexample_result_ref':record_ref(ce) if scope_name=='proof_handoff' else None,'scope':scope_name,'decision':'accept',
            'comments':'TEST ONLY approval inside isolated fixture; not a real user decision.','requested_changes':[],
            'requested_state_change':{'from':'counterexample_tested' if scope_name=='proof_handoff' else 'critic_reviewed',
                'to':'approved_for_proof_handoff' if scope_name=='proof_handoff' else 'human_reviewed'},
            'policy_version':'TEST_ONLY','acknowledgement':'numerical_evidence_is_not_proof'},rid); reviews.append(review)
    states=['draft','generated','schema_validated','critic_reviewed','human_reviewed','queued_for_counterexample','counterexample_tested','approved_for_proof_handoff']
    events=[]; previous=None
    for i,target in enumerate(states,1):
        guards=[record_ref(reviews[1])] if i==8 else [record_ref(ce)] if i==7 else [record_ref(reviews[0])] if i==5 else [record_ref(critic)] if i==4 else []
        event=v.make_record('conjecture_state_transition',project,{'event_id':str(uuid4()),'conjecture_id':cid,'version':1,
            'candidate_content_hash':p['candidate_content_hash'],'sequence':i,'previous_event_sha256':previous,
            'from':states[i-2] if i>1 else None,'to':target,'actor':{'kind':'human' if i in (5,8) else 'system','identifier':'TEST_ONLY'},
            'reason':'TEST ONLY isolated state chain.','guard_record_refs':guards,'idempotency_key':f'TEST-{i}','expected_previous_sequence':i-1})
        event['payload']['event_id']=event['record_id']; event['content_sha256']=v.canonical_hash({k:x for k,x in event.items() if k!='content_sha256'})
        events.append(event); previous=event['content_sha256']
    sources={r['ref_id']:json.loads(Path(r['artifact']['snapshot_path']).read_text(encoding='utf-8')) for r in bundle['payload']['refs']}
    manifest=[{'path':str(bundle_path),'file_sha256':v.file_sha256(bundle_path)},
        {'path':str(eval_path),'file_sha256':v.file_sha256(eval_path)}]
    for ref in bundle['payload']['refs']:
        for name,hash_name in [('path','file_sha256'),('snapshot_path','snapshot_file_sha256')]:
            item={'path':ref['artifact'][name],'file_sha256':ref['artifact'][hash_name]}
            if item not in manifest: manifest.append(item)
    context=v.make_record('proof_registry_snapshot',project,{'fixture_only':True,'candidate':candidate,'head_candidate':version,
        'events':events,'critic_reports':[critic],'counterexample_results':[ce],'human_reviews':reviews,
        'evidence':{'bundle_ref':p['bundle_ref'],'source_records':sources,'source_refs':bundle['payload']['refs'],
            'source_manifest':manifest,'assumptions':assumptions,'model_scope_hash':v.canonical_hash(scope),
            'parameter_domain_hash':v.canonical_hash(p['parameter_domain'])},'registry_origin':'TEST_ONLY isolated JSON fixture'})
    path=root/'TEST_ONLY-proof-context.json'; write_json_new(path,context)
    return {'path':path,'context':context,'candidate':candidate,'project_id':project,'conjecture_id':cid,'version':1}


def save_changed(data):
    record=data['context']; record['content_sha256']=v.canonical_hash({k:x for k,x in record.items() if k!='content_sha256'})
    # Only a newly constructed temporary test fixture is changed adversarially.
    data['path'].write_text(json.dumps(record,ensure_ascii=False),encoding='utf-8')
