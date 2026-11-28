import json

from or_discovery.config import Settings
from or_discovery.records import ResearchRecord, read_record, save_record
from or_discovery.workflow import run_research

from tests.helpers import FileTestCase


class ResearchRecordTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.source = self.write("input.csv", "x,label\n1,first\n3,second\n")
        self.output = self.root / "record.json"
        self.record = run_research(self.source, question="数值分布如何？", output=self.output, settings=Settings())

    def test_full_record_round_trip(self):
        payload = self.record.to_dict()
        self.assertEqual(ResearchRecord.from_dict(json.loads(json.dumps(payload))).to_dict(), payload)
        self.assertEqual(read_record(self.output).to_dict(), payload)
        self.assertEqual(payload["record_type"], "research_run")
        self.assertEqual(payload["status"], "completed")
        self.assertEqual(payload["interaction"]["response"]["provider"], "mock")

    def test_saved_record_can_be_read_without_the_original_csv(self):
        self.source.unlink()
        loaded = read_record(self.output)
        self.assertEqual(loaded.analysis["columns"]["x"]["numeric"]["mean"], 2)
        self.assertEqual(loaded.project.datasets[0].metadata["sample_rows"][0]["x"], "1")

    def test_to_dict_returns_an_independent_snapshot(self):
        payload = self.record.to_dict()
        payload["analysis"]["columns"]["x"]["numeric"]["mean"] = 999
        payload["project"]["name"] = "changed"
        self.assertEqual(self.record.analysis["columns"]["x"]["numeric"]["mean"], 2)
        self.assertNotEqual(self.record.project.name, "changed")

    def test_record_json_object_key_order_is_not_significant(self):
        payload = json.loads(json.dumps(self.record.to_dict(), sort_keys=True))
        loaded = ResearchRecord.from_dict(payload)
        self.assertEqual(loaded.analysis["row_count"], 2)

    def test_bad_schemas_and_provenance_are_rejected(self):
        changes = [
            ("schema_version", True), ("schema_version", 2), ("status", "failed"),
            ("record_type", "project"), ("dataset_id", "unknown"), ("question", ""),
            ("completed_at", "not-a-timestamp"), ("started_at", "2026-01-01T00:00:00"),
        ]
        for key, value in changes:
            payload = self.record.to_dict()
            payload[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                ResearchRecord.from_dict(payload)
        for key, value in (("source_sha256", "f" * 64), ("row_count", True), ("missing_cells", -1)):
            payload = self.record.to_dict()
            payload["analysis"][key] = value
            with self.subTest(analysis_key=key), self.assertRaises(ValueError):
                ResearchRecord.from_dict(payload)
        payload = self.record.to_dict()
        payload["interaction"]["response"]["provider"] = "openai-compatible"
        with self.assertRaises(ValueError):
            ResearchRecord.from_dict(payload)

    def test_reordered_steps_and_out_of_order_timestamps_are_rejected(self):
        payload = self.record.to_dict()
        payload["steps"].reverse()
        with self.assertRaises(ValueError):
            ResearchRecord.from_dict(payload)
        payload = self.record.to_dict()
        payload["steps"][1]["completed_at"] = "2000-01-01T00:00:00+00:00"
        with self.assertRaises(ValueError):
            ResearchRecord.from_dict(payload)

    def test_non_json_mutation_cannot_create_a_saved_record(self):
        self.record.analysis["columns"]["x"]["numeric"]["mean"] = float("nan")
        output = self.root / "bad.json"
        with self.assertRaises(ValueError):
            save_record(output, self.record)
        self.assertFalse(output.exists())

    def test_saving_existing_output_preserves_the_original_record(self):
        original = self.output.read_bytes()
        with self.assertRaises(FileExistsError):
            save_record(self.output, self.record)
        self.assertEqual(self.output.read_bytes(), original)

