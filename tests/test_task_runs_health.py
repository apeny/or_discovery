import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from tests.helpers import FileTestCase
from or_discovery.task_runs.ledger import TaskLedger
from or_discovery.task_runs.health import check_health

ROOT=Path(__file__).resolve().parents[1]


class TaskHealthTests(FileTestCase):
    def test_default_checks_are_read_only_and_do_not_execute_processes(self):
        ledger=TaskLedger.initialize(self.root/'ledger.sqlite3');before=ledger.path.read_bytes()
        files={p.relative_to(self.root) for p in self.root.rglob('*')}
        with patch('subprocess.Popen',side_effect=AssertionError('Default health must not start tools')):
            result=check_health(ledger_path=ledger.path,filesystem_root=self.root)
        self.assertEqual(result['checks']['sqlite']['status'],'healthy')
        self.assertEqual(before,ledger.path.read_bytes());self.assertEqual(files,{p.relative_to(self.root) for p in self.root.rglob('*')})
        self.assertTrue(result['read_only']);self.assertEqual(result['external_agent_executions'],0)

    def test_missing_optional_tools_do_not_make_system_unavailable(self):
        result=check_health(ledger_path=self.root/'absent.sqlite3',filesystem_root=self.root,lean_environment=self.root/'not-installed.json')
        self.assertNotEqual(result['status'],'unavailable')
        self.assertIn(result['checks']['lean']['status'],{'not_checked','degraded','unavailable'})
        self.assertFalse((self.root/'absent.sqlite3').exists());self.assertFalse((self.root/'not-installed.json').exists())

    def test_invalid_ledger_is_reported_without_modification(self):
        bad=self.write('bad.sqlite3','not a SQLite database')
        before=bad.read_bytes();result=check_health(ledger_path=bad,filesystem_root=self.root)
        self.assertEqual(result['checks']['sqlite']['status'],'unavailable');self.assertEqual(before,bad.read_bytes())

    def test_no_private_environment_values_are_saved(self):
        sentinel='M48_PRIVATE_ENV_VALUE_MUST_STAY_OUT'
        with patch.dict('os.environ',{'OR_DISCOVERY_LLM_API_KEY':sentinel,'SOME_PRIVATE_SETTING':sentinel}):
            result=check_health(filesystem_root=self.root)
        self.assertNotIn(sentinel,json.dumps(result));self.assertEqual(result['paid_api_calls'],0)

    def test_all_required_health_components_have_explicit_statuses(self):
        result=check_health(filesystem_root=self.root)
        required={'python','dependencies','filesystem','sqlite','experiment_engine','mathematical_discovery','registry','proof_package','lean','proof_execution','dossier'}
        self.assertTrue(required<=set(result['checks']))
        self.assertTrue(all(item['status'] in {'healthy','degraded','unavailable','not_checked'} for item in result['checks'].values()))
        self.assertEqual(result['checks']['filesystem']['write_probe'],'not_checked')

    def test_installed_pinned_lean_is_hash_checked_without_install_or_execution(self):
        environment=ROOT/'validation/m4-5/lean-environment-final/environment.json'
        if not environment.is_file():self.skipTest('Pinned Lean optional; never installed.')
        with patch('subprocess.Popen',side_effect=AssertionError('Read-only health cannot run Lean')):
            result=check_health(filesystem_root=self.root,lean_environment=environment)
        self.assertEqual(result['checks']['lean']['status'],'healthy')
        self.assertEqual(result['checks']['lean']['version_source'],'pinned_manifest_with_current_binary_and_dependency_hashes')
