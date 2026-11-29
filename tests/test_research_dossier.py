import copy
import json
from pathlib import Path
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture,save_changed
from or_discovery.conjectures import validation as v
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.service import ProofPreparationService
from or_discovery.research_dossier.service import ResearchDossierService


def request(data):
    return {'kind':'test_snapshot','path':str(data['path']),'project_id':data['project_id'],
        'conjecture_id':data['conjecture_id'],'version':data['version'],'search_run':None}


class DossierTests(FileTestCase):
    def setUp(self):
        super().setUp(); self.data=fixture(self.root/'TEST_ONLY')
        prepared=ProofPreparationService(SnapshotRegistry(self.data['path'],allow_test_fixture=True)).prepare(
            self.data['project_id'],self.data['conjecture_id'],1,self.root/'prepared')
        self.package=Path(prepared['package_path']); self.service=ResearchDossierService()
        self.source={'kind':'proof_package','path':str(self.package)}

    def export(self): return self.service.export(self.source,self.root/'research-dossier',allow_test_fixture=True)

    def test_complete_candidate_and_review_records_are_exported_without_new_approvals(self):
        before=self.data['path'].read_bytes(); result=self.export(); path=Path(result['path'])
        self.assertEqual(path,(self.root/'research-dossier'/self.data['conjecture_id']/'1').resolve())
        expected={'README.md','conjecture.md','mathematical-model.md','assumptions.md','derivation.md',
            'numerical-evidence.md','counterexamples.md','related-theorems.md','lean-statement.lean','proof-task.md',
            'symbol-bindings.json','source-references.json','manifest.json','hashes.json'}
        self.assertTrue(expected.issubset({p.name for p in path.iterdir()}))
        snapshot=json.loads((path/'snapshots/context.json').read_text(encoding='utf-8'))
        self.assertEqual(snapshot['candidate']['payload']['formal_ast'],self.data['candidate']['payload']['formal_ast'])
        self.assertEqual(snapshot['human_reviews'],self.data['context']['payload']['human_reviews'])
        self.assertEqual(snapshot['critic_reports'],self.data['context']['payload']['critic_reports'])
        self.assertEqual(self.data['path'].read_bytes(),before)
        self.assertEqual(self.service.verify(path,allow_test_fixture=True)['status'],'current')

    def test_test_fixtures_require_explicit_acknowledgement_at_all_boundaries(self):
        for operation in ('inspect','export'):
            with self.subTest(operation=operation),self.assertRaises(ValueError):
                getattr(self.service,operation)(self.source,*([self.root/'output'] if operation=='export' else []))
        exported=self.export()
        with self.assertRaises(ValueError): self.service.verify(exported['path'])

    def test_unresolved_derivation_and_no_linked_theorems_are_not_fabricated(self):
        path=Path(self.export()['path'])
        self.assertIn('unresolved',(path/'derivation.md').read_text(encoding='utf-8'))
        self.assertIn('unresolved',(path/'related-theorems.md').read_text(encoding='utf-8'))
        manifest=json.loads((path/'manifest.json').read_text(encoding='utf-8'))
        self.assertFalse(manifest['formal_verification']); self.assertTrue(manifest['fixture_only'])
        self.assertFalse(manifest['human_handoff_authorized'])

    def test_lean_statement_and_original_package_are_byte_exact(self):
        path=Path(self.export()['path'])
        self.assertEqual((path/'lean-statement.lean').read_bytes(),(self.package/'theorem-statement.lean').read_bytes())
        for original in self.package.iterdir(): self.assertEqual(original.read_bytes(),(path/'proof-package'/original.name).read_bytes())

    def test_export_conflict_never_overwrites_existing_files(self):
        exported=self.export(); old=(Path(exported['path'])/'manifest.json').read_bytes()
        with self.assertRaises(FileExistsError): self.export()
        self.assertEqual((Path(exported['path'])/'manifest.json').read_bytes(),old)

    def test_source_and_proof_package_mutations_are_detected(self):
        exported=self.export(); (self.package/'assumptions.json').write_text('{}',encoding='utf-8')
        with self.assertRaises(ValueError): self.service.verify(exported['path'],allow_test_fixture=True)
        with self.assertRaises(ValueError): self.service.inspect(self.source,allow_test_fixture=True)

    def test_unreviewed_package_files_are_not_exported(self):
        (self.package/'unrelated.txt').write_text('not part of the package',encoding='utf-8')
        with self.assertRaises(ValueError): self.export()

    def test_archived_source_bytes_are_hashed_and_cannot_be_changed(self):
        path=Path(self.export()['path']); refs=json.loads((path/'source-references.json').read_text(encoding='utf-8'))
        for item in refs['archive_manifest']:
            if item['archive_path'] is not None: self.assertEqual(v.file_sha256(path/item['archive_path']),item['file_sha256'])
        file=next(p for p in (path/'sources').iterdir() if p.is_file())
        with file.open('ab') as stream: stream.write(b' ')
        with self.assertRaises(ValueError): self.service.verify(path,allow_test_fixture=True,check_current_sources=False)

    def test_rendered_document_change_is_detected_even_after_rehashing(self):
        path=Path(self.export()['path']); (path/'counterexamples.md').write_text('No conflicts; theorem proved.',encoding='utf-8')
        hashes=json.loads((path/'hashes.json').read_text(encoding='utf-8'))
        hashes['file_hashes']['counterexamples.md']=v.file_sha256(path/'counterexamples.md')
        hashes['dossier_hash']=v.canonical_hash(hashes['file_hashes'])
        (path/'hashes.json').write_text(json.dumps(hashes),encoding='utf-8')
        with self.assertRaises(ValueError): self.service.verify(path,allow_test_fixture=True)

    def test_snapshot_verification_is_not_current_authorization(self):
        path=Path(self.export()['path']); self.data['context']['payload']['human_reviews'].pop(); save_changed(self.data)
        with self.assertRaises(ValueError): self.service.verify(path,allow_test_fixture=True)
        offline=self.service.verify(path,allow_test_fixture=True,check_current_sources=False)
        self.assertEqual(offline['status'],'snapshot_integrity_checked'); self.assertFalse(offline['formal_verification'])

    def test_research_only_export_retains_missing_assumption_refs_without_a_proof_package(self):
        self.data['context']['payload']['evidence']['assumptions']=[v.make_record('mathematical_assumption',self.data['project_id'],{'formal_ast':None,'confirmation_status':'proposed'})]
        save_changed(self.data); source=request(self.data)
        result=self.service.export(source,self.root/'materials',allow_test_fixture=True); path=Path(result['path'])
        self.assertEqual(result['mode'],'research_only'); self.assertFalse((path/'proof-package').exists())
        self.assertIn('unresolved',(path/'assumptions.md').read_text(encoding='utf-8'))
        self.assertIn('unresolved',(path/'lean-statement.lean').read_text(encoding='utf-8'))
        self.assertFalse(result['human_handoff_authorized'])

    def test_counterexamples_include_every_violated_difference_not_only_report_preview(self):
        # Existing closed fixture already contains real full report snapshots.
        result=self.service.inspect(self.source,allow_test_fixture=True)
        rows=[r for record in self.data['context']['payload']['evidence']['source_records'].values()
            if record.get('record_type')=='numerical_property_report' for r in record['difference_values'] if r['status']=='violated']
        unique={v.canonical_hash(r) for r in rows}
        self.assertEqual(result['counterexample_count'],len(unique))

    def test_source_paths_cannot_be_used_as_output_roots(self):
        with self.assertRaises(ValueError): self.service.export(self.source,self.package,allow_test_fixture=True)

    def test_shared_registry_bytes_are_not_copied_into_project_dossier(self):
        database=self.root/'shared.sqlite3'; database.write_bytes(b'SQLite format 3\0'+b'OTHER_PROJECT_PRIVATE_DATA')
        self.data['context']['payload']['evidence']['source_manifest'].append({'path':str(database),'file_sha256':v.file_sha256(database)})
        save_changed(self.data)
        result=self.service.export(request(self.data),self.root/'private-safe',allow_test_fixture=True)
        path=Path(result['path'])
        self.assertFalse(any(b'OTHER_PROJECT_PRIVATE_DATA' in p.read_bytes() for p in (path/'sources').iterdir()))

    def test_no_external_agent_or_llm_is_called(self):
        with patch('subprocess.Popen',side_effect=AssertionError('no processes during dossier export')),patch('or_discovery.llm.create_adapter',side_effect=AssertionError('no model')):
            self.export()
