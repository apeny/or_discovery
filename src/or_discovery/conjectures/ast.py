"""Typed finite-observation AST. Validation only: no interpreter or eval."""
import math
import json
import re
from decimal import Decimal

from . import validation as v

NUMBERS = ('Nat', 'Int', 'Rational', 'Real')
BOOL = {'name':'Bool'}
NAT = {'name':'Nat'}
REAL = {'name':'Real'}
STATE = {'name':'Vector', 'element':NAT, 'length':2}
VALUE_KEY = 'inventory.value.numeric.v1'
EPSILON_KEY = 'inventory.optimal_actions.epsilon.v1'
STRICT_KEY = 'inventory.optimal_actions.float_strict.v1'
SIGNATURES = {VALUE_KEY: ([NAT,STATE], REAL),
              EPSILON_KEY: ([NAT,STATE,REAL], {'name':'Set','element':STATE}),
              STRICT_KEY: ([NAT,STATE], {'name':'Set','element':STATE})}


class ASTError(ValueError):
    def __init__(self, code, path, message):
        self.issue = {'code':code, 'node_path':path, 'message':message,
                      'related_symbol_id':None, 'severity':'blocking'}
        super().__init__(f'{code} at {path}: {message}')


def integer(value):
    if type(value) is not int:
        raise ValueError('Exact integers cannot be inferred from floats or booleans.')
    return {'node_type':'Constant','kind':'integer','value':str(value)}


def variable(name):
    return {'node_type':'Variable','symbol_id':name}


def finite_set(elements, element_sort):
    unique = {v.canonical_hash(e): e for e in elements}
    return {'node_type':'FiniteSet','element_sort':element_sort,
            'elements':sorted(unique.values(), key=lambda x: json.dumps(x,sort_keys=True,separators=(',',':')))}


def quantified(kind, symbol, domain, body):
    return {'node_type':kind,'binder_id':'b_'+symbol,'symbol_id':symbol,'domain':domain,'body':body}


def decimal_text(value):
    result = format(Decimal(str(value)), 'f')
    if '.' in result:
        result = result.rstrip('0').rstrip('.')
    return '0' if result in ('-0','') else result


def observed(value, ref_id):
    return {'node_type':'Constant','kind':'decimal_observation','value':decimal_text(value),'source_ref':ref_id}


def _sort(sort):
    if type(sort) is not dict:
        raise ValueError('Invalid sort.')
    name = sort.get('name')
    if name in NUMBERS+('Bool',):
        v._obj(sort, {'name'}, 'ScalarSort')
    elif name == 'Vector':
        v._obj(sort, {'name','element','length'}, 'VectorSort'); _sort(sort['element'])
        if sort['element']['name'] not in NUMBERS: raise ValueError('Vector elements must be numeric.')
        v._integer(sort['length'],'length',1,16)
    elif name == 'Set':
        v._obj(sort, {'name','element'}, 'SetSort'); _sort(sort['element'])
        if sort['element']['name'] in {'Set','Function'}: raise ValueError('Nested sets are unsupported.')
    elif name == 'Function':
        v._obj(sort, {'name','arguments','result'}, 'FunctionSort')
        for s in v._array(sort['arguments'],'arguments',maximum=8):
            _sort(s)
            if s['name']=='Function': raise ValueError('No higher-order functions.')
        _sort(sort['result'])
        if sort['result']['name']=='Function': raise ValueError('No higher-order results.')
    else:
        raise ValueError('Unknown sort.')
    return sort


def _fits(actual, target):
    return actual == target or (actual.get('name') in NUMBERS and target.get('name') in NUMBERS
                               and NUMBERS.index(actual['name']) <= NUMBERS.index(target['name']))


