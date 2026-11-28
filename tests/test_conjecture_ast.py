"""AST typing and scope are independent of numerical truth."""
import copy
import unittest

from or_discovery.conjectures.ast import validate_ast, ASTError, integer, variable, quantified, finite_set


def fixture(quantifier='ForAll'):
    return {'schema_version':1,'record_type':'mathematical_expression',
            'symbols':[{'symbol_id':'x','display_name':'x','kind':'variable','sort':{'name':'Nat'},
                        'definition_ref':None,'binding':'quantified','semantic_key':None}],
            'expression':quantified(quantifier,'x',finite_set([integer(0),integer(1)],{'name':'Nat'}),
                    {'node_type':'Inequality','operator':'ge','left':variable('x'),'right':integer(0)})}


class ASTTests(unittest.TestCase):
    def test_round_trip_forall_and_exists_remain_distinct(self):
        a, b = fixture(), fixture('Exists')
        self.assertEqual(validate_ast(a)['sort'], {'name':'Bool'})
        self.assertEqual(validate_ast(b)['sort'], {'name':'Bool'})
        self.assertNotEqual(a, b)

    def test_free_variable_and_self_referential_domain_rejected(self):
        a = fixture(); a['expression']['domain']['elements'] = [variable('x')]
        with self.assertRaises(ASTError): validate_ast(a)

    def test_bool_is_not_numeric_and_extra_fields_rejected(self):
        a = fixture(); a['expression']['body']['right'] = {'node_type':'Constant','kind':'boolean','value':True}
        with self.assertRaises(ASTError): validate_ast(a)
        a = fixture(); a['expression']['eval'] = 'print(1)'
        with self.assertRaises(ASTError): validate_ast(a)

    def test_nat_subtraction_promotes_to_int(self):
        a = fixture(); a['expression']['body']['left'] = {'node_type':'Subtraction','left':integer(0),'right':integer(1)}
        self.assertEqual(validate_ast(a)['sort'], {'name':'Bool'})

    def test_unknown_function_unbounded_index_and_sibling_scope_rejected(self):
        a = fixture(); a['expression']['body']['left'] = {'node_type':'FunctionApplication','function_id':'evil','arguments':[]}
        with self.assertRaises(ASTError): validate_ast(a)
        a = fixture(); branch = copy.deepcopy(a['expression']['body'])
        a['expression'] = {'node_type':'LogicalAnd','operands':[a['expression'],branch]}
        with self.assertRaises(ASTError): validate_ast(a)

    def test_observed_decimal_requires_actual_source_and_is_not_exact(self):
        a = fixture(); a['expression']['body']['right'] = {'node_type':'Constant','kind':'decimal_observation','value':'0.1','source_ref':'e:'+'0'*64}
        with self.assertRaises(ASTError): validate_ast(a)

