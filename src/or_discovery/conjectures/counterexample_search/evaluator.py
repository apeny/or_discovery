"""Bounded typed finite AST semantics, with auditable refutation certificates.

No eval/exec, imports, attribute access or arbitrary function dispatch from data.
"""
import copy
from fractions import Fraction
import math
import time

from .. import validation as v
from ..ast import validate_ast, ASTError, decimal_text


class UnsupportedExpression(ValueError): pass
class EvaluationLimit(ValueError): pass
class InfeasiblePoint(ValueError): pass


def typed_domain_value(value,sort):
    """Decode explicit JSON overrides without silently changing numeric sorts.

    Rational overrides reuse the evaluator's exact numerator/denominator JSON
    encoding. A float is never implicitly treated as an exact rational.
    """
    name=sort['name']
    if name=='Vector':
        if type(value) is not list or len(value)!=sort['length']: raise InfeasiblePoint('invalid_state_vector')
        return tuple(typed_domain_value(x,sort['element']) for x in value)
    if name in {'Nat','Int','Rational'}:
        if name=='Rational' and type(value) is dict:
            v._obj(value,{'number_kind','numerator','denominator'},'Exact rational assignment')
            if value['number_kind']!='exact_rational': raise InfeasiblePoint('invalid_rational_encoding')
            texts=[value['numerator'],value['denominator']]
            if any(type(x) is not str or not 1<=len(x)<=129 for x in texts): raise InfeasiblePoint('invalid_rational_encoding')
            n,d=map(int,texts)
            if str(n)!=texts[0] or str(d)!=texts[1] or d<1 or math.gcd(n,d)!=1:
                raise InfeasiblePoint('noncanonical_rational_encoding')
            return Fraction(n,d)
        if type(value) is not int or abs(value).bit_length()>4096 or (name=='Nat' and value<0):
            raise InfeasiblePoint('explicit_domain_requires_exact_integer_encoding')
        return Fraction(value) if name=='Rational' else value
    if name=='Bool':
        if type(value) is not bool: raise InfeasiblePoint('invalid_boolean_domain')
        return value
    if name=='Real':
        if type(value) not in (int,float) or (type(value) is float and not math.isfinite(value)):
            raise InfeasiblePoint('invalid_real_domain')
        return value
    raise UnsupportedExpression('explicit_domain_sort_not_supported')


def json_value(value):
    if isinstance(value,Fraction): return {'number_kind':'exact_rational','numerator':str(value.numerator),'denominator':str(value.denominator)}
    if isinstance(value,tuple): return [json_value(x) for x in value]
    if isinstance(value,list): return [json_value(x) for x in value]
    if isinstance(value,dict): return {k:json_value(x) for k,x in value.items()}
    return value


class EvaluationBudget:
    def __init__(self,max_evaluations,timeout_seconds,*,clock=time.monotonic):
        self.maximum=max_evaluations; self.clock=clock; self.deadline=clock()+timeout_seconds; self.used=0
    def tick(self):
        if self.used>=self.maximum or self.remaining<=0: raise EvaluationLimit('evaluation_or_time_budget_exhausted')
        self.used+=1
    @property
    def remaining(self): return max(0.,self.deadline-self.clock())


