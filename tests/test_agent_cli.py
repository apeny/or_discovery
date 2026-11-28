import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from or_discovery.cli import main
from or_discovery.storage import write_json_new
from tests.agent_helpers import AgentFileTestCase


class AgentCliTests(AgentFileTestCase):
    def setUp(self):
        super().setUp()
        self.project_path = write_json_new(self.root / "project.json", self.project.to_dict())
        self.environment = {k: v for k, v in os.environ.items() if not k.startswith("OR_DISCOVERY_")}
        self.environment["OR_DISCOVERY_LLM_PROVIDER"] = "mock"
        self.environment["OR_DISCOVERY_LLM_API_KEY"] = ""
        env_patch = patch.dict(os.environ, self.environment, clear=True)
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(["--env-file", str(self.root / "absent.env"), "agent", "--memory", str(self.memory.root), *map(str, args)])
            except SystemExit as result:
                code = result.code
        return code, out.getvalue(), err.getvalue()

    def create(self):
        code, out, err = self.cli("create", "--project", self.project_path, "--paper", self.paper)
        self.assertEqual(code, 0, err)
        return json.loads(out)["id"]

    def test_create_ask_continue_history_and_sessions(self):
        session_id = self.create()
        for action, question in (("ask", "first question"), ("continue", "second question")):
            code, out, err = self.cli(action, session_id, "--question", question)
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["status"], "completed")
        code, out, err = self.cli("history", session_id)
        self.assertEqual(code, 0, err)
        turns = json.loads(out)["turns"]
        self.assertEqual(len(turns), 2)
        self.assertIn("critique", turns[-1])
        self.assertEqual(self.cli("sessions", "--project-id", self.project.id)[0], 0)

    def test_save_and_view_experiments(self):
        session_id = self.create()
        values = {"hypothesis": "h", "method": "manual", "parameters": {"n": 2}, "metrics": {"mean": 15}, "result": "descriptive", "limitations": ["small sample"]}
        path = self.write("experiment.json", json.dumps(values))
        code, out, err = self.cli("experiment-add", session_id, "--file", path)
        self.assertEqual(code, 0, err)
        identifier = json.loads(out)["id"]
        code, out, err = self.cli("experiment-show", session_id, identifier)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["metrics"]["mean"], 15)
        self.assertEqual(self.cli("experiments", session_id)[0], 0)

    def test_input_project_is_not_modified(self):
        before = self.project_path.read_bytes()
        session_id = self.create()
        self.cli("ask", session_id, "--question", "hello")
        self.assertEqual(self.project_path.read_bytes(), before)

    def test_budget_failure_is_clean_and_saved(self):
        session_id = self.create()
        code, out, err = self.cli("ask", session_id, "--question", "x" * 2000, "--max-context-chars", "900")
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)
        self.assertEqual(self.memory.turns(session_id)[0].status, "failed")

    def test_invalid_session_and_experiment_arguments_are_clean_errors(self):
        for args in (("history", "../bad"), ("experiment-add", "invalid", "--file", self.project_path)):
            code, _, err = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", err)

    def test_console_can_resume_in_a_new_process(self):
        session_id = self.create()
        from pathlib import Path
        console = Path(sys.executable).with_name("or-discovery.exe" if os.name == "nt" else "or-discovery")
        prefix = [str(console), "--env-file", str(self.root / "absent.env"), "agent", "--memory", str(self.memory.root)]
        for question in ("first process", "second process"):
            result = subprocess.run(prefix + ["ask", session_id, "--question", question], cwd=self.root, env=self.environment, capture_output=True, encoding="utf-8", timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.memory.turns(session_id)), 2)

    def test_wrong_experiment_reference_type_has_no_traceback(self):
        session_id = self.create()
        values = {"hypothesis": "h", "method": "manual", "parameters": {}, "metrics": {}, "result": "r", "limitations": [], "research_record": {"invalid": True}}
        path = self.write("invalid-reference.json", json.dumps(values))
        code, _, err = self.cli("experiment-add", session_id, "--file", path)
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)

