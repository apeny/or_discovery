"""Backend-neutral proof obligations, exact AST and explicit numerical taint."""
import copy
from uuid import uuid4

from ..agent_models import now
from ..conjectures import validation as v
from ..conjectures.ast import validate_ast,NUMBERS
from ..conjectures.generation_models import walk
from .models import ProofObligation,version_ref,validate_candidate,PreparationError,record_ref
from .readiness import symbol_catalog
from .symbols import MathematicalDefinitionResolver


def typed_nodes(ast,sources,catalog):
    validate_ast(ast,sources=sources,catalog=catalog)
    symbols={s['symbol_id']:s for s in ast['symbols']}; result={}
    def visit(n,path):
        kind=n['node_type']; children=[]
        def sub(x,label):
            r=visit(x,path+'/'+label); children.append(r); return r
        if kind=='Constant':
            sort={'name':'Bool' if n['kind']=='boolean' else 'Rational' if n['kind']=='rational' else 'Real' if n['kind']=='decimal_observation' else 'Int' if n['value'].startswith('-') else 'Nat'}
        elif kind=='Variable': sort=symbols[n['symbol_id']]['sort']
        elif kind in {'ForAll','Exists'}:
            sub(n['domain'],'domain'); sub(n['body'],'body'); sort={'name':'Bool'}
        elif kind=='Tuple':
            parts=[sub(x,f'items/{i}') for i,x in enumerate(n['items'])]
            sort={'name':'Vector','element':{'name':max((x['sort']['name'] for x in parts),key=NUMBERS.index)},'length':len(parts)}
        elif kind=='FiniteSet':
            for i,x in enumerate(n['elements']): sub(x,f'elements/{i}')
            sort={'name':'Set','element':n['element_sort']}
        elif kind=='IndexedVariable': sort=sub(n['base'],'base')['sort']['element']; sub(n['index'],'index')
        elif kind=='FunctionApplication':
            for i,x in enumerate(n['arguments']): sub(x,f'arguments/{i}')
            sort=symbols[n['function_id']]['sort']['result']
        else:
            if kind in {'Addition','Multiplication'}:
                field='terms' if kind=='Addition' else 'factors'
                parts=[sub(x,f'{field}/{i}') for i,x in enumerate(n[field])]
            elif kind=='Subtraction': parts=[sub(n[k],k) for k in ('left','right')]
            elif kind in {'Comparison','Inequality'}: parts=[sub(n[k],k) for k in ('left','right')]
            elif kind=='Implication': parts=[sub(n[k],k) for k in ('antecedent','consequent')]
            elif kind in {'LogicalAnd','LogicalOr'}: parts=[sub(x,f'operands/{i}') for i,x in enumerate(n['operands'])]
            elif kind=='SetMembership': parts=[sub(n['element'],'element'),sub(n['set'],'set')]
            else: raise PreparationError('unsupported_ast_node')
            if kind in {'Addition','Multiplication','Subtraction'}:
                rank=max(NUMBERS.index(x['sort']['name']) for x in parts)
                if kind=='Subtraction': rank=max(rank,1)
                sort={'name':NUMBERS[rank]}
            else: sort={'name':'Bool'}
        taint=(kind=='FunctionApplication' or (kind=='Constant' and n['kind']=='decimal_observation') or any(x['observation_taint'] for x in children))
        item={'sort':copy.deepcopy(sort),'observation_taint':taint}; result[path]=item; return item
    visit(ast['expression'],'/expression'); return result


class ProofObligationBuilder:
    def build(self,candidate,snapshot,readiness):
        validate_candidate(candidate); p=candidate['payload']; evidence=snapshot['evidence']
        if readiness['payload']['candidate']!=version_ref(candidate): raise PreparationError('readiness_target_mismatch','blocked')
        catalog=symbol_catalog(candidate); mapping=typed_nodes(p['formal_ast'],evidence['source_records'],catalog)
        resolver=MathematicalDefinitionResolver(source_records=evidence['source_records'])
        functions=[resolver.resolve_function(s['symbol_id'],p['model_scope']) for s in p['formal_ast']['symbols'] if s['kind']=='function']
        unresolved=[{'code':'exact_function_definition_unresolved','symbol_id':s['function_id']} for s in functions if s['resolution_status']=='unresolved']
        taint=mapping['/expression']['observation_taint']
        if taint: unresolved.append({'code':'observation_taint_cannot_be_cleared','source_nodes':[path for path,n in mapping.items() if n['observation_taint']]})
        if p['related_theorems']: unresolved.append({'code':'theorem_dependencies_require_project_snapshot_resolution'})
        primitives=sorted({n['sort']['name'] for n in mapping.values()})
        record={'schema_version':1,'record_type':'proof_obligation','obligation_id':str(uuid4()),'project_id':candidate['project_id'],
            'created_at':now(),'candidate_ref':version_ref(candidate),'candidate_content_hash':p['candidate_content_hash'],
            'formal_ast':copy.deepcopy(p['formal_ast']),'variables':copy.deepcopy(p['variables']),'quantifiers':copy.deepcopy(p['quantifiers']),
            'assumptions':copy.deepcopy(evidence['assumptions']),'conclusion':copy.deepcopy(p['conclusion']),
            'model_scope':copy.deepcopy(p['model_scope']),'parameter_domain':copy.deepcopy(p['parameter_domain']),
            'function_bindings':functions,'definition_bindings':[{'symbol_kind':name,'resolution_status':'builtin_type_mapping',
                'lean_definition_status':'requires_pinned_core_elaboration'} for name in primitives],
            'theorem_dependencies':copy.deepcopy(p['related_theorems']),'evidence_refs':copy.deepcopy(evidence['source_refs']),
            'numerical_limitations':['Numeric evidence is context only; no floating observations were replaced by exact rationals.',
                'No-order, full optimal set, epsilon and terminal/decision semantics remain those of the source AST; unresolved functions block export.'],
            'unresolved_obligations':unresolved,'semantic_fidelity':'needs_formalization' if unresolved else 'exact_supported_ast',
            'observation_taint':taint,'type_map':mapping,'authorization':{'readiness_ref':record_ref(readiness),
                'status':readiness['payload']['status'],'source_context':readiness['payload']['source_context'],
                'source_context_hash':readiness['payload']['source_context_hash'],'evidence_source_manifest':copy.deepcopy(evidence['source_manifest'])},
            'fixture_only':snapshot['fixture_only']}
        record['content_hash']=v.canonical_hash(record); return ProofObligation.from_dict(record).to_dict()