def validate_ast(value, *, sources=None, catalog=None, _structure_only=False):
    """catalog is application-owned concrete bindings, never supplied by an LLM.

    Each function has a fixed builtin signature and a closed list of saved literal
    calls; no function is executed. Observed constants bind report.tolerance.
    """
    sources, catalog = sources or {}, catalog or {}
    def fail(code, path, message): raise ASTError(code,path,message)
    try:
        v._json_tree(value)
        if len(json.dumps(value).encode('utf-8')) > 1024*1024:
            fail('AST_LIMIT_EXCEEDED','', 'AST exceeds 1 MiB.')
        v._obj(value, {'schema_version','record_type','symbols','expression'}, 'AST')
        v._literal(value['schema_version'],1,'AST version')
        v._literal(value['record_type'],'mathematical_expression','AST type')
        symbols = {}
        for symbol in v._array(value['symbols'],'symbols',maximum=128):
            v._obj(symbol, {'symbol_id','display_name','kind','sort','definition_ref','binding','semantic_key'},'Symbol')
            name = symbol['symbol_id']
            if type(name) is not str or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',name) or name in symbols:
                fail('AST_SYMBOL_DUPLICATE','/symbols','Invalid/duplicate symbol identifier.')
            display = symbol['display_name']
            if type(display) is not str or not 1 <= len(display) <= 80 or any(ord(c)<32 for c in display):
                fail('AST_LITERAL_INVALID','/symbols','Invalid display name.')
            _sort(symbol['sort'])
            if symbol['kind']=='variable':
                if symbol['binding']!='quantified' or symbol['definition_ref'] is not None or symbol['semantic_key'] is not None or symbol['sort']['name']=='Function':
                    fail('AST_TYPE_MISMATCH','/symbols','Invalid quantified variable.')
            elif symbol['kind']=='function':
                binding = catalog.get(name)
                key = symbol['semantic_key']
                if symbol['binding']!='declared_function' or not binding or key not in SIGNATURES:
                    fail('AST_CATALOG_UNAPPROVED','/symbols','Function is not in the concrete trusted catalog.')
                arguments, result = SIGNATURES[key]
                if symbol['sort'] != {'name':'Function','arguments':arguments,'result':result} or binding['semantic_key']!=key or binding['definition_ref']!=symbol['definition_ref'] or symbol['definition_ref'] not in sources:
                    fail('AST_SOURCE_UNRESOLVED','/symbols','Function signature/source binding differs.')
            else:
                fail('AST_CATALOG_UNAPPROVED','/symbols','Only variables and concretely bound numerical functions are implemented.')
            symbols[name] = symbol
        bound, binders = set(), set()
        work = 0
        def infer(node, env, path, depth=0):
            nonlocal work
            work += 1
            if work>2048 or depth>32: fail('AST_LIMIT_EXCEEDED',path,'AST work/depth limit exceeded.')
            if type(node) is not dict: fail('AST_FIELD_MISSING',path,'Node must be an object.')
            kind = node.get('node_type')
            def shape(*fields): v._obj(node, {'node_type',*fields},kind or 'node')
            def sub(n, suffix): return infer(n,env,path+'/'+suffix,depth+1)
            if kind=='Constant':
                literal = node.get('kind')
                if literal=='boolean':
                    shape('kind','value')
                    if type(node['value']) is not bool: fail('AST_LITERAL_INVALID',path,'Not a boolean.')
                    return BOOL, False
                if literal=='integer':
                    shape('kind','value'); text=node['value']
                    if type(text) is not str or not re.fullmatch(r'0|-?[1-9][0-9]{0,127}',text): fail('AST_LITERAL_INVALID',path,'Noncanonical integer.')
                    return {'name':'Int' if text.startswith('-') else 'Nat'},False
                if literal=='rational':
                    shape('kind','numerator','denominator')
                    n,d = node['numerator'],node['denominator']
                    if type(n) is not str or type(d) is not str or not re.fullmatch(r'0|-?[1-9][0-9]{0,127}',n) or not re.fullmatch(r'[1-9][0-9]{0,127}',d) or int(d)==1 or math.gcd(int(n),int(d))!=1:
                        fail('AST_LITERAL_INVALID',path,'Noncanonical rational.')
                    return {'name':'Rational'},False
                if literal=='decimal_observation':
                    shape('kind','value','source_ref'); text=node['value']
                    if type(text) is not str or len(text)>258 or not re.fullmatch(r'(?:0|-?[1-9][0-9]*)(?:\.[0-9]*[1-9])?|-0\.[0-9]*[1-9]',text): fail('AST_LITERAL_INVALID',path,'Noncanonical observed decimal.')
                    digits=text.lstrip('-').replace('.','').lstrip('0')
                    if len(digits)>128 or ('.' in text and len(text.split('.')[1])>128):
                        fail('AST_LITERAL_INVALID',path,'Observed decimal precision exceeds the contract.')
                    source = sources.get(node['source_ref'])
                    if node['source_ref'] not in sources or (not _structure_only and (not source or source.get('record_type')!='numerical_property_report' or text!=decimal_text(source['tolerance']))):
                        fail('AST_SOURCE_UNRESOLVED',path,'Observation is not the bound source tolerance field.')
                    return REAL, True
                fail('AST_LITERAL_INVALID',path,'Unknown constant kind.')
            if kind=='Variable':
                shape('symbol_id'); name=node['symbol_id']
                if name not in env: fail('AST_FREE_VARIABLE',path,'Variable is not visible in this scope.')
                return symbols[name]['sort'], False
            if kind in {'ForAll','Exists'}:
                shape('binder_id','symbol_id','domain','body'); name=node['symbol_id']; binder=node['binder_id']
                if type(binder) is not str or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',binder) or binder in binders or name in bound:
                    fail('AST_BINDER_DUPLICATE',path,'Duplicate/invalid binding.')
                if name not in symbols or symbols[name]['kind']!='variable': fail('AST_SYMBOL_UNKNOWN',path,'Quantified symbol is missing.')
                domain, taint = sub(node['domain'],'domain')  # domain sees outer scope only
                if domain != {'name':'Set','element':symbols[name]['sort']}: fail('AST_TYPE_MISMATCH',path,'Quantifier domain sort differs.')
                binders.add(binder); bound.add(name)
                if len(env)>=16: fail('AST_LIMIT_EXCEEDED',path,'Too many nested quantifiers.')
                result, t = infer(node['body'],env|{name},path+'/body',depth+1)
                if result!=BOOL: fail('AST_TYPE_MISMATCH',path,'Quantified body must be Bool.')
                return BOOL, taint or t
            if kind in {'Addition','Multiplication','Subtraction'}:
                field = 'terms' if kind=='Addition' else 'factors'
                if kind=='Subtraction':
                    shape('left','right'); parts=[sub(node['left'],'left'),sub(node['right'],'right')]
                else:
                    shape(field); parts=[sub(n,f'{field}/{i}') for i,n in enumerate(v._array(node[field],field,2,64 if kind=='Addition' else 16))]
                if any(s['name'] not in NUMBERS for s,_ in parts): fail('AST_TYPE_MISMATCH',path,'Arithmetic requires numeric scalars.')
                rank=max(NUMBERS.index(s['name']) for s,_ in parts)
                if kind=='Subtraction': rank=max(1,rank)
                return {'name':NUMBERS[rank]},any(t for _,t in parts)
            if kind in {'Comparison','Inequality'}:
                shape('operator','left','right'); left,tl=sub(node['left'],'left'); right,tr=sub(node['right'],'right')
                if kind=='Inequality':
                    if node['operator'] not in {'lt','le','gt','ge'} or left['name'] not in NUMBERS or right['name'] not in NUMBERS: fail('AST_TYPE_MISMATCH',path,'Invalid ordered comparison.')
                elif node['operator'] not in {'eq','ne'} or not (_fits(left,right) or _fits(right,left)):
                    fail('AST_TYPE_MISMATCH',path,'Invalid equality comparison.')
                return BOOL,tl or tr
            if kind in {'LogicalAnd','LogicalOr','Implication'}:
                if kind=='Implication':
                    shape('antecedent','consequent'); parts=[sub(node[k],k) for k in ('antecedent','consequent')]
                else:
                    shape('operands'); parts=[sub(n,f'operands/{i}') for i,n in enumerate(v._array(node['operands'],'operands',2,64))]
                if any(s!=BOOL for s,_ in parts): fail('AST_TYPE_MISMATCH',path,'Logical operands must be Bool.')
                return BOOL,any(t for _,t in parts)
            if kind=='FunctionApplication':
                shape('function_id','arguments'); name=node['function_id']; symbol=symbols.get(name)
                if not symbol or symbol['kind']!='function': fail('AST_CATALOG_UNAPPROVED',path,'Unknown function.')
                args=v._array(node['arguments'],'arguments',maximum=8); signature=symbol['sort']
                parts=[sub(a,f'arguments/{i}') for i,a in enumerate(args)]
                if len(parts)!=len(signature['arguments']) or any(not _fits(s,target) for (s,_),target in zip(parts,signature['arguments'])): fail('AST_TYPE_MISMATCH',path,'Function signature mismatch.')
                if not _structure_only and v.canonical_hash(args) not in catalog[name]['allowed_calls']:
                    fail('AST_DOMAIN_OBLIGATION',path,'Call not in saved observations; no interpolation.')
                return signature['result'],True
            if kind=='IndexedVariable':
                shape('base','index'); base,tb=sub(node['base'],'base'); index,ti=sub(node['index'],'index')
                literal=node['index']
                if base['name']!='Vector' or index!=NAT or literal.get('node_type')!='Constant' or literal.get('kind')!='integer' or not 0<=int(literal['value'])<base['length']:
                    fail('AST_INDEX_UNBOUNDED',path,'Index must be an in-range literal Nat.')
                return base['element'],tb or ti
            if kind=='Tuple':
                shape('items'); parts=[sub(n,f'items/{i}') for i,n in enumerate(v._array(node['items'],'items',1,16))]
                if any(s['name'] not in NUMBERS for s,_ in parts): fail('AST_TYPE_MISMATCH',path,'Tuple must be numeric.')
                return {'name':'Vector','element':{'name':NUMBERS[max(NUMBERS.index(s['name']) for s,_ in parts)]},'length':len(parts)},any(t for _,t in parts)
            if kind=='FiniteSet':
                shape('element_sort','elements'); target=_sort(node['element_sort'])
                if target['name'] in {'Set','Function'}: fail('AST_TYPE_MISMATCH',path,'Unsupported set element sort.')
                elements=v._array(node['elements'],'elements',maximum=1024,unique=True)
                parts=[sub(n,f'elements/{i}') for i,n in enumerate(elements)]
                if any(not _fits(s,target) for s,_ in parts): fail('AST_TYPE_MISMATCH',path,'Set element sort differs.')
                return {'name':'Set','element':target},any(t for _,t in parts)
            if kind=='SetMembership':
                shape('element','set'); element,te=sub(node['element'],'element'); domain,td=sub(node['set'],'set')
                if domain.get('name')!='Set' or not _fits(element,domain['element']): fail('AST_TYPE_MISMATCH',path,'Membership sort differs.')
                return BOOL,te or td
            fail('AST_NODE_UNKNOWN',path,'Node not implemented in the current finite-template subset.')
        sort, taint = infer(value['expression'],set(),'/expression')
        if sort!=BOOL: fail('AST_TYPE_MISMATCH','/expression','Root expression must be Bool.')
        if bound != {s for s,d in symbols.items() if d['kind']=='variable'}: fail('AST_FREE_VARIABLE','/symbols','Unused/unbound variable declaration.')
        return {'sort':sort,'observation_taint':taint,'node_count':work}
    except ASTError:
        raise
    except (ValueError,KeyError,TypeError,OverflowError) as exc:
        raise ASTError('AST_SCHEMA_INVALID','',str(exc)) from exc

