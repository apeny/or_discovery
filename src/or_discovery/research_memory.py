"""Project-isolated, append-only sessions, turns and experiment records."""

from __future__ import annotations

from contextlib import contextmanager
import errno
import json
import os
from pathlib import Path
from typing import Any, Iterator, Sequence
from uuid import uuid4

from .agent_models import ExperimentRecord, FileReference, LibraryReference, ResearchSession, ResearchTurn, identifier
from .errors import ORDiscoveryError
from .models import ResearchProject
from .records import read_record
from .storage import write_json_new


class SessionBusy(ORDiscoveryError):
    """Another process owns the session lock; no automatic lock deletion."""


class ResearchMemory:
    def __init__(self, root: str | Path = ".or-discovery/research-memory") -> None:
        self.root = Path(root).expanduser().resolve()

    def _safe(self, path: Path) -> Path:
        if not path.resolve().is_relative_to(self.root):
            raise ValueError("Memory path escapes its root.")
        for item in [path, *path.parents]:
            if item == self.root:
                break
            if item.is_symlink():
                raise ValueError("Memory paths must not use symbolic links.")
        return path

    def _directory(self, session_id: str) -> Path:
        return self._safe(self.root / "sessions" / identifier(session_id))

    def create_session(
        self, project: ResearchProject, *, papers: Sequence[str | Path] = (),
        research_records: Sequence[str | Path] = (), libraries: Sequence[LibraryReference | str] = (),
        registry_path: str | Path | None = None, session_id: str | None = None,
    ) -> ResearchSession:
        snapshot = ResearchProject.from_dict(project.to_dict())
        record_refs = [FileReference.from_path(path) for path in research_records]
        for reference in record_refs:
            self._check_record_project(reference, snapshot.id)
        session = ResearchSession(
            project=snapshot, papers=[FileReference.from_path(path) for path in papers], research_records=record_refs,
            libraries=[item if isinstance(item, LibraryReference) else LibraryReference(item) for item in libraries],
            registry_path=str(Path(registry_path or ".or-discovery/library-registry").expanduser().resolve()),
            id=session_id if session_id is not None else str(uuid4()),
        )
        directory = self._directory(session.id)
        directory.mkdir(parents=True, exist_ok=False)
        write_json_new(directory / "session.json", session.to_dict())
        return session

    @staticmethod
    def _check_record_project(reference: FileReference, project_id: str) -> None:
        if Path(reference.path).is_file():
            payload = json.loads(Path(reference.path).read_text(encoding="utf-8-sig"))
            recorded_project = ResearchTurn.from_dict(payload).project_id if isinstance(payload, dict) and payload.get("record_type") == "agent_turn" else read_record(reference.path).project.id
            if recorded_project != project_id:
                raise ValueError("Related research record belongs to a different project.")

    def load_session(self, session_id: str, *, project_id: str | None = None) -> ResearchSession:
        path = self._safe(self._directory(session_id) / "session.json")
        session = ResearchSession.from_dict(json.loads(path.read_text(encoding="utf-8")))
        if session.id != session_id or (project_id is not None and session.project.id != project_id):
            raise ValueError("Session identity or project does not match.")
        return session

    def sessions(self, *, project_id: str | None = None) -> list[ResearchSession]:
        directory = self._safe(self.root / "sessions")
        if not directory.exists():
            return []
        sessions = [self.load_session(path.parent.name) for path in directory.glob("*/session.json")]
        return sorted((s for s in sessions if project_id is None or s.project.id == project_id), key=lambda s: (s.created_at, s.id))

    @contextmanager
    def session_lock(self, session_id: str) -> Iterator[None]:
        self.load_session(session_id)
        lock = self._safe(self._directory(session_id) / ".write.lock")
        try:
            handle = lock.open("x", encoding="utf-8")
        except FileExistsError:
            raise SessionBusy("Session is busy or has an interrupted writer; inspect its lock before retrying.") from None
        try:
            with handle:
                handle.write(str(os.getpid()))
                handle.flush()
                yield
        finally:
            lock.unlink()

    def turn_path(self, session_id: str, sequence: int) -> Path:
        if type(sequence) is not int or sequence < 1:
            raise ValueError("Invalid turn sequence.")
        return self._safe(self._directory(session_id) / "turns" / f"{sequence:08d}.json")

    def turns(self, session_id: str) -> list[ResearchTurn]:
        session = self.load_session(session_id)
        directory = self._safe(self._directory(session_id) / "turns")
        turns = []
        for path in sorted(directory.glob("*.json")):
            turn = ResearchTurn.from_dict(json.loads(self._safe(path).read_text(encoding="utf-8")))
            if turn.session_id != session_id or turn.project_id != session.project.id or path.name != f"{turn.sequence:08d}.json":
                raise ValueError("Turn identity does not match its session or filename.")
            turns.append(turn)
        prior = None
        for sequence, turn in enumerate(turns, 1):
            if turn.sequence != sequence or turn.parent_turn_id != prior:
                raise ValueError("Research turn chain is incomplete or inconsistent.")
            prior = turn.id
        return turns

    def save_turn(self, turn: ResearchTurn) -> ResearchTurn:
        session = self.load_session(turn.session_id, project_id=turn.project_id)
        destination = self.turn_path(session.id, turn.sequence)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(errno.EEXIST, "Refusing to overwrite an existing turn", str(destination))
        previous = self.turns(session.id)
        if turn.sequence != len(previous) + 1 or turn.parent_turn_id != (previous[-1].id if previous else None):
            raise ValueError("Turn must append to the current session chain.")
        turn.path = str(destination)
        snapshot = ResearchTurn.from_dict(turn.to_dict())
        write_json_new(destination, snapshot.to_dict())
        return snapshot

    def save_experiment(
        self, session_id: str, *, hypothesis: str, method: str, parameters: dict[str, Any],
        metrics: dict[str, Any], result: str, limitations: list[str], seed: int | None = None,
        research_record: str | Path | None = None, experiment_id: str | None = None,
    ) -> ExperimentRecord:
        session = self.load_session(session_id)
        reference = FileReference.from_path(research_record) if research_record is not None else None
        if reference is not None:
            self._check_record_project(reference, session.project.id)
        experiment = ExperimentRecord(
            id=experiment_id if experiment_id is not None else str(uuid4()), session_id=session_id,
            project_id=session.project.id, hypothesis=hypothesis, method=method, parameters=parameters,
            metrics=metrics, result=result, limitations=limitations, seed=seed, research_record=reference,
        )
        with self.session_lock(session_id):
            path = self._safe(self._directory(session_id) / "experiments" / (experiment.id + ".json"))
            write_json_new(path, experiment.to_dict())
        return experiment

    def experiments(self, session_id: str) -> list[ExperimentRecord]:
        session = self.load_session(session_id)
        directory = self._safe(self._directory(session_id) / "experiments")
        values = []
        for path in directory.glob("*.json"):
            experiment = ExperimentRecord.from_dict(json.loads(self._safe(path).read_text(encoding="utf-8")))
            if experiment.session_id != session_id or experiment.project_id != session.project.id or path.stem != experiment.id:
                raise ValueError("Experiment belongs to a different session or project.")
            values.append(experiment)
        return sorted(values, key=lambda e: (e.created_at, e.id))

    def get_experiment(self, session_id: str, experiment_id: str) -> ExperimentRecord:
        identifier(experiment_id)
        result = next((e for e in self.experiments(session_id) if e.id == experiment_id), None)
        if result is None:
            raise ValueError("Experiment not found in this session.")
        return result

