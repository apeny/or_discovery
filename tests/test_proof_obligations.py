import copy

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture,expression
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.ast import integer,variable,quantified,finite_set,NAT,observed
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.readiness import ProofReadinessValidator
from or_discovery.proof_preparation.obligations import ProofObligationBuilder
from or_discovery.proof_preparation.lean_backend import LeanBackend
from or_discovery.proof_preparation.models import PreparationError


class ProofObligationTests(FileTestCase):
    def build(self,ast=None):
        data=fixture(self.root,ast); registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
        snapshot=registry.snapshot(data['project_id'],data['conjecture_id'],1)
        ready=ProofReadinessValidator(registry).inspect(data['project_id'],data['conjecture_id'],1)
        return ProofObligationBuilder().build(data['candidate'],snapshot,ready),data

    def test_ir_preserves_ast_quantifiers_sources_and_candidate_hash(self):
        obligation,data=self.build()
        self.assertEqual(obligation['formal_ast'],data['candidate']['payload']['formal_ast'])
        self.assertEqual(obligation['quantifiers'],data['candidate']['payload']['quantifiers'])
        self.assertEqual(obligation['candidate_content_hash'],data['candidate']['payload']['candidate_content_hash'])
        self.assertFalse(obligation['observation_taint']); self.assertTrue(obligation['evidence_refs'])

    def test_forall_exists_and_nested_order_are_retained(self):
        ast=expression(); sym=copy.deepcopy(ast['symbols'][0]); sym.update(symbol_id='y',display_name='y'); ast['symbols'].append(sym)
        ast['expression']['body']=quantified('Exists','y',finite_set([integer(0),integer(1)],NAT),
            {'node_type':'Comparison','operator':'eq','left':variable('x'),'right':variable('y')})
        obligation,_=self.build(ast); text=LeanBackend().translate(obligation)['source']
        self.assertLess(text.index('∀'),text.index('∃')); self.assertIn('v_x = v_y',text)

    def test_implication_is_not_dropped(self):
        ast=expression(); body=ast['expression']['body']; ast['expression']['body']={'node_type':'Implication',
            'antecedent':{'node_type':'Inequality','operator':'ge','left':variable('x'),'right':integer(0)},'consequent':body}
        obligation,_=self.build(ast); text=LeanBackend().translate(obligation)['source']
        self.assertIn('≥',text); self.assertGreaterEqual(text.count('→'),2)

    def test_nat_subtraction_is_integer_subtraction(self):
        ast={'schema_version':1,'record_type':'mathematical_expression','symbols':[],
            'expression':{'node_type':'Comparison','operator':'eq','left':{'node_type':'Subtraction','left':integer(0),'right':integer(1)},'right':integer(-1)}}
        obligation,_=self.build(ast); source=LeanBackend().translate(obligation)['source']
        self.assertIn('Int.ofNat',source); self.assertIn('Int',source)
        self.assertEqual(obligation['type_map']['/expression/left']['sort'],{'name':'Int'})

    def test_exact_rational_is_not_a_float(self):
        half={'node_type':'Constant','kind':'rational','numerator':'1','denominator':'2'}
        ast={'schema_version':1,'record_type':'mathematical_expression','symbols':[],
            'expression':{'node_type':'Comparison','operator':'eq','left':half,'right':copy.deepcopy(half)}}
        obligation,_=self.build(ast); source=LeanBackend().translate(obligation)['source']
        self.assertIn('Rat',source); self.assertFalse(obligation['observation_taint']); self.assertNotIn('0.5',source)

    def test_backend_rejects_tainted_observation_and_unknown_ast(self):
        obligation,data=self.build(); altered=copy.deepcopy(obligation); altered['observation_taint']=True
        altered['content_hash']=v.canonical_hash({k:x for k,x in altered.items() if k!='content_hash'})
        with self.assertRaises(PreparationError): LeanBackend().translate(altered)
        altered=copy.deepcopy(obligation); altered['formal_ast']['expression']['body']['node_type']='ExecutePython'
        altered['content_hash']=v.canonical_hash({k:x for k,x in altered.items() if k!='content_hash'})
        with self.assertRaises((ValueError,PreparationError)): LeanBackend().translate(altered)

    def test_dimension_errors_and_unknown_functions_fail_closed(self):
        from or_discovery.conjectures.ast import validate_ast
        ast=expression(); ast['expression']['body']['left']={'node_type':'FunctionApplication','function_id':'unbound','arguments':[]}
        with self.assertRaises(ValueError): validate_ast(ast)
        ast={'schema_version':1,'record_type':'mathematical_expression','symbols':[],
            'expression':{'node_type':'Comparison','operator':'eq','left':{'node_type':'Tuple','items':[integer(0),integer(1)]},
                'right':{'node_type':'Tuple','items':[integer(0)]}}}
        with self.assertRaises(ValueError): validate_ast(ast)

    def test_confirmed_assumption_is_an_actual_lean_implication(self):
        ast=expression(); ast['expression']['body']={'node_type':'Implication',
            'antecedent':{'node_type':'Inequality','operator':'ge','left':variable('x'),'right':integer(0)},
            'consequent':ast['expression']['body']}
        data=fixture(self.root,ast,with_assumption=True); registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
        ready=ProofReadinessValidator(registry).inspect(data['project_id'],data['conjecture_id'],1)
        self.assertEqual(ready['payload']['status'],'ready_for_preparation',ready)
        obligation=ProofObligationBuilder().build(data['candidate'],registry.snapshot(data['project_id'],data['conjecture_id'],1),ready)
        self.assertEqual(len(obligation['assumptions']),1); source=LeanBackend().translate(obligation)['source']
        self.assertIn('≥',source); self.assertGreaterEqual(source.count('→'),2)
