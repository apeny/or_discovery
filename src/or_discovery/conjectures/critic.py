"""Deterministic, conservative checks of saved conjectures and existing evidence.

No general AST interpreter, optimizer, counterexample search, LLM or proof tool.
Only frozen stencil shapes are matched to already saved numerical judgments.
"""
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
from uuid import uuid4

from . import validation as v
from .contracts import EvidenceBundle
from .evidence import EvidenceClosureService
from .paths import SourcePolicy
from .patterns import MathematicalPatternMiner, _experiment_identity
from .ast import validate_ast, VALUE_KEY, EPSILON_KEY
from .generation_models import candidate_hash, projections, render_ast, record_ref, walk
from .review_models import CHECKS, CriticReport, validate_projection, version_ref, quality_for

CRITIC_VERSION='1.0.0'


@dataclass
class CriticContext:
    bundle:dict
    patterns:list
    refs:dict
    sources:dict
    catalog:dict
    health:dict

    @classmethod
    def load(cls,bundle_path,patterns,*,approved_source_roots=()):
        path=Path(bundle_path).absolute(); root=path.parent.parent
        policy=SourcePolicy([str(root)],[str(root)],None)
        bundle=EvidenceBundle.from_dict(v.strict_json_loads(policy.read(path))).to_dict()
        health=EvidenceClosureService().revalidate(path,approved_source_roots=list(approved_source_roots) or None)
        # The original files may be stale; their intact historical snapshots can
        # still be reviewed, with a blocking provenance result.
        miner=MathematicalPatternMiner()
        axes=patterns[0]['payload']['parameter_domain']['varying_axes'] if patterns else []
        mined=miner.mine(path,{'varying_axes':axes})
        fingerprints={p.to_dict()['payload']['pattern_fingerprint'] for p in mined}
        if not patterns or any(p['project_id']!=bundle['project_id'] or p['payload']['bundle_ref']!=record_ref(bundle) or
                               p['payload']['pattern_fingerprint'] not in fingerprints for p in patterns):
            raise ValueError('Critic patterns must resolve to this exact verified Bundle.')
        if v.canonical_hash(v.strict_json_loads(policy.read(path)))!=v.canonical_hash(bundle): raise ValueError('Bundle changed during review.')
        refs={r['ref_id']:r for r in bundle['payload']['refs']}; sources={}
        for rid,ref in refs.items():
            raw=policy.read(ref['artifact']['snapshot_path'])
            if hashlib.sha256(raw).hexdigest()!=ref['artifact']['snapshot_file_sha256']: raise ValueError('Changed evidence snapshot.')
            data=v.strict_json_loads(raw)
            if v.canonical_hash(v.resolve_pointer(data,ref['locator']['json_pointer']))!=ref['selected_payload_sha256']: raise ValueError('Changed source locator.')
            sources[rid]=data
        catalog={}
        for pattern in patterns:
            ast=pattern['payload']['formal_ast']
            if ast is None: continue
            for symbol in ast['symbols']:
                if symbol['kind']=='function': catalog.setdefault(symbol['symbol_id'],{
                    'definition_ref':symbol['definition_ref'],'semantic_key':symbol['semantic_key'],'allowed_calls':set()})
            for _,node in walk(ast['expression']):
                if node['node_type']=='FunctionApplication': catalog[node['function_id']]['allowed_calls'].add(v.canonical_hash(node['arguments']))
        return cls(bundle,patterns,refs,sources,catalog,health)


def critic_source_hash():
    directory=Path(__file__).parent
    return v.canonical_hash({name:v.file_sha256(directory/name) for name in ('critic.py','review_models.py')})


def semantic_fingerprint(report):
    return v.canonical_hash({k:x for k,x in report['payload'].items() if k!='critic_report_id'})


def _int(node):
    if node.get('node_type')!='Constant' or node.get('kind')!='integer': raise ValueError('Not a literal integer.')
    return int(node['value'])


def _state(node):
    if node.get('node_type')!='Tuple' or len(node['items'])!=2: raise ValueError('Not a saved inventory pair.')
    return [_int(x) for x in node['items']]


