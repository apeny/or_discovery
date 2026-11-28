from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from or_discovery.agent_models import ContextBudget, ContextBudgetExceeded, message_chars
from or_discovery.config import Settings
from or_discovery.knowledge_graph.integration import GraphContextBuilder, GraphResearchCritic
from or_discovery.knowledge_graph.library_import import LibraryGraphImporter
from or_discovery.knowledge_graph.retrieval import RetrievalConfig
from or_discovery.knowledge_graph.store import GraphStore
from or_discovery.research_agent import ResearchAgent
from or_discovery.research_context import ResearchContextBuilder
from or_discovery.research_memory import ResearchMemory
from tests.agent_helpers import SpyAdapter
from tests.graph_helpers import GraphFileTestCase


class GraphAgentTests(GraphFileTestCase):
    def setup_graph(self):
        store = self.new_store()
        registry = self.lean_registry()
        LibraryGraphImporter(store, registry).import_library(self.project, "Mini")
        return store

    def test_graph_context_preserves_node_ids_levels_hashes_and_locations(self):
        store = self.setup_graph()
        context = GraphContextBuilder(store).build(self.session(), "feasible")
        sources = [source for source in context.sources if source.kind == "knowledge-graph" and source.status in {"included", "truncated"}]
        self.assertTrue(sources)
        combined = "\n".join(message.content for message in context.messages)
        for source in sources:
            self.assertIn(source.facts["node_id"], combined)
            self.assertEqual(source.facts["evidence_level"], "static_indexed")
            self.assertNotEqual(source.sha256, "unknown")
            self.assertNotEqual(source.locator, "unknown")
        self.assertIn("never establish a mathematical proof", context.messages[0].content)

    def test_disabling_graph_is_identical_to_frozen_context_builder(self):
        store = self.new_store()
        session = self.session()
        with patch.object(store, "search", side_effect=AssertionError("graph must be disabled")):
            graph = GraphContextBuilder(store, config=RetrievalConfig(enabled=False)).build(session, "same question")
        base = ResearchContextBuilder().build(session, "same question")
        self.assertEqual(graph.to_dict(), base.to_dict())

    def test_graph_long_material_history_and_system_all_fit_final_budget(self):
        store = self.new_store()
        store.add_node(self.node("Theorem", title="Nash long statement", content="assumption text " * 6000))
        self.paper.write_text("long paper evidence " * 3000, encoding="utf-8")
        session = self.session(papers=[self.paper])
        self.agent(SpyAdapter("long answer " * 4000)).ask(session.id, "old question")
        budget = ContextBudget(3000, 450, 1)
        agent = ResearchAgent(self.memory, adapter=SpyAdapter(), context_builder=GraphContextBuilder(store, budget), critic=GraphResearchCritic())
        turn = agent.ask(session.id, "Nash")
        self.assertLessEqual(message_chars(turn.context.messages), 3000)
        self.assertEqual(turn.context.budget, budget)
        self.assertTrue(any(source.kind == "knowledge-graph" and source.status in {"truncated", "omitted"} and source.reason for source in turn.context.sources))

    def test_graph_mandatory_overflow_stops_before_adapter(self):
        store = self.new_store()
        session, spy = self.session(), SpyAdapter()
        agent = ResearchAgent(self.memory, adapter=spy, context_builder=GraphContextBuilder(store, ContextBudget(900, 200)))
        with self.assertRaises(ContextBudgetExceeded):
            agent.ask(session.id, "x" * 2000)
        self.assertEqual(spy.calls, [])
        self.assertEqual(self.memory.turns(session.id)[0].requested_budget.max_chars, 900)

    def test_existing_research_agent_can_use_graph_and_resume(self):
        store = self.setup_graph()
        session, spy = self.session(), SpyAdapter()
        before = store.stats(self.project.id)
        first = ResearchAgent(self.memory, adapter=spy, context_builder=GraphContextBuilder(store), critic=GraphResearchCritic()).ask(session.id, "feasible first")
        restarted = ResearchMemory(self.memory.root)
        second = ResearchAgent(restarted, adapter=spy, context_builder=GraphContextBuilder(store), critic=GraphResearchCritic()).ask(session.id, "feasible follow-up")
        self.assertIn("feasible first", "\n".join(message.content for message in spy.calls[1]))
        self.assertEqual(second.parent_turn_id, first.id)
        self.assertTrue(any(source.kind == "knowledge-graph" for source in restarted.turns(session.id)[1].context.sources))
        self.assertEqual(store.stats(self.project.id), before)

    def test_graph_mode_mock_is_offline_and_needs_no_key(self):
        store = self.setup_graph()
        with patch("or_discovery.llm.build_opener") as opener:
            turn = ResearchAgent(self.memory, settings=Settings(), context_builder=GraphContextBuilder(store), critic=GraphResearchCritic()).ask(self.session().id, "feasible")
        opener.assert_not_called()
        self.assertEqual(turn.response.provider, "mock")

    def test_foreign_project_graph_material_never_enters_context(self):
        store = self.new_store()
        store.add_node(self.node("Conjecture", title="PRIVATE_NASH_GRAPH", project_id=str(uuid4())))
        context = GraphContextBuilder(store).build(self.session(), "Nash")
        self.assertNotIn("PRIVATE_NASH_GRAPH", "\n".join(message.content for message in context.messages))

    def test_graph_relation_is_not_a_proof_critic_finding_is_saved(self):
        store = self.new_store()
        node = self.node("Conjecture", title="Nash conjecture")
        store.add_node(node)
        reply = f"Assumptions: none.\nEvidence: The supports edge proves the conjecture [src:graph:{node.id}].\nUncertainty: none."
        turn = ResearchAgent(self.memory, adapter=SpyAdapter(reply), context_builder=GraphContextBuilder(store), critic=GraphResearchCritic()).ask(self.session().id, "Nash")
        self.assertIn("graph-relation-is-not-proof", {finding.code for finding in turn.critique.findings})
        self.assertFalse(turn.critique.to_dict()["formal_verification"])
        self.assertEqual(self.memory.turns(turn.session_id)[0].critique.verdict, "review-required")

    def test_static_graph_source_cannot_be_claimed_formally_verified(self):
        store = self.new_store()
        node = self.node("Theorem", title="Nash result", evidence_level="static_indexed", proof_status="not-checked")
        store.add_node(node)
        context = GraphContextBuilder(store).build(self.session(), "Nash")
        critique = GraphResearchCritic().evaluate(f"Assumptions: finite.\nEvidence: It is kernel-verified [src:graph:{node.id}].\nUncertainty: limited scope.", context)
        self.assertIn("unverified-formal-claim", {finding.code for finding in critique.findings})

    def test_missing_graph_is_recorded_without_creating_database(self):
        store = GraphStore(self.root / "missing.sqlite3")
        context = GraphContextBuilder(store).build(self.session(), "Nash")
        self.assertTrue(any(source.kind == "knowledge-graph" and source.status == "unreadable" for source in context.sources))
        self.assertFalse(store.path.exists())

    def test_stale_graph_evidence_has_an_explained_context_source(self):
        store = self.setup_graph()
        self.write("lean/Mini/Basic.lean", "def changed := 1\n")
        context = GraphContextBuilder(store).build(self.session(), "feasible")
        self.assertTrue(any(source.kind == "knowledge-graph" and source.status == "stale" and source.reason for source in context.sources))

    def test_honest_graph_uncertainty_is_not_mistaken_for_a_proof_claim(self):
        store = self.new_store()
        node = self.node("Conjecture", title="Nash conjecture")
        store.add_node(node)
        context = GraphContextBuilder(store).build(self.session(), "Nash")
        critique = GraphResearchCritic().evaluate(f"Assumptions: finite games.\nEvidence: This supports edge cannot prove the conjecture [src:graph:{node.id}].\nUncertainty: independent verification needed.", context)
        self.assertNotEqual(critique.verdict, "review-required")
