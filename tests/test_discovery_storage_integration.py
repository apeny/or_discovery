import json
from dataclasses import replace
from unittest.mock import patch

from or_discovery.agent_models import ContextBudget, fingerprint, message_chars, now
from or_discovery.config import Settings
from or_discovery.discovery.data import PropertyDataExtractor
from or_discovery.discovery.detectors import MonotonicityDetector
from or_discovery.discovery.storage import PropertyStore
from or_discovery.discovery.integration import HumanReview, link_graph, link_research_memory, explain_report
from or_discovery.experiments.engine import ExperimentEngine
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.knowledge_graph.store import GraphStore
from or_discovery.models import ResearchProject
from or_discovery.research_memory import ResearchMemory
from or_discovery.research_agent import ResearchAgent
from or_discovery.research_context import ResearchContextBuilder
from tests.helpers import FileTestCase
from tests.optimization_helpers import inventory_spec


class DiscoveryStorageIntegrationTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.project = ResearchProject("property study")
        self.engine = ExperimentEngine(ExperimentStore(self.root / "numeric"))
        self.record = self.engine.run(inventory_spec(), project=self.project)
        self.source_path = self.engine.store.path(self.record.experiment_id)
        self.data = PropertyDataExtractor().from_file(self.source_path)
        self.report = MonotonicityDetector().detect(self.data)
        self.store = PropertyStore(self.root / "properties")
        self.path = self.store.save(self.report)
        self.memory = ResearchMemory(self.root / "memory")
        self.session = self.memory.create_session(self.project)
        self.graph = GraphStore(self.root / "graph.sqlite3").initialize()

    def simulated_review(self):
        # Synthetic approval fixture in this temporary test database only.
        return HumanReview(reviewer="SIMULATED UNIT TEST REVIEWER", decision="approved", reviewed_at=now(),
                           report_sha256=fingerprint(self.path), scope="numerical_property_only")

    def test_exclusive_property_storage_round_trip(self):
        self.assertEqual(PropertyStore(self.store.root).load(self.report.property_id).to_dict(), self.report.to_dict())
        before = self.path.read_bytes()
        with self.assertRaises(FileExistsError):
            self.store.save(self.report)
        self.assertEqual(before, self.path.read_bytes())

    def test_corrupted_or_promoted_saved_report_is_rejected(self):
        payload = self.report.to_dict()
        payload["formal_verification"] = True
        other = self.root / "invalid.json"
        other.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.read(other)

    def test_property_link_preserves_source_and_is_idempotent(self):
        before = self.source_path.read_bytes()
        first = link_research_memory(self.store, self.report.property_id, self.memory, self.session.id)
        second = link_research_memory(self.store, self.report.property_id, self.memory, self.session.id)
        self.assertEqual(first["research_experiment_id"], second["research_experiment_id"])
        self.assertEqual(len(self.memory.experiments(self.session.id)), 1)
        summary = self.memory.experiments(self.session.id)[0]
        self.assertEqual(summary.parameters["property_report_sha256"], fingerprint(self.path))
        self.assertEqual(summary.parameters["source_experiments"][0]["experiment_id"], self.record.experiment_id)
        self.assertEqual(before, self.source_path.read_bytes())

    def test_foreign_project_memory_is_rejected(self):
        other = self.memory.create_session(ResearchProject("unrelated project"))
        with self.assertRaises(ValueError):
            link_research_memory(self.store, self.report.property_id, self.memory, other.id)
        self.assertEqual(self.memory.experiments(other.id), [])

    def test_agent_can_explain_property_offline_without_detecting_it(self):
        with patch("or_discovery.llm.build_opener") as opener:
            turn = explain_report(self.store, self.report.property_id, self.memory, self.session.id)
        opener.assert_not_called()
        text = "\n".join(message.content for message in turn.context.messages)
        self.assertIn(self.report.property_id, text)
        self.assertIn("experimentally_observed", text)
        self.assertFalse(turn.critique.to_dict()["formal_verification"])

    def test_explanation_receives_actual_counterexample_and_finite_domain(self):
        report = MonotonicityDetector(direction="nondecreasing").detect(self.data)
        self.assertEqual(report.status, "violated")
        self.store.save(report)
        link_research_memory(self.store, report.property_id, self.memory, self.session.id)
        parameters = self.memory.get_experiment(self.session.id, report.property_id).parameters
        self.assertEqual(parameters["numerical_status"], "violated")
        self.assertEqual(parameters["counterexample_previews"][0]["inequality"], report.counterexamples[0]["inequality"])
        self.assertEqual(parameters["tested_domain"]["kind"], "finite_samples_only")

    def test_property_explanation_keeps_frozen_total_context_budget(self):
        agent = ResearchAgent(self.memory, settings=Settings(), context_builder=ResearchContextBuilder(ContextBudget(2000, 500, 1)))
        turn = explain_report(self.store, self.report.property_id, self.memory, self.session.id, agent=agent)
        self.assertLessEqual(message_chars(turn.context.messages), 2000)
        self.assertTrue(any(source.status in {"truncated", "omitted"} for source in turn.context.sources))

    def test_graph_rejects_no_review_without_any_nodes(self):
        with self.assertRaises(PermissionError):
            link_graph(self.store, self.report.property_id, self.graph)
        self.assertEqual(self.graph.stats(self.project.id)["nodes"], 0)

    def test_reviewed_graph_adds_only_numerical_experiment_nodes(self):
        result = link_graph(self.store, self.report.property_id, self.graph, review=self.simulated_review())
        stats = self.graph.stats(self.project.id)
        self.assertEqual(stats["node_types"], {"Experiment": 2})
        self.assertEqual(stats["formally_verified"], 0)
        node = self.graph.get_node(self.project.id, result["property_node_id"])
        self.assertEqual(node.evidence_level, "experimentally_observed")
        self.assertEqual(node.metadata["human_review"]["scope"], "numerical_property_only")
        self.assertEqual(node.sources[0].sha256, fingerprint(self.path))
        link_graph(self.store, self.report.property_id, self.graph, review=self.simulated_review())
        self.assertEqual(self.graph.stats(self.project.id), stats)

    def test_review_must_bind_exact_report_hash(self):
        review = replace(self.simulated_review(), report_sha256="a"*64)
        with self.assertRaises(PermissionError):
            link_graph(self.store, self.report.property_id, self.graph, review=review)
        self.assertEqual(self.graph.stats(self.project.id)["nodes"], 0)

    def test_review_cannot_authorize_formal_theorem_or_pending_decision(self):
        for kwargs in ({"scope": "formal_theorem"}, {"decision": "pending"}, {"reviewer": ""}):
            with self.assertRaises(ValueError):
                replace(self.simulated_review(), **kwargs)

    def test_changed_original_experiment_blocks_linking(self):
        self.source_path.write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            link_research_memory(self.store, self.report.property_id, self.memory, self.session.id)
        self.assertEqual(self.memory.experiments(self.session.id), [])

    def test_unowned_property_cannot_invent_project(self):
        record = self.engine.run(inventory_spec())
        report = MonotonicityDetector().detect(PropertyDataExtractor().from_file(self.engine.store.path(record.experiment_id)))
        self.store.save(report)
        with self.assertRaises(ValueError):
            link_research_memory(self.store, report.property_id, self.memory, self.session.id)


if __name__ == "__main__":
    import unittest
    unittest.main()
