import json
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from or_discovery.agent_models import AgentTurnFailed, ContextBudget
from or_discovery.config import Settings
from or_discovery.errors import LLMError
from or_discovery.models import ResearchProject
from or_discovery.research_agent import ResearchAgent
from or_discovery.research_context import ResearchContextBuilder
from or_discovery.research_memory import ResearchMemory
from or_discovery.records import read_record
from or_discovery.workflow import run_research
from tests.agent_helpers import AgentFileTestCase, SpyAdapter


class ResearchAgentTests(AgentFileTestCase):
    def test_second_turn_receives_first_question_and_answer(self):
        session = self.session()
        adapter = SpyAdapter()
        agent = self.agent(adapter)
        first = agent.ask(session.id, "FIRST_QUESTION_MARKER")
        second = agent.ask(session.id, "SECOND_QUESTION_MARKER")
        text = "\n".join(m.content for m in adapter.calls[1])
        self.assertIn("FIRST_QUESTION_MARKER", text)
        self.assertIn(first.response.content, text)
        self.assertEqual(second.parent_turn_id, first.id)
        self.assertEqual([t.sequence for t in self.memory.turns(session.id)], [1, 2])

    def test_restart_recovers_history(self):
        session = self.session()
        self.agent().ask(session.id, "BEFORE_RESTART")
        spy = SpyAdapter()
        ResearchAgent(ResearchMemory(self.memory.root), adapter=spy).ask(session.id, "AFTER_RESTART")
        self.assertIn("BEFORE_RESTART", "\n".join(m.content for m in spy.calls[0]))

    def test_projects_and_sessions_do_not_share_conversations(self):
        first = self.session()
        self.agent().ask(first.id, "PRIVATE_CONVERSATION_MARKER")
        for session in (self.session(), self.memory.create_session(ResearchProject("other"))):
            spy = SpyAdapter()
            self.agent(spy).ask(session.id, "public question")
            self.assertNotIn("PRIVATE_CONVERSATION_MARKER", "\n".join(m.content for m in spy.calls[0]))

    def test_default_mock_needs_no_key_and_never_connects(self):
        session = self.session()
        with patch("or_discovery.llm.build_opener") as opener:
            turn = ResearchAgent(self.memory, settings=Settings.from_env(None, {})).ask(session.id, "Hello")
        self.assertEqual(turn.response.content, "[mock] Hello")
        self.assertEqual(turn.response.provider, "mock")
        opener.assert_not_called()

    def test_simulated_openai_compatible_response_persists_and_resumes(self):
        session = self.session()
        token = uuid4().hex
        settings = Settings.from_env(None, {
            "OR_DISCOVERY_LLM_PROVIDER": "openai-compatible", "OR_DISCOVERY_LLM_MODEL": "test-model",
            "OR_DISCOVERY_LLM_BASE_URL": "https://example.test/v1", "OR_DISCOVERY_LLM_API_KEY": token,
            "OR_DISCOVERY_LLM_TIMEOUT_SECONDS": "7",
        })
        agent = ResearchAgent(self.memory, settings=settings)
        with patch("or_discovery.llm.build_opener") as opener:
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = b'{"model":"test-model","choices":[{"message":{"content":"Uncertainty: insufficient evidence."}}]}'
            turn = agent.ask(session.id, "First compatible question")
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url, "https://example.test/v1/chat/completions")
            self.assertEqual(json.loads(request.data)["model"], "test-model")
            self.assertEqual(opener.return_value.open.call_args.kwargs["timeout"], 7)
            self.assertEqual(request.get_header("Authorization"), "Bearer " + token)
        restarted = ResearchMemory(self.memory.root).turns(session.id)[0]
        self.assertEqual(restarted.response.provider, "openai-compatible")
        self.assertNotIn(token, Path(turn.path).read_text(encoding="utf-8"))
        spy = SpyAdapter()
        self.agent(spy).ask(session.id, "follow-up")
        self.assertIn("First compatible question", "\n".join(m.content for m in spy.calls[0]))

    def test_llm_failure_is_saved_without_secret_or_fake_completion(self):
        session = self.session()
        token = uuid4().hex
        adapter = SpyAdapter()
        with patch.object(adapter, "complete", side_effect=LLMError(token)):
            with self.assertRaises(AgentTurnFailed):
                self.agent(adapter).ask(session.id, "failed question")
        failed = self.memory.turns(session.id)[0]
        self.assertEqual(failed.status, "failed")
        self.assertEqual(failed.error["stage"], "model")
        self.assertIsNone(failed.response)
        self.assertNotIn(token, Path(failed.path).read_text(encoding="utf-8"))
        next_turn = self.agent().ask(session.id, "retry")
        self.assertEqual(next_turn.sequence, 2)
        self.assertEqual(next_turn.parent_turn_id, failed.id)

    def test_history_limit_and_long_answers_stay_within_global_budget(self):
        self.paper.write_text("LONG_MATERIAL_WITH_HISTORY " * 3000, encoding="utf-8")
        session = self.session(papers=[self.paper])
        self.agent(SpyAdapter(reply="large answer " * 3000)).ask(session.id, "old question")
        builder = ResearchContextBuilder(ContextBudget(max_chars=2500, max_source_chars=400, max_history_turns=1))
        turn = self.agent(context_builder=builder).ask(session.id, "new question")
        self.assertLessEqual(turn.context.used_chars, 2500)
        self.assertTrue(any(h["status"] in {"truncated", "omitted"} for h in turn.context.history))
        self.assertIn("[history excerpt truncated]", "\n".join(m.content for m in turn.context.messages))

    def test_history_count_omissions_are_reported(self):
        session = self.session()
        for question in ("one", "two", "three"):
            self.agent().ask(session.id, question)
        builder = ResearchContextBuilder(ContextBudget(max_history_turns=1))
        turn = self.agent(context_builder=builder).ask(session.id, "four")
        self.assertEqual(sum(h["status"] == "omitted" for h in turn.context.history), 2)

    def test_unfounded_reply_has_saved_critic_findings(self):
        session = self.session()
        reply = "已经证明所有库存策略在所有需求分布下都全局最优，无需额外假设。"
        turn = self.agent(SpyAdapter(reply)).ask(session.id, "Can we infer universal optimality?")
        self.assertEqual(turn.critique.verdict, "review-required")
        self.assertIn("overgeneralization", {f.code for f in turn.critique.findings})
        self.assertEqual(self.memory.turns(session.id)[0].critique.to_dict(), turn.critique.to_dict())

    def test_legacy_csv_workflow_and_record_contract_remain_unchanged(self):
        path = self.root / "legacy.json"
        record = run_research(self.csv, question="legacy", output=path, settings=Settings())
        self.assertEqual(len(record.messages), 2)
        self.assertEqual(read_record(path).response.provider, "mock")
        payload = record.to_dict()
        payload["interaction"]["response"]["provider"] = "openai-compatible"
        from or_discovery.records import ResearchRecord
        with self.assertRaises(ValueError):
            ResearchRecord.from_dict(payload)

    def test_invalid_model_response_is_persisted_as_failure(self):
        session = self.session()
        adapter = SpyAdapter()
        with patch.object(adapter, "complete", return_value=None):
            with self.assertRaises(AgentTurnFailed):
                self.agent(adapter).ask(session.id, "question")
        self.assertEqual(self.memory.turns(session.id)[0].error["stage"], "model")

    def test_critic_failure_is_saved_with_its_model_response(self):
        session = self.session()
        from or_discovery.research_critic import ResearchCritic
        critic = ResearchCritic()
        with patch.object(critic, "evaluate", side_effect=ValueError("internal critic failure")):
            with self.assertRaises(AgentTurnFailed):
                self.agent(critic=critic).ask(session.id, "question")
        failure = self.memory.turns(session.id)[0]
        self.assertEqual(failure.error["stage"], "critic")
        self.assertIsNotNone(failure.response)
        self.assertIsNone(failure.critique)

