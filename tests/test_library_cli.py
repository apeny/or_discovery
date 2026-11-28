import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

from or_discovery.cli import main
from or_discovery.libraries.registry import LibraryRegistry
from or_discovery.libraries.catalog import econcslib_resource
from tests.helpers import FileTestCase
from tests.library_helpers import resource


class LibraryCliTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.registry = self.root / "registry"

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(["library", "--registry", str(self.registry), *map(str, args)])
            except SystemExit as result:
                code = result.code
        return code, out.getvalue(), err.getvalue()

    def test_register_list_show_and_filter(self):
        manifest = self.write("resource.json", json.dumps(resource().to_dict()))
        code, _, err = self.cli("register", "--file", manifest)
        self.assertEqual(code, 0, err)
        code, out, err = self.cli("list")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["count"], 1)
        code, out, err = self.cli("show", "example")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["name"], "Example")
        for args in (("--domain", "game-theory"), ("--type", "lean")):
            code, out, err = self.cli("search", *args)
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["count"], 1)

    def test_duplicate_registration_returns_error_and_preserves_data(self):
        manifest = self.write("resource.json", json.dumps(resource().to_dict()))
        self.assertEqual(self.cli("register", "--file", manifest)[0], 0)
        before = next(self.registry.glob("*.json")).read_bytes()
        code, out, err = self.cli("register", "--file", manifest)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertEqual(next(self.registry.glob("*.json")).read_bytes(), before)

    def test_register_requires_metadata_and_unknown_name_is_clean_error(self):
        for args in (("register",), ("show", "missing")):
            code, _, err = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", err)

    def test_unknown_license_is_not_reported_as_reusable(self):
        LibraryRegistry(self.registry).register(resource())
        code, out, err = self.cli("show", "Example")
        self.assertEqual(code, 0, err)
        self.assertFalse(json.loads(out)["license_verified"])
        self.assertEqual(json.loads(out)["reuse_permission"], "unknown")

    def test_invalid_metadata_and_filter_are_rejected(self):
        manifest = self.write("invalid.json", "[]")
        for args in (("register", "--file", manifest), ("search", "--type", "imaginary")):
            code, _, err = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", err)

    def test_local_theorem_retrieval_and_exclusive_index_export(self):
        self.write("Demo.lean", "theorem nash_result : True := by trivial\n")
        LibraryRegistry(self.registry).register(resource(local_path=str(self.root)))
        code, out, err = self.cli("retrieve", "Example", "--query", "nash")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["items"][0]["name"], "nash_result")
        path = self.root / "index.json"
        code, _, err = self.cli("index", "Example", "--output", path)
        self.assertEqual(code, 0, err)
        self.assertTrue(path.exists())
        self.assertEqual(self.cli("index", "Example", "--output", path)[0], 2)

    def test_actual_econcslib_registration_metadata(self):
        LibraryRegistry(self.registry).register(econcslib_resource())
        code, out, err = self.cli("show", "EconCSLib")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["resource_type"], "lean")

    def test_console_entry_point_supports_library_commands(self):
        LibraryRegistry(self.registry).register(resource())
        console = Path(sys.executable).with_name("or-discovery.exe" if os.name == "nt" else "or-discovery")
        result = subprocess.run([str(console), "library", "list", "--registry", str(self.registry)], cwd=self.root, capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["count"], 1)

