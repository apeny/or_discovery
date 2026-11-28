"""Exact restricted AST -> Lean proposition definitions; no generated proof holes."""
import copy
from pathlib import Path

from ..conjectures import validation as v
from ..conjectures.ast import NUMBERS
from ..storage import write_json_new
from .models import PreparationError,validate_obligation,read
from .obligations import typed_nodes


class LeanBackend:
    VERSION='lean4-restricted-exact-ast-v1'

    def capabilities(self):
        return {'backend':'lean4','types':['Bool','Nat','Int','Rational','Vector','FiniteSet'],
            'real':'unsupported_without_confirmed_mathlib_and_exact_definitions','formal_verification':False,
            'function_definitions':'Only source-resolved exact bindings; current numeric inventory functions remain unsupported.'}

    def translate(self,obligation,symbol_catalog=None):
        validate_obligation(obligation)
        if obligation['authorization']['status']!='ready_for_preparation': raise PreparationError('proof_readiness_not_ready','blocked')
        if obligation['observation_taint'] or obligation['unresolved_obligations'] or obligation['semantic_fidelity']!='exact_supported_ast':
            raise PreparationError('exact_semantics_unresolved','needs_formalization')
        ast=obligation['formal_ast']; nodes=typed_nodes(ast,{},symbol_catalog or {})
        # Assumptions must already be explicit implication antecedents in the
        # exact candidate AST. Live authorization rechecks their source binding.
        from ..conjectures.generation_models import walk
        antecedents=[n['antecedent'] for _,n in walk(ast['expression']) if n['node_type']=='Implication']
        for assumption in obligation['assumptions']:
            formal=assumption['payload']['formal_ast']; formal=formal.get('expression',formal)
            if formal not in antecedents: raise PreparationError('assumption_absent_from_lean_goal','needs_formalization')
        if nodes!=obligation['type_map']: raise PreparationError('type_or_quantifier_mapping_changed')
        if any(s['kind']=='function' for s in ast['symbols']): raise PreparationError('exact_function_backend_not_registered')
        imports=set(); variables={s['symbol_id']:s['sort'] for s in ast['symbols']}
        def lean_type(sort):
            k=sort['name']
            if k=='Real': raise PreparationError('exact_real_requires_confirmed_mathlib')
            if k=='Rational': imports.add('Init.Data.Rat'); return 'Rat'
            if k=='Vector': return '(Fin '+str(sort['length'])+' → '+lean_type(sort['element'])+')'
            if k in {'Bool','Nat','Int'}: return k
            raise PreparationError('lean_type_not_supported')
        def coerce(text,source,target):
            if source==target: return text
            if source['name']=='Nat' and target['name']=='Int': return '(Int.ofNat '+text+')'
            if source['name'] in NUMBERS and target['name'] in NUMBERS and NUMBERS.index(source['name'])<NUMBERS.index(target['name']):
                return '(('+text+') : '+lean_type(target)+')'
            raise PreparationError('unsafe_numeric_coercion')
        def sort(path): return nodes[path]['sort']
        def common(a,b):
            if a==b: return a
            if a['name'] in NUMBERS and b['name'] in NUMBERS: return {'name':max((a['name'],b['name']),key=NUMBERS.index)}
            raise PreparationError('incompatible_comparison_types')
        def member(element,domain,path):
            if domain['node_type']!='FiniteSet': raise PreparationError('nonfinite_or_unknown_quantifier_domain')
            items=[element+' = '+emit(x,path+f'/elements/{i}') for i,x in enumerate(domain['elements'])]
            return '('+' ∨ '.join('('+x+')' for x in items)+')' if items else 'False'
        def emit(n,path,prop=False):
            k=n['node_type']; own=sort(path)
            if not prop and k in {'ForAll','Exists','Comparison','Inequality','LogicalAnd','LogicalOr','Implication','SetMembership'}:
                raise PreparationError('proposition_in_boolean_value_context_unsupported')
            def e(child,label,target=None,as_prop=False):
                result=emit(child,path+'/'+label,as_prop)
                return coerce(result,sort(path+'/'+label),target) if target else result
            if k=='Constant':
                if n['kind']=='decimal_observation': raise PreparationError('observed_decimal_not_exact')
                if n['kind']=='boolean': result=('True' if n['value'] else 'False') if prop else ('true' if n['value'] else 'false')
                elif n['kind']=='rational':
                    imports.add('Init.Data.Rat'); result=f"(({n['numerator']} : Rat) / ({n['denominator']} : Rat))"
                else: result='('+n['value']+' : '+lean_type(own)+')'
            elif k=='Variable':
                result='v_'+n['symbol_id']
                if prop and own['name']=='Bool': result='('+result+' = true)'
            elif k in {'ForAll','Exists'}:
                name='v_'+n['symbol_id']; typ=lean_type(variables[n['symbol_id']]); guard=member(name,n['domain'],path+'/domain')
                body=e(n['body'],'body',as_prop=True)
                result=('(∀ ('+name+' : '+typ+'), '+guard+' → '+body+')') if k=='ForAll' else ('(∃ ('+name+' : '+typ+'), '+guard+' ∧ '+body+')')
            elif k in {'Addition','Multiplication','Subtraction'}:
                if k=='Subtraction': parts=[e(n[x],x,own) for x in ('left','right')]; operator=' - '
                else:
                    field='terms' if k=='Addition' else 'factors'; parts=[e(x,f'{field}/{i}',own) for i,x in enumerate(n[field])]; operator=' + ' if k=='Addition' else ' * '
                result='('+operator.join(parts)+')'
            elif k in {'Comparison','Inequality'}:
                target=common(sort(path+'/left'),sort(path+'/right'))
                left=e(n['left'],'left',target); right=e(n['right'],'right',target)
                result='('+left+' '+{'eq':'=','ne':'≠','lt':'<','le':'≤','gt':'>','ge':'≥'}[n['operator']]+' '+right+')'
            elif k in {'LogicalAnd','LogicalOr'}:
                result='('+(' ∧ ' if k=='LogicalAnd' else ' ∨ ').join(e(x,f'operands/{i}',as_prop=True) for i,x in enumerate(n['operands']))+')'
            elif k=='Implication': result='('+e(n['antecedent'],'antecedent',as_prop=True)+' → '+e(n['consequent'],'consequent',as_prop=True)+')'
            elif k=='Tuple':
                length=own['length']; typ=lean_type(own['element']); parts=[e(x,f'items/{i}',own['element']) for i,x in enumerate(n['items'])]
                branch=parts[-1]
                for i in reversed(range(length-1)): branch=f'if i.val = {i} then {parts[i]} else {branch}'
                result=f'(fun (i : Fin {length}) => ({branch} : {typ}))'
            elif k=='IndexedVariable':
                base=e(n['base'],'base'); length=sort(path+'/base')['length']; index=int(n['index']['value'])
                result=f'({base} (⟨{index}, by decide⟩ : Fin {length}))'
            elif k=='SetMembership': result=member(e(n['element'],'element'),n['set'],path+'/set')
            else: raise PreparationError('lean_ast_node_not_supported')
            return result
        expression=emit(ast['expression'],'/expression',True)
        namespace='ORDiscovery_'+obligation['obligation_id'].replace('-','_')
        source=''.join('import '+name+'\n' for name in sorted(imports))+'\nnamespace '+namespace+'\ndef conjecture_statement : Prop :=\n  '+expression+'\nend '+namespace+'\n'
        return {'source':source,'statement_name':namespace+'.conjecture_statement','theorem_name':namespace+'.candidate_proof',
            'source_hash':__import__('hashlib').sha256(source.encode('utf-8')).hexdigest(),'obligation_hash':obligation['content_hash'],
            'ast_hash':v.canonical_hash(ast),'imports':sorted(imports),'backend_version':self.VERSION,
            'semantic_fidelity':'exact_supported_ast','elaboration_status':'not_run','formal_verification':False}
