"""Thin CLI for project sessions, turns and manually recorded experiments."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .agent_models import ContextBudget, LibraryReference
from .config import Settings
from .research_agent import ResearchAgent
from .research_context import ResearchContextBuilder
from .research_memory import ResearchMemory
from .storage import read_project


def configure_parser(commands: Any) -> None:
    agent = commands.add_parser("agent", help="multi-turn project research, memory and answer review")
    agent.add_argument("--memory", type=Path, default=Path(".or-discovery/research-memory"))
    actions = agent.add_subparsers(dest="agent_action", required=True)
    create = actions.add_parser("create", help="create an immutable project session and material associations")
    create.add_argument("--project", required=True, type=Path)
    create.add_argument("--paper", type=Path, action="append", default=[])
    create.add_argument("--research-record", type=Path, action="append", default=[])
    create.add_argument("--library", action="append", default=[])
    create.add_argument("--library-query", default="", help="saved keyword query for the selected libraries; otherwise use each question")
    create.add_argument("--registry", type=Path, default=Path(".or-discovery/library-registry"))
    ask = actions.add_parser("ask", aliases=["continue"], help="ask or continue a saved session")
    ask.add_argument("session_id")
    ask.add_argument("--question", required=True)
    ask.add_argument("--project-id", help="optional expected project identity")
    ask.add_argument("--max-context-chars", type=int, default=24000)
    ask.add_argument("--max-source-chars", type=int, default=6000)
    ask.add_argument("--max-history-turns", type=int, default=8)
    history = actions.add_parser("history", aliases=["show"], help="show turns including stored critiques and failures")
    history.add_argument("session_id")
    history.add_argument("--project-id")
    sessions = actions.add_parser("sessions", help="list sessions, optionally restricted to a project")
    sessions.add_argument("--project-id")
    add = actions.add_parser("experiment-add", help="save structured experiment metadata; does not execute code")
    add.add_argument("session_id")
    add.add_argument("--file", required=True, type=Path)
    experiments = actions.add_parser("experiments", help="list experiments associated with the session")
    experiments.add_argument("session_id")
    show = actions.add_parser("experiment-show", help="read one saved experiment")
    show.add_argument("session_id")
    show.add_argument("experiment_id")
    for parser in (create, ask, history, sessions, add, experiments, show):
        parser.add_argument("--memory", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS)


def execute_agent(args: argparse.Namespace) -> dict[str, Any]:
    memory = ResearchMemory(args.memory)
    action = args.agent_action
    if action == "create":
        session = memory.create_session(
            read_project(args.project), papers=args.paper, research_records=args.research_record,
            libraries=[LibraryReference(name, args.library_query) for name in args.library], registry_path=args.registry,
        )
        return session.to_dict()
    if action in {"ask", "continue"}:
        budget = ContextBudget(args.max_context_chars, args.max_source_chars, args.max_history_turns)
        agent = ResearchAgent(memory, settings=Settings.from_env(args.env_file), context_builder=ResearchContextBuilder(budget))
        return agent.ask(args.session_id, args.question, project_id=args.project_id).to_dict()
    if action in {"history", "show"}:
        session = memory.load_session(args.session_id, project_id=args.project_id)
        turns = memory.turns(args.session_id)
        return {"session": session.to_dict(), "count": len(turns), "turns": [turn.to_dict() for turn in turns]}
    if action == "sessions":
        sessions = memory.sessions(project_id=args.project_id)
        return {"count": len(sessions), "sessions": [session.to_dict() for session in sessions]}
    if action == "experiment-add":
        payload = json.loads(args.file.read_text(encoding="utf-8-sig"))
        required = {"hypothesis", "method", "parameters", "metrics", "result", "limitations"}
        allowed = required | {"seed", "research_record", "experiment_id"}
        if not isinstance(payload, dict) or not required.issubset(payload) or set(payload) - allowed:
            raise ValueError("Experiment metadata must contain hypothesis, method, parameters, metrics, result and limitations.")
        return memory.save_experiment(args.session_id, **payload).to_dict()
    if action == "experiments":
        values = memory.experiments(args.session_id)
        return {"count": len(values), "experiments": [value.to_dict() for value in values]}
    return memory.get_experiment(args.session_id, args.experiment_id).to_dict()

