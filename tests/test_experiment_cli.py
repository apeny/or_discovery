from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import subprocess
import sys

from or_discovery.experiments.cli import main
from or_discovery.storage import write_json_new
from tests.helpers import FileTestCase
from tests.optimization_helpers import inventory_spec


class ExperimentCliTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.run_root = self.root / "runs"
        self.config = write_json_new(self.root / "config.json", inventory_spec())
        self.grid = write_json_new(self.root / "grid.json", {"capacity": [0, 1]})

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(["--root", str(self.run_root), *map(str, args)])
            except SystemExit as exc:
                code = exc.code
        return code, json.loads(out.getvalue()) if code == 0 and out.getvalue().startswith("{") else out.getvalue(), err.getvalue()

    def good(self, *args):
        code, payload, err = self.cli(*args)
        self.assertEqual(code, 0, err)
        return payload

    def test_run_show_list_reproduce_and_export(self):
        record = self.good("run", "--config", self.config)
        experiment_id = record["experiment_id"]
        self.assertEqual(self.good("show", experiment_id)["model_hash"], record["model_hash"])
        self.assertEqual(self.good("list")["count"], 1)
        self.assertTrue(self.good("reproduce", experiment_id)["matches"])
        self.good("export", experiment_id, "--output", self.root / "export")

    def test_batch_show_compare_reproduce_and_export(self):
        batch = self.good("batch", "--base", self.config, "--grid", self.grid)
        self.assertEqual(self.good("batch-show", batch["batch_id"])["completed_count"], 2)
        ids = [case["experiment_id"] for case in batch["cases"]]
        self.assertEqual(self.good("compare", *ids)["count"], 2)
        self.assertTrue(self.good("reproduce-batch", batch["batch_id"])["matches"])
        self.good("export-batch", batch["batch_id"], "--output", self.root / "batch-export")

    def test_bad_input_and_unknown_ids_have_no_traceback(self):
        for args in (("show", "../bad"), ("run", "--config", self.grid), ("batch", "--base", self.config, "--grid", self.grid, "--max-runs", "1")):
            code, _, err = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", err)

    def test_export_collision_is_reported_without_overwrite(self):
        record = self.good("run", "--config", self.config)
        folder = self.root / "existing"
        folder.mkdir()
        sentinel = self.write("existing/sentinel", "preserve")
        code, _, _ = self.cli("export", record["experiment_id"], "--output", folder)
        self.assertEqual(code, 2)
        self.assertEqual(sentinel.read_text(), "preserve")

    def test_solver_limits_use_explicit_config_and_return_failure(self):
        solver = write_json_new(self.root / "solver.json", {"max_actions_per_state": 1})
        code, _, err = self.cli("run", "--config", self.config, "--solver-config", solver)
        self.assertEqual(code, 2)
        self.assertIn("limit", err.lower())

    def test_partial_batch_returns_nonzero_and_preserves_manifest(self):
        solver = write_json_new(self.root / "solver.json", {"max_actions_per_state": 1})
        code, out, err = self.cli("batch", "--base", self.config, "--grid", self.grid, "--solver-config", solver)
        self.assertEqual(code, 2)
        self.assertIn('"status": "partial"', out)
        self.assertTrue(list((self.run_root / "batches").glob("*/manifest.json")))

    def test_module_entrypoint_runs_from_another_directory_without_api(self):
        environment = {key: value for key, value in os.environ.items() if not key.startswith("OR_DISCOVERY_")}
        result = subprocess.run([sys.executable, "-m", "or_discovery.experiments", "--root", str(self.run_root), "run", "--config", str(self.config)], cwd=self.root, env=environment, capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertAlmostEqual(json.loads(result.stdout)["objective_values"]["initial_expected_cost"], 2.95)