class SafeASTEvaluator:
    def __init__(self,ast,*,sources=None,catalog=None,function_provider=None,budget=None):
        self.ast=copy.deepcopy(ast); self.sources=sources or {}; self.catalog=catalog or {}
        self.provider=function_provider; self.budget=budget or EvaluationBudget(100000,30)
        try: validate_ast(self.ast,sources=self.sources,catalog=self.catalog,_structure_only=True)
        except ASTError as exc:
            if exc.issue['code'] in {'AST_NODE_UNKNOWN','AST_CATALOG_UNAPPROVED'}: raise UnsupportedExpression(exc.issue['code']) from None
            raise
        for _,node in self._walk(self.ast['expression']):
            if node.get('node_type')=='Constant' and node.get('kind')=='decimal_observation':
                source=self.sources.get(node['source_ref'])
                if not source or source.get('record_type')!='numerical_property_report' or node['value']!=decimal_text(source['tolerance']):
                    raise ValueError('Observed decimal does not bind its exact source field.')
        self.trace=[]; self.certificates=[]; self.values={}; self.restrictions={}; self.stop=False; self.allow_extension=False

    @staticmethod
    def _walk(node,path='/expression'):
        if isinstance(node,dict):
            if 'node_type' in node: yield path,node
            for key,child in node.items():
                if isinstance(child,dict): yield from SafeASTEvaluator._walk(child,path+'/'+key)
                elif isinstance(child,list):
                    for i,value in enumerate(child): yield from SafeASTEvaluator._walk(value,path+'/'+key+'/'+str(i))

    def _value(self,value):
        packed=json_value(value); key=v.canonical_hash(packed); self.values.setdefault(key,packed); return key

    def _event(self,kind,path,env,**data):
        index=len(self.trace)
        self.trace.append({'trace_id':index,'kind':kind,'node_path':path,'bindings':json_value(env),**data})
        return index

    def _certificate(self,path,env,truth,**data):
        index=len(self.certificates)
        self.certificates.append({'certificate_id':index,'node_path':path,'bindings':json_value(env),'truth':truth,**data})
        return index

    @staticmethod
    def _number(value):
        if isinstance(value,bool) or not isinstance(value,(int,float,Fraction)): raise ValueError('Numeric scalar required.')
        if isinstance(value,float) and not math.isfinite(value): raise UnsupportedExpression('nonfinite_numeric_result')
        parts=(value.numerator,value.denominator) if isinstance(value,Fraction) else (value,) if isinstance(value,int) else ()
        if any(abs(x).bit_length()>4096 for x in parts): raise UnsupportedExpression('exact_number_size_limit')
        return value

    def _visit(self,node,env,path):
        self.budget.tick(); kind=node['node_type']
        def sub(value,label): return self._visit(value,env,path+'/'+label)
        if kind=='Constant':
            variant=node['kind']
            value=(node['value'] if variant=='boolean' else int(node['value']) if variant=='integer' else
                   Fraction(int(node['numerator']),int(node['denominator'])) if variant=='rational' else float(node['value']))
            cert=self._certificate(path,env,value) if type(value) is bool else None
            return value,True,cert
        if kind=='Variable': return env[node['symbol_id']],True,None
        if kind=='Tuple': return tuple(sub(x,f'items/{i}')[0] for i,x in enumerate(node['items'])),True,None
        if kind=='FiniteSet':
            return tuple(sub(x,f'elements/{i}')[0] for i,x in enumerate(node['elements'])),True,None
        if kind in {'Addition','Multiplication','Subtraction'}:
            if kind=='Subtraction': values=[sub(node[k],k)[0] for k in ('left','right')]
            else:
                field='terms' if kind=='Addition' else 'factors'; values=[sub(x,f'{field}/{i}')[0] for i,x in enumerate(node[field])]
            for value in values: self._number(value)
            if kind=='Subtraction': result=values[0]-values[1]
            elif kind=='Addition': result=math.fsum(values) if any(type(x) is float for x in values) else sum(values)
            else:
                result=1
                for value in values: result=self._number(result*value)
            return self._number(result),True,None
        if kind=='FunctionApplication':
            if self.provider is None: raise UnsupportedExpression('no_registered_optimization_provider')
            args=[sub(x,f'arguments/{i}')[0] for i,x in enumerate(node['arguments'])]
            result=self.provider.call(node['function_id'],args)
            metadata=self.provider.metadata(node['function_id'],args) if hasattr(self.provider,'metadata') else {}
            self._event('function',path,env,function_id=node['function_id'],arguments=json_value(args),value_ref=self._value(result),metadata=metadata)
            return result,True,None
        if kind=='IndexedVariable':
            base=sub(node['base'],'base')[0]; index=sub(node['index'],'index')[0]
            if type(index) is not int or not 0<=index<len(base): raise InfeasiblePoint('invalid_vector_index')
            return base[index],True,None
        if kind in {'Comparison','Inequality','SetMembership'}:
            if kind=='SetMembership':
                left=sub(node['element'],'element')[0]; right=sub(node['set'],'set')[0]; operator='in'; truth=left in right
            else:
                left=sub(node['left'],'left')[0]; right=sub(node['right'],'right')[0]; operator=node['operator']
                operations={'eq':lambda a,b:a==b,'ne':lambda a,b:a!=b,'lt':lambda a,b:a<b,'le':lambda a,b:a<=b,'gt':lambda a,b:a>b,'ge':lambda a,b:a>=b}
                truth=operations[operator](left,right)
            event=self._event('comparison',path,env,operator=operator,left_ref=self._value(left),right_ref=self._value(right),truth=bool(truth),
                comparison_semantics='literal_AST_bounds_no_extra_epsilon')
            return bool(truth),True,self._certificate(path,env,bool(truth),comparison_trace_id=event)
        if kind=='Implication':
            antecedent,complete,ca=sub(node['antecedent'],'antecedent')
            if antecedent is False: return True,complete,self._certificate(path,env,True,operator=kind,children=[ca],antecedent_false=True)
            consequent,done,cb=sub(node['consequent'],'consequent')
            truth=consequent if antecedent is True else True if consequent is True else None
            return truth,complete and done,self._certificate(path,env,truth,operator=kind,children=[ca,cb])
        if kind in {'LogicalAnd','LogicalOr'}:
            values=[]; certs=[]; complete=True
            for i,child in enumerate(node['operands']):
                value,done,cert=sub(child,f'operands/{i}'); values.append(value); certs.append(cert); complete=complete and done
                if self.stop and ((kind=='LogicalAnd' and value is False) or (kind=='LogicalOr' and value is True)):
                    complete=complete and i==len(node['operands'])-1; break
            truth=(False if False in values else None if None in values else True) if kind=='LogicalAnd' else (True if True in values else None if None in values else False)
            return truth,complete,self._certificate(path,env,truth,operator=kind,children=certs)
        if kind in {'ForAll','Exists'}:
            domain=sub(node['domain'],'domain')[0]; original_domain=domain; name=node['symbol_id']; selected=list(domain)
            if name in self.restrictions:
                selected=self.restrictions[name]
                if any(value not in domain for value in selected):
                    if not self.allow_extension: raise InfeasiblePoint('variable_domain_outside_conjecture')
                    if node['domain']['node_type']!='FiniteSet': raise UnsupportedExpression('optimal_set_domain_cannot_be_extended')
                    # A stencil index selects literal, guarded source inequalities. New
                    # labels would be vacuously true, not new mathematical samples.
                    guards=[n['antecedent'] for _,n in self._walk(node['body']) if n.get('node_type')=='Implication']
                    if any(any(c.get('symbol_id')==name for _,c in self._walk(g)) for g in guards):
                        raise UnsupportedExpression('guarded_stencil_labels_have_no_extension_semantics')
                    domain=tuple(selected)
            covers_domain=len(selected)==len(domain) and all(value in selected for value in domain)
            complete=covers_domain; cases=[]; values=[]
            for i,value in enumerate(selected):
                self.budget.tick(); current={**env,name:value}; self._event('assignment',path,current,quantifier=kind,value_ref=self._value(value))
                result,done,cert=self._visit(node['body'],current,path+'/body'); values.append(result)
                cases.append({'value':json_value(value),'child':cert,'truth':result}); complete=complete and done
                if kind=='ForAll' and result is False and self.stop:
                    complete=complete and i==len(selected)-1; break
            # A child can have a decisive truth without enumerating its entire
            # domain (e.g. a false inner ForAll). Coverage and truth are distinct.
            all_cases_known=covers_domain and len(cases)==len(selected) and None not in values
            if kind=='ForAll': truth=False if False in values else True if all_cases_known else None
            else: truth=True if True in values else False if all_cases_known else None
            cert=self._certificate(path,env,truth,quantifier=kind,symbol_id=name,domain_ref=self._value(domain),
                original_domain_ref=self._value(original_domain),cases=cases,complete=complete,all_cases_known=all_cases_known)
            return truth,complete,cert
        raise UnsupportedExpression('node_has_no_execution_semantics')

    def evaluate(self,*,variable_domains=None,stop_on_first_witness=False,allow_extension=False):
        symbols={s['symbol_id']:s for s in self.ast['symbols'] if s['kind']=='variable'}
        for name,domain in (variable_domains or {}).items():
            if name not in symbols or domain['sort']!=symbols[name]['sort']: raise ValueError('Variable search type/scope mismatch.')
            self.restrictions[name]=[typed_domain_value(x,domain['sort']) for x in domain['values']]
        self.stop=stop_on_first_witness; self.allow_extension=allow_extension; exhausted=False; root_id=None
        try: truth,complete,root_id=self._visit(self.ast['expression'],{},'/expression')
        except EvaluationLimit: truth=None; complete=False; exhausted=True
        root=self.certificates[root_id] if root_id is not None else {'truth':None,'cases':[],'complete':False}
        bindings=[]
        if truth is False:
            if root.get('quantifier')=='ForAll': bindings=[{root['symbol_id']:case['value']} for case in root['cases'] if case['truth'] is False]
            else: bindings=[{}]
        return {'truth':truth,'complete':complete,'budget_exhausted':exhausted,'evaluations':self.budget.used,
            'certificate':root,'certificates':self.certificates,'counterexample_bindings':bindings,
            'trace':self.trace,'values':self.values,'formal_verification':False}

