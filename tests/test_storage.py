from or_discovery.models import ResearchProject
from or_discovery.storage import read_project, write_json_new

from tests.helpers import FileTestCase


class StorageTests(FileTestCase):
    def test_new_json_can_be_loaded_as_project(self):
        project = ResearchProject("项目")
        path = write_json_new(self.root / "nested" / "project.json", project.to_dict())
        self.assertEqual(read_project(path).to_dict(), project.to_dict())
        self.assertIn("项目", path.read_text(encoding="utf-8"))

    def test_existing_file_is_never_overwritten(self):
        path = self.write("existing.json", "original content")
        with self.assertRaises(FileExistsError):
            write_json_new(path, {"replacement": True})
        self.assertEqual(path.read_text(), "original content")

    def test_bad_serialization_does_not_create_an_output(self):
        path = self.root / "bad.json"
        with self.assertRaises(ValueError):
            write_json_new(path, {"value": float("nan")})
        self.assertFalse(path.exists())

    def test_bad_project_json_is_rejected(self):
        for content in ("not json", "[]", '{"schema_version": 1}'):
            path = self.write("invalid.json", content)
            with self.subTest(content=content), self.assertRaises(ValueError):
                read_project(path)

