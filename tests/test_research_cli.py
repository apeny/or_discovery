import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from uuid import uuid4

from or_discovery.models import ResearchProject
from or_discovery.research import main
from or_discovery.storage import write_json_new

from tests.helpers import FileTestCase


class ResearchCliTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.source = self.write("input.csv", "city,value\n上海,10\n北京,20\n")
        self.output = self.root / "research.json"
        self.environment = {key: value for key, value in os.environ.items() if not key.startswith("OR_DISCOVERY_")}
        self.environment["OR_DISCOVERY_LLM_PROVIDER"] = "mock"
        self.environment["OR_DISCOVERY_LLM_API_KEY"] = ""
        environment_patch = patch.dict(os.environ, self.environment, clear=True)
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
            self.assertIn("research", out.lower())

    def test_run_and_show_research_record(self):
        code, out, err = self.cli("run", self.source, "--question", "数值分布如何？", "--output", self.output)
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["analysis"]["columns"]["value"]["numeric"]["mean"], 15)
        self.assertEqual(payload["interaction"]["response"]["provider"], "mock")
        with patch.dict(os.environ, {"OR_DISCOVERY_LLM_PROVIDER": "invalid"}):
            code, out, err = self.cli("show", self.output)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), payload)

    def test_existing_project_manifest_is_read_without_modification(self):
        project = ResearchProject("已有项目")
        path = write_json_new(self.root / "project.json", project.to_dict())
        before = path.read_bytes()
        code, out, err = self.cli("run", self.source, "--question", "需求分析", "--project", path, "--output", self.output)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["project"]["id"], project.id)
        self.assertEqual(path.read_bytes(), before)

    def test_existing_output_is_refused(self):
        output = self.write("keep.json", "keep this content")
        code, out, err = self.cli("run", self.source, "--question", "分析", "--output", output)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("refusing to overwrite", err)
        self.assertEqual(output.read_text(), "keep this content")

    def test_invalid_inputs_and_bad_record_return_clean_errors(self):
        bad_record = self.write("bad.json", "[]")
        for args in (("show", bad_record), ("show", self.root / "missing.json"), ("run", self.root / "missing.csv", "--question", "分析", "--output", self.output)):
            with self.subTest(args=args):
                code, out, err = self.cli(*args)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn("error:", err)
                self.assertNotIn("Traceback", err)

    def test_question_output_and_project_options_are_validated(self):
        for args in (("run", self.source), ("run", self.source, "--question", "分析"), ("run", self.source, "--question", "分析", "--output", self.output, "--project", "a.json", "--project-name", "new")):
            code, _, err = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertIn("error:", err)

    def test_real_provider_configuration_does_not_trigger_network(self):
        settings = {"OR_DISCOVERY_LLM_PROVIDER": "openai-compatible", "OR_DISCOVERY_LLM_MODEL": "test-model", "OR_DISCOVERY_LLM_API_KEY": uuid4().hex}
        with patch.dict(os.environ, settings), patch("or_discovery.llm.build_opener") as opener:
            code, out, err = self.cli("run", self.source, "--question", "分析", "--output", self.output)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("PROVIDER=mock", err)
        self.assertFalse(self.output.exists())
        opener.assert_not_called()

    def test_installed_module_runs_from_another_directory_and_record_reopens(self):
        command = [sys.executable, "-m", "or_discovery.research", "--env-file", str(self.root / "absent.env")]
        run = subprocess.run(
            command + ["run", str(self.source), "--question", "跨目录研究测试", "--output", str(self.output)],
            cwd=self.root, env=self.environment, capture_output=True, encoding="utf-8", timeout=20,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        payload = json.loads(run.stdout)
        self.assertEqual(payload["question"], "跨目录研究测试")
        show = subprocess.run(command + ["show", str(self.output)], cwd=self.root, env=self.environment, capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(show.returncode, 0, show.stderr)
        self.assertEqual(json.loads(show.stdout), payload)