def _clauses(ast):
    root=ast['expression']
    if root['node_type'] not in {'ForAll','Exists'} or root['domain']['node_type']!='FiniteSet': raise ValueError('Unsupported outer quantifier.')
    domain={_int(x) for x in root['domain']['elements']}
    if not domain: raise ValueError('Empty quantifier domain cannot support a property.')
    body=root['body']; cases=body['operands'] if body['node_type']=='LogicalAnd' else [body]
    result={}
    for clause in cases:
        if clause['node_type']!='Implication': raise ValueError('Unsupported finite case body.')
        a=clause['antecedent']
        if a['node_type']!='Comparison' or a['operator']!='eq' or a['left']!={'node_type':'Variable','symbol_id':root['symbol_id']}:
            raise ValueError('Unsupported finite case guard.')
        index=_int(a['right'])
        if index in result: raise ValueError('Duplicate finite case.')
        result[index]=clause['consequent']
    if domain-set(result): raise ValueError('Quantified indices lack an actual comparison.')
    return root['node_type'],domain,result


def _descriptor(body,ast,context):
    symbols={s['symbol_id']:s for s in ast['symbols']}
    def call(n,key):
        if n['node_type']!='FunctionApplication' or symbols[n['function_id']]['semantic_key']!=key: raise ValueError('Unsupported numeric binding.')
        s=symbols[n['function_id']]; args=n['arguments']
        return s['definition_ref'],_int(args[0]),_state(args[1])
    if body['node_type'] in {'ForAll','Exists'}:
        # Only the actual all-epsilon-pairs template has a saved M4.3 judgment.
        a=body; b=a['body']
        if a['node_type']!='ForAll' or b['node_type']!='ForAll': raise ValueError('Changed optimal-action quantifiers require further numerical testing.')
        x=call(a['domain'],EPSILON_KEY); y=call(b['domain'],EPSILON_KEY)
        if x[:2]!=y[:2]: raise ValueError('Different action scopes.')
        comparison=b['body']; delta=comparison['left']
        if comparison['node_type']!='Inequality' or comparison['operator'] not in {'le','ge'} or _int(comparison['right'])!=0 or delta['node_type']!='Subtraction': raise ValueError('Unsupported policy predicate.')
        right,left=delta['left'],delta['right']
        if right['node_type']!='IndexedVariable' or left['node_type']!='IndexedVariable' or right['base']!={'node_type':'Variable','symbol_id':b['symbol_id']} or left['base']!={'node_type':'Variable','symbol_id':a['symbol_id']}:
            raise ValueError('Unsupported response variable scope.')
        if _int(right['index'])!=_int(left['index']): raise ValueError('Different response coordinates.')
        epsilon=a['domain']['arguments'][2]
        if epsilon!=b['domain']['arguments'][2]: raise ValueError('Different optimal-set tolerances.')
        return {'kind':'action','experiment_ref':x[0],'period':x[1],'states':[x[2],y[2]],
                'response':_int(left['index']),'operator':comparison['operator'],'tolerance':float(epsilon['value'])}
    if body['node_type']!='Inequality' or body['operator'] not in {'le','ge'} or body['left']['node_type']!='Addition':
        raise ValueError('Unsupported value predicate.')
    coefficients=[]; states=[]; scope=None
    for term in body['left']['terms']:
        coefficient=1
        if term['node_type']=='Multiplication':
            if len(term['factors'])!=2: raise ValueError('Unsupported product.')
            coefficient=_int(term['factors'][0]); term=term['factors'][1]
        rid,t,state=call(term,VALUE_KEY)
        if scope is not None and scope!=(rid,t): raise ValueError('Mixed function scopes.')
        scope=(rid,t); coefficients.append(coefficient); states.append(state)
    bound=body['right']
    if body['operator']=='ge':
        if bound['node_type']!='Subtraction' or _int(bound['left'])!=0: raise ValueError('Unsupported lower tolerance bound.')
        bound=bound['right']
    if bound.get('kind')!='decimal_observation': raise ValueError('Tolerance is not source-bound.')
    return {'kind':'value','experiment_ref':scope[0],'period':scope[1],'states':states,
            'coefficients':coefficients,'operator':body['operator'],'tolerance':float(bound['value'])}


