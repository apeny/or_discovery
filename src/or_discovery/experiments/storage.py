"""Exclusive-create experiment JSON, separate from frozen research records."""

from pathlib import Path
import json

from ..agent_models import identifier
from ..storage import write_json_new
from .models import ExperimentRecord


class ExperimentStore:
    def __init__(self, root=".or-discovery/optimization-experiments"):
        self.root = Path(root).expanduser().resolve()

    def safe(self, path):
        if not path.resolve().is_relative_to(self.root):
            raise ValueError("Experiment path escapes its root.")
        for item in (path, *path.parents):
            if item == self.root:
                break
            if item.is_symlink():
                raise ValueError("Experiment paths must not follow symbolic links.")
        return path

    def path(self, experiment_id):
        return self.safe(self.root / "records" / (identifier(experiment_id) + ".json"))

    def save(self, record):
        snapshot = ExperimentRecord.from_dict(record.to_dict())
        write_json_new(self.path(snapshot.experiment_id), snapshot.to_dict())
        return snapshot

    def load(self, experiment_id, *, project_id=None):
        path = self.path(experiment_id)
        if path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("Experiment JSON exceeds the 64 MiB read limit.")
        record = ExperimentRecord.from_dict(json.loads(path.read_text(encoding="utf-8")))
        if record.experiment_id != experiment_id or (project_id is not None and record.project_id != project_id):
            raise ValueError("Experiment identity or expected project does not match.")
        return record

    def list(self, *, project_id=None, limit=100):
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Experiment list limit must be in [1,1000].")
        records = []
        for path in sorted(self.safe(self.root / "records").glob("*.json")):
            record = self.load(path.stem)
            if project_id is None or record.project_id == project_id:
                records.append(record)
                if len(records) >= limit:
                    break
        return sorted(records, key=lambda record: (record.created_at, record.experiment_id))

    def batch_directory(self, batch_id):
        return self.safe(self.root / "batches" / identifier(batch_id))

    def load_batch(self, batch_id):
        folder = self.batch_directory(batch_id)
        path = self.safe(folder / "manifest.json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("schema_version") != 1 or payload.get("record_type") != "optimization_batch" or payload.get("batch_id") != batch_id:
            raise ValueError("Invalid optimization batch manifest.")
        if payload["completed_count"] != sum(case["status"] == "completed" for case in payload["cases"]) or payload["failed_count"] != sum(case["status"] == "failed" for case in payload["cases"]):
            raise ValueError("Batch completion counts are inconsistent.")
        return payload
