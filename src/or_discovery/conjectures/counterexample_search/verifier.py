"""Inspect independent finite refutations; never certify floating-point proofs."""
from fractions import Fraction
import math


def _number(value):
    if isinstance(value,dict) and value.get('number_kind')=='exact_rational':
        return Fraction(int(value['numerator']),int(value['denominator']))
    if type(value) in (int,float): return value
    return None


class CounterexampleVerifier:
    @staticmethod
    def violations(evaluation,assignment,tolerance):
        """Follow FALSE certificates, excluding false implication guards.

        Exists refutations retain a failing certificate for EVERY domain point.
        The full trace/values remain in the immutable evaluation artifact.
        """
        certificates={c['certificate_id']:c for c in evaluation['certificates']}
        traces={c['trace_id']:c for c in evaluation['trace']}
        result=[]
        def visit(cid):
            node=certificates[cid]
            if node['truth'] is not False: return
            if any(k in node['bindings'] and node['bindings'][k]!=x for k,x in assignment.items()): return
            if 'comparison_trace_id' in node:
                event=traces[node['comparison_trace_id']]
                left=evaluation['values'][event['left_ref']]; right=evaluation['values'][event['right_ref']]
                a,b=_number(left),_number(right); op=event['operator']; margin=None
                if a is not None and b is not None:
                    if op in ('le','lt'): margin=float(a-b)
                    elif op in ('ge','gt'): margin=float(b-a)
                    elif op=='eq': margin=float(abs(a-b))
                    elif op=='ne': margin=0.
                    if margin is not None and not math.isfinite(margin): margin=None
                result.append({'node_path':event['node_path'],'bindings':event['bindings'],
                    'operator':op,'left':left,'right':right,'violation_margin':margin,
                    'numerical_tolerance':tolerance,'comparison_semantics':event['comparison_semantics'],
                    'strict_boundary_equality':op in ('lt','gt','ne') and margin==0.,
                    'formal_verification':False})
            elif 'cases' in node:
                for case in node['cases']:
                    if case['truth'] is False: visit(case['child'])
            else:
                children=node.get('children',[])
                if node.get('operator')=='Implication': children=children[1:]
                for child in children:
                    if child is not None: visit(child)
        if evaluation['truth'] is False: visit(evaluation['certificate']['certificate_id'])
        return result

    @classmethod
    def verify(cls,initial,repeated,*,assignment,tolerance,expected_model_hash,initial_model_hash,repeated_model_hash):
        hashes_match=expected_model_hash==initial_model_hash==repeated_model_hash
        confirmed=(hashes_match and initial['truth'] is False and repeated is not None and
                   repeated['truth'] is False and not repeated['budget_exhausted'])
        return {'status':'validated_numerical_witness' if confirmed else 'unconfirmed_numerical_candidate',
            'model_hash_matches':hashes_match,'independent_recomputation_completed':repeated is not None,
            'initial_violations':cls.violations(initial,assignment,tolerance),
            'repeated_violations':cls.violations(repeated,assignment,tolerance) if repeated is not None else [],
            'feasibility_check':'All function calls require exact reachable states and selected periods; action domains come from all feasible Q-values.',
            'tolerance_check':'Literal AST comparison bounds, without adding another epsilon.',
            'numeric_method':'existing finite-horizon DP, IEEE-754 floats; no certified error bound',
            'formal_verification':False}
