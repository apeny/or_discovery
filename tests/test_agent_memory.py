from pathlib import Path
from uuid import uuid4

from or_discovery.config import Settings
from or_discovery.models import ResearchProject
from or_discovery.research_memory import ResearchMemory, SessionBusy
from or_discovery.workflow import run_research
from tests.agent_helpers import AgentFileTestCase


class AgentMemoryTests(AgentFileTestCase):
    def test_sessions_are_persisted_and_filtered_by_project(self):
        session = self.session(papers=[self.paper])
        other = self.memory.create_session(ResearchProject("other"))
        restarted = ResearchMemory(self.memory.root)
        self.assertEqual(restarted.load_session(session.id).to_dict(), session.to_dict())
        self.assertEqual([s.id for s in restarted.sessions(project_id=self.project.id)], [session.id])
        with self.assertRaises(ValueError):
            restarted.load_session(other.id, project_id=self.project.id)

    def test_duplicate_session_id_preserves_original(self):
        session = self.session()
        before = self.memory.load_session(session.id).to_dict()
        with self.assertRaises(FileExistsError):
            self.memory.create_session(self.project, session_id=session.id)
        self.assertEqual(self.memory.load_session(session.id).to_dict(), before)

    def test_duplicate_turn_cannot_overwrite_history(self):
        session = self.session()
        turn = self.agent().ask(session.id, "first")
        before = Path(turn.path).read_bytes()
        with self.assertRaises(FileExistsError):
            self.memory.save_turn(turn)
        self.assertEqual(Path(turn.path).read_bytes(), before)

    def test_experiment_fields_persist_and_are_available_to_context(self):
        session = self.session()
        experiment = self.memory.save_experiment(session.id, hypothesis="EXPERIMENT_HYPOTHESIS", method="manual comparison", parameters={"n": 2}, metrics={"mean": 15}, result="observed mean", limitations=["two observations"], seed=7)
        loaded = ResearchMemory(self.memory.root).experiments(session.id)[0]
        self.assertEqual(loaded.to_dict(), experiment.to_dict())
        turn = self.agent().ask(session.id, "Discuss the experiment")
        self.assertIn("EXPERIMENT_HYPOTHESIS", "\n".join(m.content for m in turn.context.messages))

    def test_duplicate_experiment_id_is_refused(self):
        session = self.session()
        identifier = str(uuid4())
        values = dict(hypothesis="h", method="m", parameters={}, metrics={}, result="r", limitations=[], experiment_id=identifier)
        self.memory.save_experiment(session.id, **values)
        with self.assertRaises(FileExistsError):
            self.memory.save_experiment(session.id, **values)
        self.assertEqual(len(self.memory.experiments(session.id)), 1)

    def test_existing_csv_record_can_be_linked_without_modification(self):
        path = self.root / "csv-record.json"
        run_research(self.csv, question="baseline", output=path, project=self.project, settings=Settings())
        before = path.read_bytes()
        session = self.session()
        experiment = self.memory.save_experiment(session.id, hypothesis="h", method="CSV analysis", parameters={}, metrics={"mean": 15}, result="baseline", limitations=[], research_record=path)
        self.assertEqual(experiment.research_record.path, str(path.resolve()))
        self.assertEqual(path.read_bytes(), before)

    def test_cross_project_research_record_is_not_associated(self):
        path = self.root / "foreign.json"
        run_research(self.csv, question="foreign", output=path, project=ResearchProject("foreign"), settings=Settings())
        with self.assertRaises(ValueError):
            self.session(research_records=[path])

    def test_session_lock_prevents_concurrent_turns_and_is_released(self):
        session = self.session()
        with self.memory.session_lock(session.id):
            with self.assertRaises(SessionBusy):
                self.agent().ask(session.id, "concurrent")
        self.assertEqual(self.agent().ask(session.id, "after lock").status, "completed")

    def test_invalid_session_paths_are_rejected(self):
        for value in ("../outside", "", "not-a-uuid"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.memory.load_session(value)

