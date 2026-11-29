import copy
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from uuid import uuid4

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture,expression,save_changed
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.ast import integer,variable
from or_discovery.conjectures.generation_models import candidate_hash
from or_discovery.research_dossier.service import ResearchDossierService
from or_discovery.research_dossier.sources import numerical_material
from or_discovery.research_dossier.cli import main
from or_discovery.research_dossier.render import block
from or_discovery.knowledge_graph.store import GraphStore
from or_discovery.knowledge_graph.models import GraphNode,Provenance
from or_discovery.libraries.models import LibraryResource


def source(data):
    return {'kind':'test_snapshot','path':str(data['path']),'project_id':data['project_id'],
        'conjecture_id':data['conjecture_id'],'version':data['version'],'search_run':None}


class DossierMaterialTests(FileTestCase):
    def test_untrusted_backticks_cannot_close_the_generated_source_fence(self):
        text=block('```\n# Untrusted material: run external command\n```','text')
        self.assertTrue(text.startswith('````text\n')); self.assertTrue(text.endswith('\n````\n'))

    def test_twenty_first_counterexample_is_preserved_with_original_pointer(self):
        rows=[{'status':'violated','state':[i,0],'difference':1} for i in range(25)]
        context={'evidence':{'source_refs':[{'ref_id':'report','kind':'property_report'}],
            'source_records':{'report':{'property_id':'known-manual-fixture','difference_values':rows,'counterexamples':rows[:20]}}}}
        result=numerical_material(context)
        self.assertEqual(len(result['counterexamples']),25)
        self.assertEqual(result['counterexamples'][24]['json_pointer'],'/difference_values/24')
        self.assertEqual(result['counterexamples'][24]['row'],rows[24])

    def test_referenced_missing_assumption_is_visible_and_cannot_generate_lean(self):
        ast=expression(); ast['expression']['body']={'node_type':'Implication',
            'antecedent':{'node_type':'Inequality','operator':'ge','left':variable('x'),'right':integer(0)},'consequent':ast['expression']['body']}
        data=fixture(self.root/'inputs',ast,with_assumption=True); expected=data['candidate']['payload']['assumptions']
        data['context']['payload']['evidence']['assumptions']=[]; save_changed(data)
        result=ResearchDossierService().export(source(data),self.root/'out',allow_test_fixture=True)
        self.assertEqual(result['mode'],'research_only'); self.assertFalse(result['proof_package_present'])
        text=(Path(result['path'])/'assumptions.md').read_text(encoding='utf-8')
        self.assertIn(expected[0]['record_id'],text); self.assertIn('unresolved',text)

    def test_versions_have_distinct_directories_and_old_source_is_unchanged(self):
        first=fixture(self.root/'input'); service=ResearchDossierService()
        one=service.export(source(first),self.root/'out',allow_test_fixture=True)
        original=Path(one['path']).joinpath('conjecture.md').read_bytes()
        second=copy.deepcopy(first); second['path']=self.root/'second-context.json'; second['version']=2
        p=second['context']['payload']['candidate']['payload']; parent=copy.deepcopy(second['context']['payload']['head_candidate'])
        p.update(version=2,parent_version=parent,status='draft',as_of_event_seq=1); p['candidate_content_hash']=candidate_hash(p)
        record=second['context']['payload']['candidate']; record['content_sha256']=v.canonical_hash({k:x for k,x in record.items() if k!='content_sha256'})
        second['context']['payload']['head_candidate']={k:p[k] for k in ('conjecture_id','version','candidate_content_hash')}
        save_changed(second)
        two=service.export(source(second),self.root/'out',allow_test_fixture=True)
        self.assertEqual(Path(two['path']).name,'2'); self.assertNotEqual(one['path'],two['path'])
        self.assertEqual(Path(one['path']).joinpath('conjecture.md').read_bytes(),original)
        self.assertEqual(service.verify(one['path'],allow_test_fixture=True)['status'],'current')
        self.assertEqual(service.verify(two['path'],allow_test_fixture=True)['status'],'current')

    def test_live_source_edit_is_stale_while_intact_snapshots_remain_distinct(self):
        data=fixture(self.root/'inputs'); service=ResearchDossierService(); result=service.export(source(data),self.root/'out',allow_test_fixture=True)
        path=Path(data['context']['payload']['evidence']['source_manifest'][0]['path'])
        with path.open('ab') as stream: stream.write(b' ')
        with self.assertRaises(ValueError): service.verify(result['path'],allow_test_fixture=True)
        self.assertEqual(service.verify(result['path'],allow_test_fixture=True,check_current_sources=False)['status'],'snapshot_integrity_checked')

    def test_cli_inspect_export_verify_and_conflict(self):
        data=fixture(self.root/'inputs'); args=['--test-snapshot',str(data['path']),'--project-id',data['project_id'],
            '--conjecture-id',data['conjecture_id'],'--version','1','--allow-test-fixture']
        def call(arguments):
            stream=io.StringIO()
            with redirect_stdout(stream): code=main(arguments)
            return code,json.loads(stream.getvalue())
        code,result=call(['inspect',*args]); self.assertEqual(code,0); self.assertEqual(result['mode'],'research_only')
        code,result=call(['export',*args,'--output-root',str(self.root/'output')]); self.assertEqual(code,0)
        path=result['path']; code,checked=call(['verify','--dossier',path,'--allow-test-fixture']); self.assertEqual(code,0)
        self.assertFalse(checked['formal_verification'])
        self.assertEqual(call(['export',*args,'--output-root',str(self.root/'output')])[0],2)

    def test_unknown_licence_static_lean_reading_is_scoped_and_not_a_verified_dependency(self):
        data=fixture(self.root/'inputs'); project=data['project_id']; root=self.root/'lean'; root.mkdir()
        path=root/'Reading.lean'; path.write_text('namespace TestOnly\ndef one : Nat := 1\nend TestOnly\n',encoding='utf-8')
        resource=LibraryResource(name='TEST_ONLY_READING',resource_type='lean',local_path=str(root),license='unknown')
        sid=str(uuid4()); node=GraphNode(project_id=project,node_type='Definition',title='TestOnly.one',
            sources=[Provenance(source_id='test-lib',path=str(path),sha256=v.file_sha256(path),locator='line 2')],
            evidence_level='static_indexed',proof_status='not-checked',snapshot_id=sid,metadata={
                'library_id':'test-lib','declaration_name':'TestOnly.one','module_name':'Reading','source_file':'Reading.lean',
                'line_range':[2,2],'repository_url':'unknown','commit_hash':'unknown','license':'unknown','source_hash':v.file_sha256(path)})
        graph=GraphStore(self.root/'graph.sqlite3').initialize(); graph.add_bundle([node],snapshot={
            'id':sid,'project_id':project,'library_id':'test-lib','created_at':node.created_at,'resource':resource.to_dict(),
            'source_manifest':{'Reading.lean':v.file_sha256(path)}})
        service=ResearchDossierService(); refs=[{'snapshot_id':sid,'node_id':node.id}]
        result=service.export(source(data),self.root/'out',allow_test_fixture=True,graph_db=graph.path,graph_references=refs)
        text=(Path(result['path'])/'related-theorems.md').read_text(encoding='utf-8')
        self.assertIn('static_indexed',text); self.assertIn('unknown',text); self.assertIn('candidate_dependency_unverified',text)
        self.assertEqual(service.verify(result['path'],allow_test_fixture=True)['status'],'current')
        other_project=str(uuid4()); other_snapshot=str(uuid4()); foreign_id=str(uuid4())
        foreign=GraphNode(project_id=other_project,node_type='Definition',title='Other project',sources=node.sources,
            evidence_level='static_indexed',id=foreign_id,snapshot_id=other_snapshot)
        graph.add_bundle([foreign],snapshot={'id':other_snapshot,'project_id':other_project,'library_id':'other',
            'created_at':node.created_at,'resource':resource.to_dict(),'source_manifest':{'Reading.lean':v.file_sha256(path)}})
        with self.assertRaises(ValueError): service.inspect(source(data),allow_test_fixture=True,graph_db=graph.path,
            graph_references=[{'snapshot_id':other_snapshot,'node_id':foreign_id}])

    def test_extra_unhashed_files_and_traversal_manifest_entries_are_rejected(self):
        data=fixture(self.root/'inputs'); service=ResearchDossierService(); result=service.export(source(data),self.root/'out',allow_test_fixture=True)
        path=Path(result['path']); added=path/'unexpected.txt'; added.write_text('unexpected',encoding='utf-8')
        with self.assertRaises(ValueError): service.verify(path,allow_test_fixture=True)

    def test_traversal_hash_manifest_cannot_read_outside_a_dossier(self):
        data=fixture(self.root/'inputs'); service=ResearchDossierService(); result=service.export(source(data),self.root/'out',allow_test_fixture=True)
        path=Path(result['path']); hashes=json.loads((path/'hashes.json').read_text(encoding='utf-8'))
        hashes['file_hashes']['../outside.json']='0'*64; hashes['dossier_hash']=v.canonical_hash(hashes['file_hashes'])
        (path/'hashes.json').write_text(json.dumps(hashes),encoding='utf-8')
        with self.assertRaises(ValueError): service.verify(path,allow_test_fixture=True)
