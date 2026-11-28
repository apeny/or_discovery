"""Hand-known finite logic, no optimizer or LLM needed."""
import copy
import unittest

from or_discovery.conjectures.ast import integer, variable, finite_set, quantified
from or_discovery.conjectures.counterexample_search.evaluator import SafeASTEvaluator, EvaluationBudget, UnsupportedExpression


def symbol(name):
    return {'symbol_id':name,'display_name':name,'kind':'variable','sort':{'name':'Nat'},
            'definition_ref':None,'binding':'quantified','semantic_key':None}


def formula(kind='ForAll',operator='gt',bound=0):
    return {'schema_version':1,'record_type':'mathematical_expression','symbols':[symbol('x')],
        'expression':quantified(kind,'x',finite_set([integer(0),integer(1)],{'name':'Nat'}),
            {'node_type':'Inequality','operator':operator,'left':variable('x'),'right':integer(bound)})}


class SearchEvaluatorTests(unittest.TestCase):
    def test_forall_one_false_case_is_a_refutation(self):
        result=SafeASTEvaluator(formula()).evaluate(stop_on_first_witness=True)
        self.assertFalse(result['truth'])
        self.assertEqual(result['counterexample_bindings'][0],{'x':0})

    def test_exists_one_failed_point_is_not_a_refutation(self):
        result=SafeASTEvaluator(formula('Exists')).evaluate()
        self.assertTrue(result['truth']); self.assertTrue(result['complete'])
        self.assertFalse(result['counterexample_bindings'])

    def test_exists_all_finite_points_false_requires_complete_coverage(self):
        result=SafeASTEvaluator(formula('Exists',bound=1)).evaluate()
        self.assertFalse(result['truth']); self.assertTrue(result['complete'])
        self.assertEqual(len(result['certificate']['cases']),2)

    def test_exists_partial_domain_never_claims_nonexistence(self):
        result=SafeASTEvaluator(formula('Exists',bound=1)).evaluate(variable_domains={'x':{'sort':{'name':'Nat'},'values':[0]}})
        self.assertIsNone(result['truth']); self.assertFalse(result['complete'])

    def test_implication_false_antecedent_is_not_a_witness(self):
        ast=formula(); ast['expression']['body']={'node_type':'Implication',
            'antecedent':{'node_type':'Inequality','operator':'lt','left':variable('x'),'right':integer(0)},
            'consequent':{'node_type':'Constant','kind':'boolean','value':False}}
        result=SafeASTEvaluator(ast).evaluate()
        self.assertTrue(result['truth']); self.assertFalse(result['counterexample_bindings'])

    def test_nested_quantifier_scope_has_complete_semantics(self):
        ast=formula(); ast['symbols'].append(symbol('y'))
        ast['expression']['body']=quantified('Exists','y',finite_set([integer(0),integer(1)],{'name':'Nat'}),
            {'node_type':'Comparison','operator':'eq','left':variable('x'),'right':variable('y')})
        self.assertTrue(SafeASTEvaluator(ast).evaluate()['truth'])

    def test_exists_forall_refutation_uses_a_failure_for_every_outer_point(self):
        ast=formula('Exists'); ast['symbols'].append(symbol('y'))
        ast['expression']['body']=quantified('ForAll','y',finite_set([integer(0),integer(1)],{'name':'Nat'}),
            {'node_type':'Inequality','operator':'lt','left':variable('y'),'right':integer(0)})
        result=SafeASTEvaluator(ast).evaluate(stop_on_first_witness=True)
        self.assertFalse(result['truth'])
        self.assertEqual(len(result['certificate']['cases']),2)

    def test_float_boundary_does_not_add_a_second_epsilon(self):
        from or_discovery.conjectures.ast import VALUE_KEY, NAT, REAL, STATE, observed
        ref='e:'+'1'*64; report='e:'+'2'*64
        ast={'schema_version':1,'record_type':'mathematical_expression','symbols':[
            {'symbol_id':'V','display_name':'V','kind':'function','sort':{'name':'Function','arguments':[NAT,STATE],'result':REAL},
             'definition_ref':ref,'binding':'declared_function','semantic_key':VALUE_KEY}],
            'expression':{'node_type':'Inequality','operator':'le',
                'left':{'node_type':'FunctionApplication','function_id':'V','arguments':[integer(0),{'node_type':'Tuple','items':[integer(0),integer(0)]}]},
                'right':observed(1e-9,report)}}
        class Provider:
            def __init__(self,value): self.value=value
            def call(self,*args): return self.value
        kwargs={'sources':{ref:{},report:{'record_type':'numerical_property_report','tolerance':1e-9}},
                'catalog':{'V':{'semantic_key':VALUE_KEY,'definition_ref':ref}}}
        self.assertTrue(SafeASTEvaluator(ast,function_provider=Provider(1e-9),**kwargs).evaluate()['truth'])
        self.assertFalse(SafeASTEvaluator(ast,function_provider=Provider(1e-9+1e-12),**kwargs).evaluate()['truth'])

    def test_node_budget_returns_inconclusive_not_success(self):
        result=SafeASTEvaluator(formula('Exists',bound=1),budget=EvaluationBudget(2,30)).evaluate()
        self.assertIsNone(result['truth']); self.assertFalse(result['complete']); self.assertTrue(result['budget_exhausted'])

    def test_logical_or_and_arithmetic_have_actual_values(self):
        ast=formula(); ast['expression']['body']={'node_type':'LogicalOr','operands':[
            {'node_type':'Comparison','operator':'eq','left':variable('x'),'right':integer(0)},
            {'node_type':'Inequality','operator':'gt','left':{'node_type':'Subtraction',
                'left':{'node_type':'Multiplication','factors':[integer(2),variable('x')]},'right':integer(1)},'right':integer(0)}]}
        result=SafeASTEvaluator(ast).evaluate(); self.assertTrue(result['truth'])
        self.assertTrue(any(row['kind']=='comparison' for row in result['trace']))

    def test_illegal_ast_and_unknown_function_never_execute(self):
        ast=formula(); ast['expression']['body']={'node_type':'RunPython','code':'raise RuntimeError()'}
        with self.assertRaises(UnsupportedExpression): SafeASTEvaluator(ast)
        ast=formula(); ast['expression']['body']['left']=variable('unbound')
        with self.assertRaises(ValueError): SafeASTEvaluator(ast)

    def test_variable_domain_extension_rejected_in_conjecture_mode(self):
        with self.assertRaises(ValueError):
            SafeASTEvaluator(formula()).evaluate(variable_domains={'x':{'sort':{'name':'Nat'},'values':[0,1,2]}})

    def test_explicit_extension_is_a_separately_recorded_finite_domain(self):
        result=SafeASTEvaluator(formula(operator='le',bound=1)).evaluate(
            variable_domains={'x':{'sort':{'name':'Nat'},'values':[0,1,2]}},allow_extension=True)
        self.assertFalse(result['truth'])
        root=result['certificate']
        self.assertEqual(result['values'][root['original_domain_ref']],[0,1])
        self.assertEqual(result['values'][root['domain_ref']],[0,1,2])

    def test_guarded_stencil_indices_cannot_create_vacuous_extension_samples(self):
        ast=formula(); ast['expression']['body']={'node_type':'Implication',
            'antecedent':{'node_type':'Comparison','operator':'eq','left':variable('x'),'right':integer(0)},
            'consequent':{'node_type':'Constant','kind':'boolean','value':True}}
        with self.assertRaises(UnsupportedExpression):
            SafeASTEvaluator(ast).evaluate(variable_domains={'x':{'sort':{'name':'Nat'},'values':[0,1,2]}},allow_extension=True)

    def test_unregistered_function_application_is_unsupported(self):
        ast=formula(); ast['expression']['body']['left']={'node_type':'FunctionApplication','function_id':'run_arbitrary_code','arguments':[]}
        with self.assertRaises(UnsupportedExpression): SafeASTEvaluator(ast)

    def test_timeout_is_inconclusive_and_preserves_partial_trace(self):
        ticks=iter([0.,0.,2.]); budget=EvaluationBudget(100,1.,clock=lambda:next(ticks))
        result=SafeASTEvaluator(formula(),budget=budget).evaluate()
        self.assertIsNone(result['truth']); self.assertTrue(result['budget_exhausted'])

    def test_typed_integer_and_rational_domains_reject_inexact_float_assignments(self):
        for sort_name in ('Int','Rational'):
            with self.subTest(sort=sort_name):
                ast=formula(); sort={'name':sort_name}
                ast['symbols'][0]['sort']=sort; ast['expression']['domain']['element_sort']=sort
                with self.assertRaises(ValueError):
                    SafeASTEvaluator(ast).evaluate(variable_domains={'x':{'sort':sort,'values':[.5]}},allow_extension=True)

    def test_exact_rational_witness_assignment_can_be_rechecked_without_rounding(self):
        ast=formula(operator='ge'); sort={'name':'Rational'}; ast['symbols'][0]['sort']=sort
        ast['expression']['domain']={'node_type':'FiniteSet','element_sort':sort,'elements':[
            {'node_type':'Constant','kind':'rational','numerator':'-1','denominator':'2'}]}
        first=SafeASTEvaluator(ast).evaluate(); self.assertFalse(first['truth'])
        binding=first['counterexample_bindings'][0]['x']
        second=SafeASTEvaluator(ast).evaluate(variable_domains={'x':{'sort':sort,'values':[binding]}})
        self.assertFalse(second['truth']); self.assertTrue(second['complete'])

