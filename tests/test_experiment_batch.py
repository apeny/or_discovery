import csv
import json
from unittest.mock import patch

from or_discovery.experiments.engine import ExperimentEngine
from or_discovery.experiments.grid import generate_grid
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.optimization.dp import SolverConfig
from tests.helpers import FileTestCase
from tests.optimization_helpers import inventory_spec


class ExperimentBatchTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.store = ExperimentStore(self.root / "runs")
        self.engine = ExperimentEngine(self.store)

    def test_cartesian_grid_is_deterministic_and_detaches_parameters(self):
        base = inventory_spec()
        axes = {"capacity": [0, 1], "holding_cost.0": [0.5, 1.0]}
        cases = generate_grid(base, axes)
        self.assertEqual(len(cases), 4)
        self.assertEqual([(case["capacity"], case["holding_cost"][0]) for case in cases], [(0, 0.5), (0, 1.0), (1, 0.5), (1, 1.0)])
        cases[0]["order_cost"][0] = 999
        self.assertEqual(base["order_cost"][0], 0.1)
        self.assertEqual(cases[1]["order_cost"][0], 0.1)

    def test_grid_compares_demand_families_and_capacities(self):
        axes = {"capacity": [0, 1], "demand.0": [{"family": "deterministic", "value": 1}, {"family": "binomial", "n": 1, "p": 0.5}]}
        batch = self.engine.run_grid(inventory_spec(horizon=1), axes)
        self.assertEqual(batch["completed_count"], 4)
        self.assertEqual(batch["failed_count"], 0)
        ids = [case["experiment_id"] for case in batch["cases"]]
        compared = self.engine.compare(ids)
        self.assertEqual(len(compared["rows"]), 4)
        self.assertEqual({row["capacity"] for row in compared["rows"]}, {0, 1})
        self.assertEqual({row["demand_1_family"] for row in compared["rows"]}, {"deterministic", "binomial"})

    def test_grid_rejects_empty_unknown_overlapping_and_oversized_axes(self):
        for axes in ({"capacity": []}, {"unknown": [1]}, {"order_cost": [[1, 1]], "order_cost.0": [2]}, {"capacity": list(range(11)), "horizon": list(range(1, 11))}):
            with self.subTest(axes=axes), self.assertRaises(ValueError):
                generate_grid(inventory_spec(), axes, max_runs=100)

    def test_all_model_configurations_are_validated_before_batch_writes(self):
        with self.assertRaises(ValueError):
            self.engine.run_grid(inventory_spec(), {"capacity": [1, -1]})
        self.assertFalse((self.store.root / "batches").exists())

    def test_batch_manifest_preserves_full_request_and_each_record(self):
        batch = self.engine.run_grid(inventory_spec(), {"capacity": [0, 1]})
        loaded = ExperimentStore(self.store.root).load_batch(batch["batch_id"])
        self.assertEqual(loaded, batch)
        self.assertEqual(loaded["request"]["grid"], {"capacity": [0, 1]})
        for case in loaded["cases"]:
            record = self.store.load(case["experiment_id"])
            self.assertEqual(record.batch_id, batch["batch_id"])
            self.assertEqual(record.grid_parameters["capacity"], record.parameter_set["capacity"])

    def test_solver_limit_failure_is_recorded_without_fake_completed_results(self):
        batch = self.engine.run_grid(inventory_spec(horizon=1), {"capacity": [0, 1]}, solver_config=SolverConfig(max_actions_per_state=1))
        self.assertEqual(batch["status"], "partial")
        self.assertEqual((batch["completed_count"], batch["failed_count"]), (1, 1))
        failed = next(case for case in batch["cases"] if case["status"] == "failed")
        self.assertEqual(failed["error"]["type"], "SolverLimitExceeded")
        self.assertNotIn("objective_values", failed)
        self.assertEqual(len(self.store.list()), 1)

    def test_existing_batch_is_not_overwritten_or_rerun(self):
        batch = self.engine.run_grid(inventory_spec(), {"capacity": [0, 1]})
        before = self.store.batch_directory(batch["batch_id"]).joinpath("manifest.json").read_bytes()
        with patch.object(self.engine, "run", side_effect=AssertionError("must not rerun")):
            with self.assertRaises(FileExistsError):
                self.engine.run_grid(inventory_spec(), {"capacity": [0, 1]}, batch_id=batch["batch_id"])
        self.assertEqual(self.store.batch_directory(batch["batch_id"]).joinpath("manifest.json").read_bytes(), before)

    def test_batch_reproduction_needs_no_original_request_files(self):
        batch = self.engine.run_grid(inventory_spec(), {"capacity": [0, 1]})
        replay = self.engine.reproduce_batch(batch["batch_id"])
        self.assertTrue(replay["matches"])
        self.assertNotEqual(replay["batch_id"], batch["batch_id"])

    def test_batch_csv_and_json_exports_preserve_all_tables(self):
        batch = self.engine.run_grid(inventory_spec(horizon=1), {"capacity": [0, 1]})
        exported = self.engine.export_batch(batch["batch_id"], self.root / "batch-export")
        from pathlib import Path
        folder = Path(exported["output"])
        with (folder / "comparison.csv").open(encoding="utf-8-sig", newline="") as source:
            self.assertEqual(len(list(csv.DictReader(source))), 2)
        self.assertEqual(json.loads((folder / "batch.json").read_text(encoding="utf-8"))["batch_id"], batch["batch_id"])
        self.assertEqual(len(list(folder.glob("experiments/*/policy.csv"))), 2)

    def test_empty_grid_runs_one_base_case_and_comparison_groups_different_horizons(self):
        self.assertEqual(len(generate_grid(inventory_spec(), {})), 1)
        batch = self.engine.run_grid(inventory_spec(), {"horizon": [1, 2]})
        compared = self.engine.compare([case["experiment_id"] for case in batch["cases"]])
        self.assertEqual(len({row["comparison_group"] for row in compared["rows"]}), 2)
        self.assertFalse(compared["formal_verification"])