def _row_matches(desc,row,report,context):
    experiment=context.sources[desc['experiment_ref']]
    exp_ref=next((rid for rid,r in context.refs.items() if r['kind']=='experiment' and r['binding']['experiment_id']==row['experiment_id']),None)
    if exp_ref is None or _experiment_identity(experiment)!=_experiment_identity(context.sources[exp_ref]): return False
    if (row['period'],row['states'],report['tolerance'])!=(desc['period'],desc['states'],desc['tolerance']): return False
    if desc['kind']=='value':
        return row.get('coefficients')==desc['coefficients'] and row['inequality']==('difference <= tolerance' if desc['operator']=='le' else 'difference >= -tolerance')
    expected='all numerical optimal response differences '+('<= 0' if desc['operator']=='le' else '>= 0')
    response=report.get('metadata',{}).get('response_component')
    if response is None:
        axis=report.get('metadata',{}).get('axis'); mode=report.get('metadata',{}).get('mode','')
        response=1-axis if type(axis) is int and mode.startswith('cross_') else axis
    return row['inequality']==expected and response==desc['response'] and bool(row.get('action_values'))


class ConjectureCritic:
    def evaluate(self,candidate,context,*,assumptions=()):
        p=candidate['payload']; v._uuid(candidate['project_id'],'project id'); v._uuid(p['conjecture_id'],'conjecture id')
        if p['candidate_content_hash']!=candidate_hash(p): raise ValueError('Cannot audit an unbound candidate content hash.')
        checks={key:{'status':'pass','finding_ids':[],'reason':'The supported deterministic check passed on the explicitly supplied frozen data.'} for key in CHECKS}
        findings=[]
        def finding(check,code,severity,message,refs=(),path=None,status=None):
            refs=sorted(set(refs)&set(context.refs))
            chunks=[refs[i:i+100] for i in range(0,len(refs),100)] or [[]]
            for chunk in chunks:
                fid='f:'+v.canonical_hash([check,code,severity,path,chunk,message])[:24]
                if fid not in {f['finding_id'] for f in findings}:
                    findings.append({'finding_id':fid,'code':code,'severity':severity,'ast_path':path,'evidence_ref_ids':chunk,
                        'message':message,'recommendation':'Review the exact stated finite scope and cited source; use a new version for any content change.'})
                if fid not in checks[check]['finding_ids']: checks[check]['finding_ids'].append(fid)
            next_status=status or ('fail' if severity in {'error','blocking'} else 'inconclusive' if severity=='warning' else 'pass')
            rank={'pass':0,'not_applicable':0,'inconclusive':1,'fail':2}
            if rank[next_status]>=rank[checks[check]['status']]: checks[check]['reason']=message
            if rank[next_status]>rank[checks[check]['status']]: checks[check]['status']=next_status
        try: validate_projection(candidate)
        except (ValueError,TypeError,KeyError): finding('structure','candidate_contract_invalid','blocking','Candidate structure, content projections or renderer do not match the contract.')
        if candidate['project_id']!=context.bundle['project_id'] or p['bundle_ref']!=record_ref(context.bundle):
            finding('evidence_consistency','different_project_or_bundle','blocking','Candidate and evidence do not bind the same project and exact Bundle.')
        for rid in p.get('supporting_evidence',[])+p.get('contradicting_evidence',[]):
            if rid not in context.refs: finding('evidence_consistency','unknown_evidence_reference','blocking','An evidence reference does not exist in the supplied Bundle.')
        if p.get('related_theorems'):
            finding('evidence_consistency','theorem_reference_unavailable','blocking','The numerical Phase 1A Bundle has no confirmed theorem source for this claimed dependency.')
        ast=p['formal_ast']; typed=True
        view_ast=ast if isinstance(ast,dict) else {'expression':{},'symbols':[]}
        try: validate_ast(ast,sources=context.sources,catalog=context.catalog)
        except (ValueError,KeyError,TypeError):
            typed=False; finding('mathematical_expression','ast_semantics_unresolved','blocking','AST types, function bindings, source domains or variable scopes failed.')
        try:
            variables,quantifiers,conclusion=projections(ast)
            if p['variables']!=variables or p['quantifiers']!=quantifiers or p['conclusion']!=conclusion:
                finding('quantifiers','quantifier_projection_mismatch','blocking','Stored variable/quantifier/conclusion projection differs from the authoritative AST.')
            rendered=render_ast(ast)
            if p['mathematical_statement']!=rendered: finding('mathematical_expression','renderer_mismatch','blocking','Mathematical display differs from the AST.')
        except (ValueError,TypeError,KeyError): rendered=''; finding('quantifiers','unsupported_quantifier_structure','blocking','The mathematical structure cannot be projected safely.')
        if typed:
            try: _clauses(ast)
            except (ValueError,KeyError,TypeError):
                finding('quantifiers','finite_quantifier_case_scope_unresolved','warning','Quantified finite cases are empty, incomplete or outside the supported stencil form.')
        text=p['natural_language']; lower=(p['title']+' '+text).lower()
        claim_text=re.sub(r'\b(?:not (?:a )?(?:formally verified|proved theorem)|has not been proved|is not proved|'
                          r'do(?:es)? not (?:establish|prove|claim) (?:for )?all (?:real )?parameter values)\b|'
                          r'不是已证明的定理|并不适用于所有参数|未覆盖连续参数区间','unproved limited data',lower)
        proof=re.search(r'\b(?:proved theorem|is proved|formally verified|has been proved)\b|已证明|已经证明|形式化验证通过',claim_text)
        if proof:
            finding('evidence_consistency','unverified_proof_or_verification_claim','blocking','Numerical data or static library indexes cannot establish a proof or formal verification.')
        broad=re.search(r'for all real parameter|all parameter values|any real parameter|continuous parameter interval|所有参数|任意参数|连续参数区间',claim_text)
        domain=p['parameter_domain']
        if broad or domain.get('domain_kind')!='finite_tested_points' or domain.get('extrapolation',{}).get('proposed'):
            finding('coverage_and_precision','finite_evidence_overgeneralized','blocking','The claim exceeds the actual finite parameter points or implies an untested continuous domain.')
        if re.search(r'exact real|exact arithmetic|精确实数|误差为零',lower):
            finding('coverage_and_precision','float_observations_claimed_exact','blocking','The input has binary64 observations and no certified exact error bound.')
        if text in {rendered,'Unproved conjecture on the listed finite domain: '+rendered} and rendered:
            pass
        else:
            root=view_ast.get('expression',{}).get('node_type')
            exists=re.search(r'there exists (?:a |one )?(?:checked stencil|state)|存在(?:一个|某个)',text.lower())
            universal=re.search(r'for (?:all|every) (?:checked stencil|state)|所有(?:测试|已检查)',text.lower())
            if (exists and root=='ForAll') or (universal and root=='Exists'):
                finding('mathematical_expression','natural_language_quantifier_mismatch','blocking','Natural-language quantification conflicts with the AST.')
            else:
                finding('mathematical_expression','natural_language_semantics_undecided','warning','Uncontrolled prose cannot be certified equivalent to the AST by deterministic rules.')
        if ('strict optimal' in lower or 'strictly optimal' in lower or '严格最优' in lower) and any(s.get('semantic_key')==EPSILON_KEY for s in view_ast.get('symbols',[])):
            finding('mathematical_expression','epsilon_set_claimed_strict','blocking','The expression uses epsilon-optimal sets; strict-optimal wording changes the proposition.')
        if re.search(r'(?:there exists|exists|存在).{0,100}(?:monotone|单调).{0,100}(?:selection|policy|选择|策略)',lower):
            all_actions=any(n['node_type']=='ForAll' and n.get('domain',{}).get('node_type')=='FunctionApplication' and
                           any(s['symbol_id']==n['domain']['function_id'] and s.get('semantic_key')==EPSILON_KEY for s in view_ast.get('symbols',[]))
                           for _,n in walk(view_ast.get('expression',{})))
            if all_actions:
                finding('mathematical_expression','optimal_selection_quantifier_mismatch','blocking','Existence of a monotone selection is a different claim from all epsilon-optimal action pairs satisfying a comparison.')
        known_assumptions={a['record_id']:a for a in assumptions}
        for ref in p['assumptions']:
            assumption=known_assumptions.get(ref['record_id'])
            if assumption is None or record_ref(assumption)!=ref or assumption['payload'].get('formal_ast') is None or assumption['payload'].get('confirmation_status')=='proposed':
                finding('assumption_completeness','additional_assumption_unresolved','warning','An additional model restriction is missing, unformalized or remains proposed.')
        required_keys={'objective','shortage_handling','timing','lead_time','independent_products','independent_periods',
                       'stationary_demand','discount_factor','shared_order_constraint','storage_capacity'}
        for rid in p['model_scope']['configuration_refs']:
            source=context.sources.get(rid)
            if not source or source.get('record_type')!='optimization_experiment':
                finding('model_compatibility','model_definition_missing','blocking','The exact model snapshot is unavailable.',[rid]); continue
            model_assumptions=source.get('model_description',{}).get('assumptions',{})
            if not required_keys<=set(model_assumptions):
                finding('assumption_completeness','required_model_assumption_missing','blocking','The inventory model lacks an explicit source condition such as independence, timing or lost-sales handling.',[rid])
            point=next((pt for pt in domain['tested_points'] if pt['experiment_ref_id']==rid),None)
            if not point or point['configuration']!=source['configuration'] or source['model_hash'] not in p['model_scope']['model_hashes']:
                finding('model_compatibility','model_configuration_mismatch','blocking','Candidate configuration/model hash differs from its actual numerical source.',[rid])
        if p['model_scope']['scope_status']!='resolved': finding('model_compatibility','unresolved_model_scope','warning','Model semantics remain unresolved.')
        try:
            baseline=context.patterns[0]['payload']['model_scope']
            a={k:x for k,x in p['model_scope'].items() if k!='assumption_ids'}
            b={k:x for k,x in baseline.items() if k!='assumption_ids'}
            if a!=b: finding('model_compatibility','source_model_semantics_changed','blocking','Model, code or numerical semantics differ from the verified Pattern scope.')
        except (KeyError,IndexError): finding('model_compatibility','pattern_scope_missing','warning','No compatible verified model scope is available.')
        if context.health.get('valid') and context.health.get('freshness')=='current': pass
        elif context.health.get('valid'):
            finding('provenance_and_freshness','current_originals_not_authorized','warning','Snapshot integrity is known but current original-source freshness was not checked.')
        else:
            finding('provenance_and_freshness','stale_or_invalid_source','blocking','A source is stale, missing or no longer matches its recorded hash.')
        if context.bundle['payload']['completeness']!='complete_for_explicit_request':
            finding('coverage_and_precision','incomplete_evidence_closure','blocking','The selected evidence closure is incomplete.')
        finding('coverage_and_precision','finite_numerical_evidence_only','info','Coverage is restricted to listed saved points; no interpolation, truth probability or proof is inferred.')
        if typed:
            self._counterexamples(candidate,context,finding)
        else: finding('counterexample_conflict','counterexample_applicability_undecided','warning','Invalid AST semantics prevent a reliable existing-witness applicability decision.')
        if any(f['severity']=='blocking' for f in findings): verdict='reject'
        elif any(f['severity']=='error' for f in findings): verdict='needs_revision'
        elif any(c['status']=='inconclusive' for c in checks.values()): verdict='inconclusive'
        else: verdict='pass_with_limits'
        report_id=str(uuid4())
        report=v.make_record('conjecture_critic_report',candidate['project_id'],{'critic_report_id':report_id,
            'candidate':version_ref(candidate),'bundle_ref':p['bundle_ref'],'checks':checks,'findings':findings,'verdict':verdict,
            'recommendation':'Retain all evidence. Resolve failed/undecided checks in a new version; acceptance only permits bounded future testing.',
            'counterexample_result_ref':None,'critic_version':CRITIC_VERSION,'critic_source_hash':critic_source_hash(),
            'method':'deterministic_rules','advisory_generation_run_ref':None,'evidence_level':'experimentally_observed','formal_verification':False},report_id)
        CriticReport.from_dict(report)
        return {'report':report,'quality':quality_for(report)}

    @staticmethod
    def _counterexamples(candidate,context,finding):
        p=candidate['payload']; scope_ids=set(p['model_scope']['configuration_refs'])
        identities={_experiment_identity(context.sources[rid]) for rid in scope_ids
                    if rid in context.sources and context.sources[rid].get('record_type')=='optimization_experiment'}
        relevant=[]
        for rid in context.bundle['payload']['counterexample_refs']:
            ref=context.refs[rid]
            parent=next(r for r in ref['parent_ref_ids'] if context.refs[r]['kind']=='experiment')
            if _experiment_identity(context.sources[parent]) in identities: relevant.append(rid)
        missing=set(relevant)-set(p['contradicting_evidence'])
        if missing: finding('evidence_consistency','counterexample_omitted','blocking','An original numerical witness was omitted from the candidate lineage; it must not be deleted.',missing)
        try:
            quantifier,domain,clauses=_clauses(p['formal_ast'])
            descriptors={i:_descriptor(clauses[i],p['formal_ast'],context) for i in domain}
        except (ValueError,TypeError,KeyError):
            finding('counterexample_conflict','unsupported_witness_quantifiers_or_predicate','warning','Saved all-optimal-action or finite-stencil judgments cannot decide this different expression/quantifier structure.',relevant); return
        reports={rid:data for rid,data in context.sources.items() if context.refs[rid]['kind']=='property_report'}
        if len(domain)*sum(len(r['difference_values']) for r in reports.values())>200000:
            finding('counterexample_conflict','archived_matching_budget_exceeded','warning','The bounded archived-stencil matching budget was exceeded; no partial pass is claimed.',relevant)
            return
        outcomes={}; matches={i:[] for i in domain}
        for i,desc in descriptors.items():
            judgments=set()
            for report in reports.values():
                for row in report['difference_values']:
                    if _row_matches(desc,row,report,context): judgments.add(row['status'])
            outcomes[i]=next(iter(judgments)) if len(judgments)==1 else 'inconclusive'
            for rid in relevant:
                ref=context.refs[rid]; report=context.sources[rid]
                row=v.resolve_pointer(report,ref['locator']['json_pointer'])
                if _row_matches(desc,row,report,context): matches[i].append(rid)
        matched={rid for values in matches.values() for rid in values}
        if set(relevant)-matched:
            finding('counterexample_conflict','witness_outside_candidate_domain','info','Retained witnesses outside the actual candidate stencil domain/predicate are not declared counterexamples to it.',set(relevant)-matched)
        if quantifier=='ForAll' and any(outcomes[i]=='violated' and matches[i] for i in domain):
            witnesses={r for i in domain if outcomes[i]=='violated' for r in matches[i]}
            finding('counterexample_conflict','known_numerical_counterexample_conflict','blocking','A saved same-scope witness numerically violates a universally quantified candidate comparison; this is not a formal disproof.',witnesses)
        elif quantifier=='Exists' and all(outcomes[i]=='violated' and matches[i] for i in domain):
            finding('counterexample_conflict','finite_existential_all_cases_conflict','blocking','Every explicitly quantified finite case has a saved numerical violation; no exact formal disproof is claimed.',matched)
        elif quantifier=='Exists' and any(outcomes[i]=='holds_on_tested_domain' for i in domain):
            finding('counterexample_conflict','single_violation_does_not_refute_exists','info','At least one listed case has supporting saved data; another case failing does not refute this existential statement.',relevant)
        elif all(outcomes[i]=='holds_on_tested_domain' for i in domain):
            finding('counterexample_conflict','no_applicable_conflict_in_saved_domain','info','The matched saved finite comparisons do not contain an applicable numerical conflict.',relevant)
        else:
            finding('counterexample_conflict','saved_judgments_inconclusive','warning','The archived judgments do not decide all required candidate cases; no new search was run.',relevant)

