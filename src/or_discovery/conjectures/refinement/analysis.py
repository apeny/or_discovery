"""Counterexample structure and small model-derived restriction catalogue."""
import copy
from fractions import Fraction
from pathlib import Path

from ...optimization.inventory import create_inventory
from .. import validation as v
from ..critic import CriticContext, _clauses, _descriptor
from ..generation_models import record_ref
from ..review_registry import ReviewRegistry
from ..paths import SourcePolicy
from ..counterexample_search.storage import verify_run
from ..counterexample_search.evaluator import SafeASTEvaluator
from ..ast import integer, finite_set, NAT
from .models import RefinementError, validate_versioned_candidate


def read(path):
    path=Path(path).absolute(); policy=SourcePolicy([str(path.parent)],[str(path.parent)],None)
    return v.strict_json_loads(policy.read(path))


def verify_search(path):
    record=read(path)
    if record['candidate_ref']['version']==1: return verify_run(path)
    from .regression import verify_versioned_run
    return verify_versioned_run(path)


class CounterexampleAnalyzer:
    def analyze(self,search_run):
        path=Path(search_run).absolute()
        if not verify_search(path)['valid']: raise RefinementError('search_artifact_invalid','stale')
        run=read(path)
        if run['search_status']!='witness_validated': raise RefinementError('validated_witness_required','no_supported_refinement')
        artifacts=run['payload']['artifact_manifest']
        def item(kind): return next(a['path'] for a in artifacts if a['kind']==kind)
        candidate=read(item('input_candidate')); validate_versioned_candidate(candidate)
        pattern=read(item('input_pattern')); spec=run['payload']['search_spec']
        if run['candidate_ref']!={k:candidate['payload'][k] for k in ('conjecture_id','version','candidate_content_hash')}:
            raise RefinementError('search_candidate_mismatch','stale')
        if run['source_hashes']['bundle']['kind']!='file_bytes': raise RefinementError('physical_original_bundle_required','stale')
        bundle_path=Path(run['source_hashes']['bundle']['location'])
        context=CriticContext.load(bundle_path,[pattern],approved_source_roots=spec['approved_source_roots'])
        if not context.health['valid'] or context.health['freshness']!='current': raise RefinementError('original_evidence_stale','stale')
        if candidate['project_id']!=context.bundle['project_id'] or candidate['payload']['bundle_ref']!=record_ref(context.bundle):
            raise RefinementError('different_project_or_bundle','stale')
        witnesses=[]; witness_artifacts=[]
        for ref in run['payload']['witness_refs']:
            witness=read(ref['path']); p=witness['payload']
            if p['status']!='validated_numerical_witness': continue
            if not p['violates_original_conjecture'] or p['scope_classification']!='original_conjecture_domain':
                raise RefinementError('exploratory_witness_cannot_refine_original','no_supported_refinement')
            if p['evaluation_artifact'] not in artifacts: raise RefinementError('witness_trace_not_in_manifest','stale')
            trace_path=Path(p['evaluation_artifact']['path'])
            trace_policy=SourcePolicy([str(path.parent.parent)],[str(path.parent.parent)],None)
            evaluation=v.strict_json_loads(trace_policy.read(trace_path))
            functions=[{**event,'value':evaluation['values'][event['value_ref']]} for event in evaluation['trace']
                if event['kind']=='function' and all(event['bindings'].get(k)==value for k,value in p['ast_variable_assignment'].items())]
            witnesses.append({'witness_id':witness['record_id'],'model_hash':witness['model_hash'],
                'configuration':p['configuration'],'demand_distribution':p['demand_distribution'],'horizon':p['horizon'],
                'assignment':p['ast_variable_assignment'],'violations':p['verification']['initial_violations'],
                'function_evaluations':functions,'periods':sorted({e['arguments'][0] for e in functions}),
                'inventory_states':[list(state) for state in sorted({tuple(e['arguments'][1]) for e in functions})],
                'historical_ref_ids':p['historical_ref_ids'],'numerical_tolerance':p['numerical_tolerance'],
                'source_artifact':ref,'formal_verification':False})
            witness_artifacts.append(copy.deepcopy(ref))
        if not witnesses: raise RefinementError('no_validated_in_scope_witness','no_supported_refinement')
        root=candidate['payload']['formal_ast']['expression']
        if root['node_type']!='ForAll': raise RefinementError('existential_refinement_not_supported','unsupported')
        analysis=v.make_record('counterexample_structure_analysis',candidate['project_id'],{
            'candidate':run['candidate_ref'],'source_run':{'path':str(path),'file_sha256':v.file_sha256(path),'result_hash':run['result_hash']},
            'witnesses':witnesses,'retained_conflict_ref_ids':candidate['payload']['contradicting_evidence'],
            'parameter_points':candidate['payload']['parameter_domain']['tested_points'],
            'limitations':['Observed numerical violations are not exact mathematical disproofs.'],
            'evidence_level':'experimentally_observed','formal_verification':False})
        return {'analysis':analysis,'candidate':candidate,'pattern':pattern,'context':context,'bundle_path':bundle_path,
            'run':run,'search_run_path':path,'source_spec':spec,'witness_artifacts':witness_artifacts}


