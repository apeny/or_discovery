import copy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture,expression,save_changed
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.ast import NAT,BOOL,variable,integer,quantified,finite_set,observed
from or_discovery.proof_preparation.models import PreparationError,rehash
from or_discovery.proof_preparation.symbols import MathematicalDefinitionResolver
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.readiness import ProofReadinessValidator,symbol_catalog
from or_discovery.proof_preparation.obligations import ProofObligationBuilder,typed_nodes
from or_discovery.proof_preparation.lean_backend import LeanBackend
from or_discovery.libraries.models import LibraryResource


class ProofSymbolTests(FileTestCase):
    def test_unknown_definition_and_numeric_model_are_unresolved(self):
        resolver=MathematicalDefinitionResolver(); self.assertEqual(resolver.resolve_definition('unknown',None)['resolution_status'],'unresolved')
        scope={'semantic_bindings':[{'symbol_id':'V','semantic_key':'inventory.value.numeric.v1','definition_ref_ids':['r1']}],
            'model_versions':['1'],'configuration_refs':[]}
        binding=resolver.resolve_function('V',scope)
        self.assertEqual(binding['resolution_status'],'unresolved'); self.assertTrue(binding['observation_taint'])
        self.assertEqual(len(binding['source_hash']),64); self.assertEqual(binding['lean_definition_status'],'unresolved')
        resolver=MathematicalDefinitionResolver(source_records={'r1':{'horizon':2,'configuration':{'capacity':3}}})
        for key in ('inventory.value.numeric.v1','inventory.optimal_actions.epsilon.v1','inventory.optimal_actions.float_strict.v1'):
            with self.subTest(semantic_key=key):
                scope['semantic_bindings'][0]['semantic_key']=key; binding=resolver.resolve_function('V',scope)
                self.assertEqual(binding['semantic_key'],key); self.assertEqual(binding['resolution_status'],'unresolved')
                self.assertEqual(binding['period_semantics'],[{'decision_periods':[0,1],'terminal_period':2}])

    def test_definition_cross_project_rejected(self):
        resolver=MathematicalDefinitionResolver(source_records={'r':{'project_id':'first'}})
        with self.assertRaises(PreparationError): resolver.resolve_definition('r','second')

    def test_static_lean_reference_preserves_snapshot_provenance_and_unknown_license(self):
        root=self.root/'reference'; root.mkdir(); source=root/'Definition.lean'
        source.write_text('namespace TestOnly\ndef one : Nat := 1\nend TestOnly\n',encoding='utf-8')
        resource=LibraryResource(name='TEST_ONLY',description='Static test only',repository_url='https://example.org/test',domain=['unknown'],
            resource_type='lean',programming_language='Lean',runtime='unknown',version='unknown',commit_hash='unknown',license='unknown',
            capabilities=['definitions'],dependencies=[],integration_method='read-only',local_path=str(root),review_status='unknown',security_notes=['TEST ONLY']).to_dict()
        project=str(uuid4()); snapshot=str(uuid4()); node_id=str(uuid4()); node=SimpleNamespace(id=node_id,project_id=project,snapshot_id=snapshot,node_type='Definition',proof_status='not-checked',evidence_level='static_indexed',metadata={
            'library_id':'lib','declaration_name':'TestOnly.one','module_name':'Definition','source_file':'Definition.lean','line_range':[2,2],
            'repository_url':resource['repository_url'],'commit_hash':'unknown','license':'unknown','source_hash':v.file_sha256(source)})
        graph=Mock(); graph.get_node.return_value=node; graph.get_snapshot.return_value={'library_id':'lib','project_id':project,'resource':resource,'source_manifest':{'Definition.lean':v.file_sha256(source)}}
        resolver=MathematicalDefinitionResolver(graph_store=graph); result=resolver.resolve_theorem(node_id,project,snapshot_id=snapshot)
        graph.get_node.assert_called_once_with(project,node_id); graph.get_snapshot.assert_called_once_with(project,snapshot)
        self.assertEqual(result['license'],'unknown'); self.assertEqual(result['proof_status'],'not-checked')
        self.assertEqual(result['resolution_status'],'candidate_dependency_unverified'); self.assertFalse(result['formal_verification'])
        source.write_text('changed',encoding='utf-8')
        with self.assertRaises(PreparationError): resolver.resolve_theorem(node_id,project,snapshot_id=snapshot)


