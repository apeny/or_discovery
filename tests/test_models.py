import json
import unittest
from datetime import datetime

from or_discovery.models import DatasetAsset, ResearchProject

from tests.helpers import asset


class ModelTests(unittest.TestCase):
    def test_project_and_asset_round_trip_through_json(self):
        project = ResearchProject("研究项目", "中文描述")
        project.add_dataset(asset(row_count=2, columns=["a", "b"], metadata={"sample_rows": [{"a": "1", "b": "2"}]}))
        payload = json.loads(json.dumps(project.to_dict()))
        restored = ResearchProject.from_dict(payload)
        self.assertEqual(restored.to_dict(), project.to_dict())
        self.assertEqual(DatasetAsset.from_dict(payload["datasets"][0]).row_count, 2)
        self.assertIsNotNone(restored.created_at.utcoffset())

    def test_default_ids_and_lists_are_independent(self):
        first, second = ResearchProject("a"), ResearchProject("b")
        first.add_dataset(asset())
        self.assertNotEqual(first.id, second.id)
        self.assertEqual(second.datasets, [])

    def test_duplicate_asset_path_or_id_is_rejected(self):
        first = asset()
        project = ResearchProject("a", datasets=[first])
        for duplicate in (first, asset(), asset(path="/other.csv", id=first.id)):
            with self.subTest(path=duplicate.path), self.assertRaises(ValueError):
                project.add_dataset(duplicate)

    def test_invalid_project_values_are_rejected(self):
        for changes in ({"name": " "}, {"description": 3}, {"created_at": datetime(2026, 1, 1)}, {"datasets": ["bad"]}, {"datasets": [asset(), asset()]}):
            with self.subTest(changes=list(changes)), self.assertRaises(ValueError):
                ResearchProject(**{"name": "valid", **changes})

    def test_invalid_dataset_values_are_rejected(self):
        for changes in ({"name": ""}, {"format": "xls"}, {"size_bytes": -1}, {"row_count": True}, {"sha256": "bad"}, {"columns": ["a", "a"]}, {"metadata": {"x": float("nan")}}):
            with self.subTest(changes=list(changes)), self.assertRaises(ValueError):
                asset(**changes)

    def test_invalid_manifests_are_rejected(self):
        for model in (ResearchProject, DatasetAsset):
            for payload in (None, [], {}, {"schema_version": 2}, {"schema_version": True}, {"schema_version": 1}):
                with self.subTest(model=model.__name__, payload=payload), self.assertRaises(ValueError):
                    model.from_dict(payload)

