from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import subprocess
import sys

from or_discovery.discovery.cli import main
from or_discovery.experiments.engine import ExperimentEngine
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.models import ResearchProject
from or_discovery.research_memory import ResearchMemory
from tests.helpers import FileTestCase
from tests.optimization_helpers import inventory_spec


class DiscoveryCliTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.store_root = self.root / "properties"
        self.project = ResearchProject("cli property fixture")
        self.engine = ExperimentEngine(ExperimentStore(self.root / "numeric"))
        self.records = [self.engine.run(inventory_spec(capacity=q), project=self.project) for q in (1, 2)]
        self.paths = [self.engine.store.path(record.experiment_id) for record in self.records]

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(["--root", str(self.store_root), *map(str, args)])
            except SystemExit as exc:
                code = exc.code
        raw = out.getvalue()
        return code, json.loads(raw) if code == 0 and raw.startswith("{") else raw, err.getvalue()

    def good(self, *args):
        code, payload, error = self.cli(*args)
        self.assertEqual(code, 0, error)
        return payload

    def test_inspect_reads_complete_value_and_policy_counts(self):
        payload = self.good("inspect", self.paths[0], "--tables")
        self.assertEqual(payload["value_row_count"], 10)
        self.assertEqual(payload["policy_row_count"], 4)
        self.assertEqual(len(payload["value_function"]), 10)

    def test_all_numerical_property_commands_save_reports(self):
        for command in ("monotonicity", "convexity", "submodularity", "supermodularity", "threshold"):
            payload = self.good(command, self.paths[0])
            report = self.good("report", payload["property_id"])
            self.assertFalse(report["formal_verification"])
            self.assertEqual(report["tested_experiments"][0]["experiment_id"], self.records[0].experiment_id)
        self.assertEqual(self.good("report")["count"], 5)

    def test_optimal_actions_are_persisted_separately(self):
        payload = self.good("optimal-actions", self.paths[0])
        self.assertTrue(os.path.isfile(payload["artifact_path"]))
        self.assertEqual(len(payload["analysis"]["rows"]), 4)
        self.assertEqual(payload["analysis"]["rows"][0]["optimal_action_count"], 1)

    def test_sensitivity_compare_and_counterexamples(self):
        for command in ("sensitivity", "compare"):
            result = self.good(command, *self.paths, "--vary", "Q", "--property", "convexity")
            self.assertEqual(result["report"]["tested_parameter_domain"]["sampled_axis_values"]["capacity"], [1, 2])
        report = self.good("monotonicity", self.paths[0], "--direction", "nondecreasing")
        result = self.good("counterexamples", report["property_id"], "--shrink")
        self.assertIn("counterexample", result)

    def test_id_resolution_with_explicit_experiments_root(self):
        payload = self.good("inspect", self.records[0].experiment_id, "--experiments-root", self.engine.store.root)
        self.assertEqual(payload["experiment_id"], self.records[0].experiment_id)

    def test_bad_input_and_incompatible_comparison_return_no_traceback(self):
        for args in (("inspect", "missing.json"), ("convexity", self.paths[0], "--tolerance", "-1"),
                     ("compare", *self.paths), ("sensitivity", *self.paths, "--vary", "capacity.0")):
            code, _, error = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", error)

    def test_link_to_research_memory_and_refuse_unreviewed_graph(self):
        report = self.good("convexity", self.paths[0])
        memory = ResearchMemory(self.root / "memory")
        session = memory.create_session(self.project)
        self.good("link", report["property_id"], "--memory", memory.root, "--session-id", session.id, "--explain")
        self.assertEqual(len(memory.experiments(session.id)), 1)
        self.assertEqual(len(memory.turns(session.id)), 1)
        graph_path = self.root / "never-created.sqlite3"
        code, _, error = self.cli("link", report["property_id"], "--graph-db", graph_path)
        self.assertEqual(code, 2)
        self.assertIn("review", error.lower())
        self.assertFalse(graph_path.exists())

    def test_module_help_from_another_directory_offline(self):
        environment = {key: value for key, value in os.environ.items() if not key.startswith("OR_DISCOVERY_")}
        result = subprocess.run([sys.executable, "-m", "or_discovery.discovery", "--help"], cwd=self.root,
                                env=environment, capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        for command in ("inspect", "threshold", "counterexamples", "sensitivity", "compare"):
            self.assertIn(command, result.stdout)


if __name__ == "__main__":
    import unittest
    unittest.main()
