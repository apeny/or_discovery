import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from uuid import uuid4

from or_discovery.cli import main

from tests.helpers import FileTestCase


class CliTests(FileTestCase):
    def setUp(self):
        super().setUp()
        environment = {key: value for key, value in os.environ.items() if not key.startswith("OR_DISCOVERY_")}
        environment["OR_DISCOVERY_LLM_PROVIDER"] = "mock"
        environment["OR_DISCOVERY_LLM_API_KEY"] = ""
        self.environment = environment
        environment_patch = patch.dict(os.environ, environment, clear=True)
        environment_patch.start()
        self.addCleanup(environment_patch.stop)

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(["--env-file", str(self.root / "absent.env"), *map(str, args)])
            except SystemExit as result:
                code = result.code
        return code, out.getvalue(), err.getvalue()

    def test_no_command_help_and_version_start(self):
        for args in ((), ("--help",), ("--version",)):
            code, out, err = self.cli(*args)
            self.assertEqual(code, 0, err)
            self.assertIn("or-discovery", out)

    def test_doctor_hides_secret_value(self):
        token = uuid4().hex
        with patch.dict(os.environ, {"OR_DISCOVERY_LLM_API_KEY": token}):
            code, out, err = self.cli("doctor")
        self.assertEqual(code, 0, err)
        self.assertNotIn(token, out + err)
        self.assertTrue(json.loads(out)["llm"]["api_key_configured"])

    def test_mock_llm_from_cli(self):
        code, out, err = self.cli("llm", "--prompt", "研究问题")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["content"], "[mock] 研究问题")

    def test_create_import_and_read_project_preserves_input(self):
        original = self.root / "project.json"
        updated = self.root / "project-with-data.json"
        csv_path = self.write("input.csv", "a,b\n1,2\n")
        code, _, err = self.cli("project", "create", "研究", "--output", original)
        self.assertEqual(code, 0, err)
        before = original.read_bytes()
        code, out, err = self.cli("import", csv_path, "--project", original, "--output", updated)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["datasets"][0]["row_count"], 1)
        self.assertEqual(original.read_bytes(), before)
        code, out, err = self.cli("project", "show", updated)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["name"], "研究")

    def test_output_collision_returns_error_without_overwriting(self):
        path = self.write("protected.json", "original")
        code, out, err = self.cli("project", "create", "a", "--output", path)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("refusing to overwrite", err)
        self.assertEqual(path.read_text(), "original")

    def test_import_cannot_overwrite_source_or_project(self):
        path = self.write("source.csv", "a,b\n1,2\n")
        original = path.read_bytes()
        code, _, err = self.cli("import", path, "--output", path)
        self.assertEqual(code, 2)
        self.assertIn("refusing to overwrite", err)
        self.assertEqual(path.read_bytes(), original)

    def test_import_and_manifest_errors_return_exit_two(self):
        for args in (("import", self.root / "absent.csv"), ("project", "show", self.write("bad.json", "[]"))):
            code, out, err = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertIn("error:", err)
            self.assertNotIn("Traceback", err)

    def test_bad_llm_configuration_does_not_block_dataset_import(self):
        path = self.write("input.csv", "x\n1\n")
        with patch.dict(os.environ, {"OR_DISCOVERY_LLM_PROVIDER": "invalid"}):
            code, _, err = self.cli("import", path)
            self.assertEqual(code, 0, err)
            code, _, err = self.cli("llm", "--prompt", "hello")
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", err)

    def test_bad_arguments_return_exit_two(self):
        code, _, err = self.cli("llm")
        self.assertEqual(code, 2)
        self.assertIn("--prompt", err)

    def test_module_entry_point_from_another_directory(self):
        result = subprocess.run(
            [sys.executable, "-m", "or_discovery", "--version"], cwd=self.root,
            env=self.environment, capture_output=True, encoding="utf-8", timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("or-discovery 0.1.0", result.stdout)