class RestrictionCatalog:
    """No report outcomes, differences or failure IDs enter rule construction."""
    VERSION='model-identity-restrictions-v1'

    def build(self,data):
        candidate=data['candidate']; ast=candidate['payload']['formal_ast']; context=data['context']
        quantifier,domain,clauses=_clauses(ast)
        if quantifier!='ForAll': return []
        descriptors={i:_descriptor(clauses[i],ast,context) for i in sorted(domain)}
        models={rid:create_inventory(context.sources[rid]['configuration']) for rid in candidate['payload']['model_scope']['configuration_refs']}
        refs=sorted(models); rows=[]
        def rule(key,description,basis,checks):
            kept=[i for i,entry in checks.items() if entry['passes']]
            row={'rule_key':key,'description':description,'mathematical_basis':basis,'basis_ref_ids':refs,
                'basis_source':{'path':str(Path(__file__).resolve().parents[2]/'optimization/inventory.py'),
                    'file_sha256':v.file_sha256(Path(__file__).resolve().parents[2]/'optimization/inventory.py'),
                    'definitions':['TwoProductInventory.stage_cost','TwoProductInventory.transition','TwoProductInventory.terminal_cost']},
                'predicate_checks':{str(i):x for i,x in checks.items()},'kept_indices':kept,
                'kept_count':len(kept),'original_count':len(domain),'eligible':0<len(kept)<len(domain),
                'parameter_scope':'Exact existing configurations only; no new cost/capacity/demand intervals.',
                'epistemic_status':'proposed_domain_condition_not_sufficiency_proof','post_hoc_selection':True,
                'independent_of_observed_property_outcomes':True,'catalog_version':self.VERSION}
            row['restriction_id']='restriction:'+v.canonical_hash(row); rows.append(row)
        stage={}
        for i,d in descriptors.items():
            if d['kind']!='value' or d['coefficients']!=[-1,1] or d['operator']!='le' or len(d['states'])!=2: continue
            start,end=d['states']; axes=[j for j in range(2) if start[j]!=end[j]]
            if len(axes)!=1 or end[axes[0]]-start[axes[0]]!=1: continue
            axis=axes[0]; model=models[d['experiment_ref']]; config=model.configuration()
            # Exact rational evaluation of the source's stored binary64 numbers;
            # not a claim that the distribution probabilities have exact real error bounds.
            cdf=sum((Fraction(prob) for demand,prob in model.demand[axis].pmf if demand<=start[axis]),Fraction(0))
            total=sum((Fraction(prob) for _,prob in model.demand[axis].pmf),Fraction(0))
            h,p=Fraction(config['holding_cost'][axis]),Fraction(config['lost_sales_cost'][axis])
            marginal=h*cdf-p*(total-cdf)
            def rational(n):
                return integer(n.numerator) if n.denominator==1 else {'node_type':'Constant','kind':'rational','numerator':str(n.numerator),'denominator':str(n.denominator)}
            predicate={'schema_version':1,'record_type':'mathematical_expression','symbols':[],
                'expression':{'node_type':'Inequality','operator':'le','left':rational(marginal),'right':integer(0)}}
            if len(str(marginal.numerator))>128 or len(str(marginal.denominator))>128: continue
            evaluated=SafeASTEvaluator(predicate).evaluate()
            stage[i]={'passes':evaluated['truth'] is True and d['period']<model.horizon,'period':d['period'],
                'period_role':'decision' if d['period']<model.horizon else 'terminal','axis':axis,'base_inventory':start,
                'cdf':{'numerator':str(cdf.numerator),'denominator':str(cdf.denominator)},
                'marginal':{'numerator':str(marginal.numerator),'denominator':str(marginal.denominator)},
                'predicate_ast':predicate,'assumption_scope':'No-order immediate holding/shortage cost only, not optimal DP sufficiency.'}
        if len(stage)==len(domain):
            rule('no_order_stage_cost_nonincreasing','Restrict listed stencils to nonincreasing no-order immediate holding/shortage cost.',
                'For integer demand and zero order: C_i(x+1)-C_i(x) = h_i P(D_i <= x_i) - p_i P(D_i > x_i). '
                'This follows from max(x-d,0) and max(d-x,0) in the saved stage cost; it does NOT establish the optimized multi-period value inequality.',stage)
        remaining={i:{'passes':d['period']<models[d['experiment_ref']].horizon-1,'period':d['period'],
            'horizon':models[d['experiment_ref']].horizon,'remaining_decisions':models[d['experiment_ref']].horizon-d['period']}
            for i,d in descriptors.items()}
        rule('before_last_decision','Restrict listed stencils to at least two remaining decision periods.',
            'Bellman recursion with a continuation decision (T-t>=2) has a different boundary from the last decision/terminal condition. '
            'This is a model-defined stage classification, not a sufficient condition for the property.',remaining)
        return rows

    @staticmethod
    def apply(ast,rules):
        root=ast['expression']; old={int(x['value']) for x in root['domain']['elements']}
        kept=set(old)
        for rule in rules: kept.intersection_update(rule['kept_indices'])
        if not kept or kept==old: raise RefinementError('empty_or_unchanged_domain','no_supported_refinement')
        result=copy.deepcopy(ast); result['expression']['domain']=finite_set([integer(i) for i in sorted(kept)],NAT)
        return result
