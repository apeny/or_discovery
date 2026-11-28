"""A sequential multi-turn research controller using existing LLM adapters."""

from __future__ import annotations

from uuid import uuid4

from .agent_models import AgentTurnFailed, ContextBudgetExceeded, ResearchTurn, now, text, validate_response
from .config import Settings
from .llm import LLMAdapter, create_adapter
from .research_context import ResearchContextBuilder
from .research_critic import ResearchCritic
from .research_memory import ResearchMemory


class ResearchAgent:
    def __init__(
        self, memory: ResearchMemory, *, adapter: LLMAdapter | None = None, settings: Settings | None = None,
        context_builder: ResearchContextBuilder | None = None, critic: ResearchCritic | None = None,
    ) -> None:
        self.memory = memory
        self.adapter = adapter if adapter is not None else create_adapter(settings if settings is not None else Settings.from_env())
        self.context_builder = context_builder or ResearchContextBuilder()
        self.critic = critic or ResearchCritic()

    def ask(self, session_id: str, question: str, *, project_id: str | None = None) -> ResearchTurn:
        text(question, "question")
        session = self.memory.load_session(session_id, project_id=project_id)
        with self.memory.session_lock(session_id):
            history = self.memory.turns(session_id)
            started = now()
            turn_id = str(uuid4())
            sequence = len(history) + 1
            parent = history[-1].id if history else None
            context = response = critique = None
            stage = "context"
            try:
                context = self.context_builder.build(session, question, history=history, experiments=self.memory.experiments(session_id))
                stage = "model"
                candidate = self.adapter.complete(context.messages)
                validate_response(candidate)
                response = candidate
                stage = "critic"
                critique = self.critic.evaluate(response, context)
                turn = ResearchTurn(
                    id=turn_id, session_id=session_id, project_id=session.project.id, sequence=sequence,
                    parent_turn_id=parent, question=question, status="completed", started_at=started, completed_at=now(),
                    context=context, response=response, critique=critique,
                    requested_budget=self.context_builder.budget,
                )
            except Exception as exc:
                # Never persist arbitrary provider errors, reprs, tracebacks or credentials.
                failure = ResearchTurn(
                    id=turn_id, session_id=session_id, project_id=session.project.id, sequence=sequence,
                    parent_turn_id=parent, question=question, status="failed", started_at=started, completed_at=now(),
                    context=context, response=response, critique=critique,
                    requested_budget=self.context_builder.budget,
                    error={"stage": stage, "type": type(exc).__name__, "message": "Research turn failed during " + stage + "; provider details were not retained."},
                )
                self.memory.save_turn(failure)
                if isinstance(exc, ContextBudgetExceeded):
                    raise
                raise AgentTurnFailed(f"Turn {turn_id} failed during {stage}; its failure record was saved.") from None
            return self.memory.save_turn(turn)

