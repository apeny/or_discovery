from unittest.mock import patch

from or_discovery.agent_models import ContextBudget, ContextBudgetExceeded, LibraryReference, message_chars
from or_discovery.ingest import import_dataset
from or_discovery.libraries.models import LibraryResource
from or_discovery.libraries.registry import LibraryRegistry
from or_discovery.models import ResearchProject
from or_discovery.research_context import ResearchContextBuilder
from or_discovery.workflow import run_research
from or_discovery.config import Settings
from tests.agent_helpers import AgentFileTestCase, SpyAdapter


class AgentContextTests(AgentFileTestCase):
    def test_project_datasets_statistics_and_associated_paper_are_assembled(self):
        other = self.write("other.csv", "label,value\nOTHER_DATA_MARKER,99\n")
        self.project.add_dataset(import_dataset(other))
        context = ResearchContextBuilder().build(self.session(papers=[self.paper]), "What does the evidence say?")
        text = "\n".join(message.content for message in context.messages)
        for value in (self.project.name, self.project.description, "PAPER_EVIDENCE_MARKER", "OTHER_DATA_MARKER", '"mean": 15.0'):
            self.assertIn(value, text)
        source = next(s for s in context.sources if s.kind == "dataset")
        self.assertEqual(source.sha256, self.project.datasets[0].sha256)
        self.assertEqual(source.path, str(self.csv.resolve()))
        self.assertIn("[" + source.id + "]", text)

    def test_related_legacy_research_record_is_loaded(self):
        path = self.root / "old-research.json"
        run_research(self.csv, question="LEGACY_RESEARCH_QUESTION", output=path, project=self.project, settings=Settings())
        context = ResearchContextBuilder().build(self.session(research_records=[path]), "Compare with prior research")
        self.assertIn("LEGACY_RESEARCH_QUESTION", "\n".join(m.content for m in context.messages))
        self.assertTrue(any(s.kind == "research-record" and s.sha256 != "unknown" for s in context.sources))

    def test_library_retrieval_is_read_only_and_preserves_proof_status(self):
        self.write("lean/Proofs.lean", "theorem nash_result : True := by trivial\n")
        registry = LibraryRegistry(self.root / "registry")
        registry.register(LibraryResource(name="Proofs", resource_type="lean", programming_language="Lean4", local_path=str(self.root / "lean"), commit_hash="a" * 40))
        session = self.session(libraries=[LibraryReference("Proofs", "nash_result")], registry_path=registry.directory)
        with patch("or_discovery.libraries.adapters.lean_adapter.LeanAdapter.execute") as execute:
            context = ResearchContextBuilder().build(session, "Discuss the theorem")
        execute.assert_not_called()
        source = next(s for s in context.sources if s.kind == "library")
        self.assertEqual(source.proof_status, "not-checked")
        self.assertEqual(source.commit_hash, "a" * 40)
        self.assertIn("Proofs.lean", source.locator)

    def test_global_budget_and_per_source_caps_are_enforced(self):
        self.paper.write_text("LONG_PAPER " * 6000, encoding="utf-8")
        budget = ContextBudget(max_chars=2200, max_source_chars=500, max_history_turns=2)
        context = ResearchContextBuilder(budget).build(self.session(papers=[self.paper]), "Summarize")
        self.assertEqual(context.used_chars, message_chars(context.messages))
        self.assertLessEqual(context.used_chars, 2200)
        self.assertTrue(any(s.status in {"truncated", "omitted"} for s in context.sources))
        for source in context.sources:
            self.assertLessEqual(len(source.content), 500)
            if source.status in {"truncated", "omitted"}:
                self.assertTrue(source.reason)

    def test_mandatory_question_overflow_fails_before_model(self):
        adapter = SpyAdapter()
        builder = ResearchContextBuilder(ContextBudget(max_chars=900, max_source_chars=200))
        session = self.session()
        with self.assertRaises(ContextBudgetExceeded):
            self.agent(adapter, context_builder=builder).ask(session.id, "x" * 2000)
        self.assertEqual(adapter.calls, [])
        self.assertEqual(self.memory.turns(session.id)[0].error["stage"], "context")
        self.assertEqual(self.memory.turns(session.id)[0].to_dict()["requested_budget"]["max_chars"], 900)

    def test_missing_and_stale_materials_are_recorded_explicitly(self):
        session = self.session(papers=[self.paper, self.root / "missing.md"])
        self.paper.write_text("changed after association", encoding="utf-8")
        self.csv.unlink()
        context = ResearchContextBuilder().build(session, "What is available?")
        statuses = {(s.path, s.status) for s in context.sources}
        self.assertIn((str(self.paper.resolve()), "stale"), statuses)
        self.assertIn((str(self.csv.resolve()), "missing"), statuses)
        self.assertTrue(all(s.reason for s in context.sources if s.status in {"stale", "missing"}))

    def test_history_from_another_session_is_rejected(self):
        first, second = self.session(), self.session()
        turn = self.agent().ask(first.id, "Private first-session question")
        with self.assertRaises(ValueError):
            ResearchContextBuilder().build(second, "Unrelated", history=[turn])

    def test_wide_csv_does_not_bypass_total_budget(self):
        path = self.write("wide.csv", ",".join(f"x{i}" for i in range(200)) + "\n" + ",".join(str(i) for i in range(200)) + "\n")
        project = ResearchProject("wide", datasets=[import_dataset(path)])
        context = ResearchContextBuilder(ContextBudget(max_chars=4000, max_source_chars=1500)).build(self.memory.create_session(project), "Compare columns")
        self.assertLessEqual(message_chars(context.messages), 4000)
        self.assertTrue(any(s.kind == "dataset" and s.status == "truncated" for s in context.sources))

    def test_budget_values_are_validated_and_tokens_are_only_estimates(self):
        for changes in ({"max_chars": 0}, {"max_source_chars": -1}, {"max_history_turns": -1}, {"max_chars": True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                ContextBudget(**changes)
        context = ResearchContextBuilder().build(self.session(), "Question")
        self.assertTrue(context.to_dict()["token_estimate_is_approximate"])

    def test_agent_turn_can_be_explicitly_associated_with_a_new_session(self):
        original = self.session()
        turn = self.agent().ask(original.id, "ASSOCIATED_AGENT_TURN_MARKER")
        related = self.session(research_records=[turn.path])
        context = ResearchContextBuilder().build(related, "Review associated prior work")
        self.assertIn("ASSOCIATED_AGENT_TURN_MARKER", "\n".join(m.content for m in context.messages))
        self.assertEqual(context.history, [])

    def test_missing_optional_pdf_dependency_is_recorded_without_installing(self):
        path = self.write("paper.pdf", "PDF parser fixture")
        with patch.dict("sys.modules", {"pypdf": None}):
            context = ResearchContextBuilder().build(self.session(papers=[path]), "What can be read?")
        source = next(s for s in context.sources if s.path == str(path.resolve()))
        self.assertEqual(source.status, "unreadable")
        self.assertTrue(source.reason)