class LeanTypeTests(FileTestCase):
    def build(self,ast):
        data=fixture(self.root,ast); registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
        snapshot=registry.snapshot(data['project_id'],data['conjecture_id'],1); ready=ProofReadinessValidator(registry).inspect(data['project_id'],data['conjecture_id'],1)
        return ProofObligationBuilder().build(data['candidate'],snapshot,ready)

    def test_bool_variable_is_converted_to_prop_explicitly(self):
        ast=expression(); ast['symbols'][0]['sort']=BOOL
        ast['expression']=quantified('ForAll','x',finite_set([{'node_type':'Constant','kind':'boolean','value':True}],BOOL),variable('x'))
        source=LeanBackend().translate(self.build(ast))['source']; self.assertIn('v_x : Bool',source); self.assertIn('(v_x = true)',source)

    def test_vector_index_preserves_dimension_and_fin_bound(self):
        pair={'node_type':'Tuple','items':[integer(2),integer(3)]}
        ast={'schema_version':1,'record_type':'mathematical_expression','symbols':[],'expression':{
            'node_type':'Comparison','operator':'eq','left':{'node_type':'IndexedVariable','base':pair,'index':integer(1)},'right':integer(3)}}
        source=LeanBackend().translate(self.build(ast))['source']; self.assertIn('Fin 2',source); self.assertIn('⟨1, by decide⟩',source)

    def test_empty_quantifier_domain_is_not_positive_coverage(self):
        ast=expression(); ast['expression']['domain']=finite_set([],NAT)
        data=fixture(self.root,ast); registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
        self.assertNotEqual(ProofReadinessValidator(registry).inspect(data['project_id'],data['conjecture_id'],1)['payload']['status'],'ready_for_preparation')

    def test_bool_and_prop_nested_equality_cannot_silently_change_types(self):
        ast={'schema_version':1,'record_type':'mathematical_expression','symbols':[],'expression':{
            'node_type':'Comparison','operator':'eq','left':{'node_type':'Comparison','operator':'eq','left':integer(1),'right':integer(1)},
            'right':{'node_type':'Constant','kind':'boolean','value':True}}}
        with self.assertRaises(PreparationError): LeanBackend().translate(self.build(ast))

    def test_real_backend_never_substitutes_float(self):
        ast=expression(); ast['symbols'][0]['sort']={'name':'Real'}; ast['expression']['domain']=finite_set([integer(0)],{'name':'Real'})
        with self.assertRaises(PreparationError): LeanBackend().translate(self.build(ast))

    def test_observed_decimal_remains_tainted_and_not_rationalized(self):
        ast={'schema_version':1,'record_type':'mathematical_expression','symbols':[],'expression':{'node_type':'Comparison','operator':'eq',
            'left':observed(.8500000000000001,'r1'),'right':observed(.8500000000000001,'r1')}}
        mapping=typed_nodes(ast,{'r1':{'record_type':'numerical_property_report','tolerance':.8500000000000001}},{});
        self.assertTrue(mapping['/expression']['observation_taint']); self.assertEqual(mapping['/expression/left']['sort'],{'name':'Real'})
        self.assertEqual(ast['expression']['left']['kind'],'decimal_observation'); self.assertEqual(ast['expression']['left']['value'],'0.8500000000000001')

    def test_ast_free_variable_is_rejected(self):
        ast=expression(); ast['expression']['body']['left']=variable('missing')
        from or_discovery.conjectures.ast import validate_ast
        with self.assertRaises(ValueError): validate_ast(ast)
