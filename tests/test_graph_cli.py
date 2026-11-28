from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from uuid import uuid4

from or_discovery.cli import main
from or_discovery.storage import write_json_new
from tests.graph_helpers import GraphFileTestCase


class GraphCliTests(GraphFileTestCase):
    def setUp(self):
        super().setUp()
        self.db = self.root / "graph.sqlite3"
        environment = {key: value for key, value in os.environ.items() if not key.startswith("OR_DISCOVERY_")}
        environment.update(OR_DISCOVERY_LLM_PROVIDER="mock", OR_DISCOVERY_LLM_API_KEY="", PYTHONIOENCODING="utf-8")
        self.environment = environment
        env_patch = patch.dict(os.environ, environment, clear=True)
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(["--env-file", str(self.root / "absent.env"), "graph", "--db", str(self.db), *map(str, args)])
            except SystemExit as exc:
                code = exc.code
        return code, json.loads(out.getvalue()) if code == 0 and out.getvalue().startswith("{") else out.getvalue(), err.getvalue()

    def successful(self, *args):
        code, payload, err = self.cli(*args)
        self.assertEqual(code, 0, err)
        return payload

    def scoped(self, *args):
        return [*args, "--project-id", self.project.id]

    def test_init_stats_and_empty_list(self):
        self.successful("init")
        self.assertEqual(self.successful(*self.scoped("stats"))["nodes"], 0)
        self.assertEqual(self.successful(*self.scoped("list"))["count"], 0)

    def test_add_show_search_neighbors_and_path(self):
        store = self.new_store()
        first = self.node("ResearchQuestion", title="Nash question")
        second = self.node("Conjecture", title="Nash candidate")
        for index, node in enumerate((first, second)):
            path = write_json_new(self.root / f"node-{index}.json", node.to_dict())
            self.successful(*self.scoped("add-node", "--file", path))
        edge = self.edge(first, second)
        path = write_json_new(self.root / "edge.json", edge.to_dict())
        self.successful(*self.scoped("add-edge", "--file", path))
        shown = self.successful(*self.scoped("show", first.id, "--related", "conjectures"))
        self.assertEqual(shown["related"][0]["id"], second.id)
        self.assertEqual(self.successful(*self.scoped("search", "--type", "Conjecture", "--domain", "game-theory", "--keyword", "Nash"))["count"], 1)
        self.assertEqual(len(self.successful(*self.scoped("neighbors", first.id))["edges"]), 1)
        self.assertEqual(len(self.successful(*self.scoped("path", first.id, second.id))["paths"]), 1)

    def test_import_library_and_snapshot_commands(self):
        registry = self.lean_registry()
        project = write_json_new(self.root / "project.json", self.project.to_dict())
        imported = self.successful("import-library", "Mini", "--project", project, "--registry", registry.directory)
        self.assertEqual(imported["declarations"], 2)
        self.assertEqual(self.successful(*self.scoped("snapshots"))["count"], 1)
        state = self.successful(*self.scoped("check-snapshot", imported["snapshot_id"]))
        self.assertEqual(state["status"], "current")
        self.assertEqual(self.successful(*self.scoped("stats"))["formally_verified"], 0)

    def test_graph_ask_uses_existing_agent_and_can_continue_old_session(self):
        store = self.new_store()
        node = self.node("Theorem", title="Nash indexed theorem", evidence_level="static_indexed", proof_status="not-checked")
        store.add_node(node)
        session = self.session()
        self.agent().ask(session.id, "OLD_M2_TURN")
        payload = self.successful("ask", session.id, "--memory", self.memory.root, "--question", "Nash")
        self.assertEqual(payload["sequence"], 2)
        text = "\n".join(message["content"] for message in payload["context"]["messages"])
        self.assertIn("OLD_M2_TURN", text)
        self.assertIn(node.id, text)

    def test_no_graph_option_keeps_original_context(self):
        session = self.session()
        payload = self.successful("ask", session.id, "--memory", self.memory.root, "--question", "hello", "--no-graph")
        self.assertEqual(payload["response"]["provider"], "mock")
        self.assertFalse(any(source["kind"] == "knowledge-graph" for source in payload["context"]["sources"]))
        self.assertFalse(self.db.exists())

    def test_init_collision_does_not_overwrite_database(self):
        self.successful("init")
        before = self.db.read_bytes()
        self.assertEqual(self.cli("init")[0], 2)
        self.assertEqual(self.db.read_bytes(), before)

    def test_all_queries_require_explicit_project_scope(self):
        for args in (("stats",), ("list",), ("search",), ("show", str(uuid4())), ("neighbors", str(uuid4())), ("path", str(uuid4()), str(uuid4()))):
            with self.subTest(args=args):
                self.assertEqual(self.cli(*args)[0], 2)

    def test_invalid_input_and_limits_have_clean_errors(self):
        self.new_store()
        for args in (self.scoped("list", "--limit", "100000"), self.scoped("path", str(uuid4()), str(uuid4()), "--max-depth", "99"), ("show", "invalid", "--project-id", self.project.id)):
            code, _, err = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", err)

    def test_foreign_project_node_is_not_exposed(self):
        store = self.new_store()
        node = self.node(project_id=str(uuid4()))
        store.add_node(node)
        code, _, err = self.cli(*self.scoped("show", node.id))
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)

    def test_formal_grade_cannot_be_injected_through_json(self):
        self.new_store()
        node = self.node("Theorem").to_dict()
        node["evidence_level"] = "formally_verified"
        path = write_json_new(self.root / "unverified.json", node)
        code, _, err = self.cli(*self.scoped("add-node", "--file", path))
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)

    def test_console_and_module_graph_entrypoints(self):
        self.new_store()
        console = Path(sys.executable).with_name("or-discovery.exe" if os.name == "nt" else "or-discovery")
        for prefix in ([str(console)], [sys.executable, "-m", "or_discovery"]):
            result = subprocess.run([*prefix, "graph", "--db", str(self.db), *self.scoped("stats")], cwd=self.root, env=self.environment, capture_output=True, encoding="utf-8", timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["nodes"], 0)
