import json
from unittest.mock import patch
from uuid import uuid4

from or_discovery.config import Settings
from or_discovery.errors import ConfigurationError, DataImportError, LLMError
from or_discovery.ingest import import_dataset
from or_discovery.models import ResearchProject
from or_discovery.records import read_record
from or_discovery.workflow import run_research

from tests.helpers import FileTestCase


class ResearchWorkflowTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.source = self.write("input.csv", "city,demand\n上海,10\n北京,20\n深圳,30\n")
        self.output = self.root / "records" / "run.json"

    def run_flow(self, **changes):
        options = {"question": "需求有什么特点？", "output": self.output, "settings": Settings()}
        options.update(changes)
        return run_research(self.source, **options)

    def test_end_to_end_saved_record_contains_data_analysis_and_interaction(self):
        before = self.source.read_bytes()
        with patch("or_discovery.llm.build_opener") as opener:
            record = self.run_flow(project_name="需求研究")
        self.assertEqual(read_record(self.output).to_dict(), record.to_dict())
        self.assertEqual(record.analysis["columns"]["demand"]["numeric"]["mean"], 20)
        self.assertEqual(record.response.content, "[mock] " + record.messages[1].content)
        self.assertIn(record.question, record.messages[1].content)
        self.assertIn('"row_count": 3', record.messages[1].content)
        self.assertEqual([step["stage"] for step in record.steps], ["import", "analysis", "llm"])
        self.assertEqual(self.source.read_bytes(), before)
        opener.assert_not_called()

    def test_existing_project_is_cloned_and_unchanged_asset_id_is_reused(self):
        imported = import_dataset(self.source)
        project = ResearchProject("已有项目", datasets=[imported])
        before = project.to_dict()
        record = self.run_flow(project=project)
        self.assertEqual(project.to_dict(), before)
        self.assertIsNot(record.project, project)
        self.assertEqual(record.project.id, project.id)
        self.assertEqual(record.dataset_id, imported.id)
        self.assertEqual(len(record.project.datasets), 1)

    def test_changed_dataset_version_in_existing_project_is_rejected(self):
        project = ResearchProject("已有项目", datasets=[import_dataset(self.source)])
        self.source.write_text("city,demand\n上海,999\n", encoding="utf-8")
        with self.assertRaisesRegex(DataImportError, "different version"):
            self.run_flow(project=project)
        self.assertFalse(self.output.exists())

    def test_output_collision_is_detected_before_import_or_llm(self):
        output = self.write("existing.json", "keep this content")
        with patch("or_discovery.workflow.import_dataset") as importer, patch("or_discovery.workflow.create_adapter") as factory:
            with self.assertRaises(FileExistsError):
                self.run_flow(output=output)
        importer.assert_not_called()
        factory.assert_not_called()
        self.assertEqual(output.read_text(), "keep this content")

    def test_bad_input_leaves_no_completed_record(self):
        self.source.write_text("a,b\n1\n", encoding="utf-8")
        with self.assertRaises(DataImportError):
            self.run_flow()
        self.assertFalse(self.output.exists())

    def test_llm_failure_leaves_no_completed_record(self):
        with patch("or_discovery.workflow.create_adapter") as factory:
            factory.return_value.complete.side_effect = LLMError("simulated failure")
            with self.assertRaises(LLMError):
                self.run_flow()
        self.assertFalse(self.output.exists())

    def test_real_provider_is_rejected_before_model_or_import(self):
        settings = Settings(provider="openai-compatible", model="test-model", api_key=uuid4().hex)
        with patch("or_discovery.workflow.import_dataset") as importer, patch("or_discovery.llm.build_opener") as opener:
            with self.assertRaises(ConfigurationError):
                self.run_flow(settings=settings)
        importer.assert_not_called()
        opener.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_config_secret_is_not_saved(self):
        token = uuid4().hex
        self.run_flow(settings=Settings(api_key=token))
        self.assertNotIn(token, self.output.read_text(encoding="utf-8"))

    def test_repeated_input_has_same_statistics_and_mock_reply(self):
        first = self.run_flow()
        second = self.run_flow(output=self.root / "another.json")
        self.assertNotEqual(first.id, second.id)
        self.assertEqual(first.response, second.response)
        self.assertEqual(first.analysis["columns"], second.analysis["columns"])

    def test_empty_question_or_conflicting_project_options_are_rejected(self):
        for changes in ({"question": " "}, {"project": ResearchProject("existing"), "project_name": "new"}):
            with self.subTest(changes=list(changes)), self.assertRaises(ValueError):
                self.run_flow(**changes)
        self.assertFalse(self.output.exists())

