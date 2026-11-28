from unittest.mock import patch

from or_discovery.agent_models import fingerprint
from or_discovery.config import Settings
from or_discovery.experiments.engine import ExperimentEngine
from or_discovery.experiments.integration import link_graph, link_research_memory
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.knowledge_graph.integration import GraphContextBuilder, GraphResearchCritic
from or_discovery.knowledge_graph.store import GraphStore
from or_discovery.models import ResearchProject
from or_discovery.research_agent import ResearchAgent
from or_discovery.research_context import ResearchContextBuilder
from or_discovery.research_memory import ResearchMemory
from tests.helpers import FileTestCase
from tests.optimization_helpers import inventory_spec


class ExperimentIntegrationTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.project = ResearchProject("inventory numerical study")
        self.engine = ExperimentEngine(ExperimentStore(self.root / "experiments"))
        self.record = self.engine.run(inventory_spec(), project=self.project)
        self.memory = ResearchMemory(self.root / "memory")
        self.session = self.memory.create_session(self.project)
        self.graph = GraphStore(self.root / "graph.sqlite3").initialize()

    def test_numerical_record_links_to_existing_research_experiment_schema(self):
        result = link_research_memory(self.engine, self.record.experiment_id, self.memory, self.session.id)
        summary = self.memory.get_experiment(self.session.id, result["research_experiment_id"])
        self.assertEqual(summary.to_dict()["record_type"], "research_experiment")
        self.assertEqual(summary.parameters["optimization_experiment_id"], self.record.experiment_id)
        self.assertAlmostEqual(summary.metrics["initial_expected_cost"], 2.95)

    def test_linked_experiment_automatically_enters_frozen_agent_context(self):
        link_research_memory(self.engine, self.record.experiment_id, self.memory, self.session.id)
        context = ResearchContextBuilder().build(self.session, "Review the experiment", experiments=self.memory.experiments(self.session.id))
        self.assertIn(self.record.experiment_id, "\n".join(message.content for message in context.messages))

    def test_foreign_project_session_is_rejected(self):
        foreign = self.memory.create_session(ResearchProject("other"))
        with self.assertRaises(ValueError):
            link_research_memory(self.engine, self.record.experiment_id, self.memory, foreign.id)
        self.assertEqual(self.memory.experiments(foreign.id), [])

    def test_graph_links_model_algorithm_and_observed_experiment_only(self):
        result = link_graph(self.engine, self.record.experiment_id, self.graph)
        stats = self.graph.stats(self.project.id)
        self.assertEqual(stats["node_types"], {"Algorithm": 1, "Experiment": 1, "MathematicalModel": 1})
        self.assertEqual(stats["formally_verified"], 0)
        self.assertNotIn("Conjecture", stats["node_types"])
        node = self.graph.get_node(self.project.id, result["experiment_node_id"])
        self.assertEqual(node.evidence_level, "experimentally_observed")
        self.assertEqual(node.sources[0].sha256, fingerprint(self.engine.store.path(self.record.experiment_id)))

    def test_links_are_idempotent_and_preserve_original_record(self):
        before = self.engine.store.path(self.record.experiment_id).read_bytes()
        first = link_graph(self.engine, self.record.experiment_id, self.graph)
        count = self.graph.stats(self.project.id)
        second = link_graph(self.engine, self.record.experiment_id, self.graph)
        self.assertEqual(first["experiment_node_id"], second["experiment_node_id"])
        self.assertEqual(self.graph.stats(self.project.id), count)
        link_research_memory(self.engine, self.record.experiment_id, self.memory, self.session.id)
        link_research_memory(self.engine, self.record.experiment_id, self.memory, self.session.id)
        self.assertEqual(len(self.memory.experiments(self.session.id)), 1)
        self.assertEqual(self.engine.store.path(self.record.experiment_id).read_bytes(), before)

    def test_unassociated_numerical_result_cannot_invent_project_ownership(self):
        record = self.engine.run(inventory_spec())
        self.assertEqual(record.project_id, "unknown")
        with self.assertRaises(ValueError):
            link_graph(self.engine, record.experiment_id, self.graph)
        with self.assertRaises(ValueError):
            link_research_memory(self.engine, record.experiment_id, self.memory, self.session.id)

    def test_graph_enriched_agent_reads_numerical_evidence_offline(self):
        link_graph(self.engine, self.record.experiment_id, self.graph)
        with patch("or_discovery.llm.build_opener") as opener:
            turn = ResearchAgent(self.memory, settings=Settings(), context_builder=GraphContextBuilder(self.graph), critic=GraphResearchCritic()).ask(self.session.id, "inventory experiment")
        opener.assert_not_called()
        self.assertTrue(any(source.kind == "knowledge-graph" and source.facts.get("evidence_level") == "experimentally_observed" for source in turn.context.sources))
        self.assertFalse(turn.critique.to_dict()["formal_verification"])

    def test_running_numerical_experiments_does_not_automatically_publish_knowledge(self):
        with patch.object(GraphStore, "add_bundle", side_effect=AssertionError("explicit linking required")):
            record = self.engine.run(inventory_spec(), project=self.project)
        self.assertEqual(self.graph.stats(self.project.id)["nodes"], 0)
        self.assertFalse(record.formal_verification)
