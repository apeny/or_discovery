"""Exclusive new artifacts in a separate discovery root; no experiment edits."""

import json
from pathlib import Path

from ..agent_models import fingerprint, identifier
from ..optimization.base import canonical
from ..storage import write_json_new
from .reports import PropertyReport


class PropertyStore:
    def __init__(self, root=".or-discovery/property-discovery"):
        self.root = Path(root).expanduser().resolve()

    def safe(self, path):
        path = Path(path)
        if not path.resolve().is_relative_to(self.root):
            raise ValueError("Discovery output escapes its root.")
        for item in [path, *path.parents]:
            if item == self.root:
                break
            if item.is_symlink():
                raise ValueError("Discovery outputs must not use symbolic links.")
        return path

    def path(self, property_id):
        return self.safe(self.root / "reports" / (identifier(property_id) + ".json"))

    def save(self, report):
        payload = PropertyReport.from_dict(report.to_dict()).to_dict()
        if len(canonical(payload).encode("utf-8")) > 32 * 1024 * 1024:
            raise ValueError("Property payload exceeds the 32 MiB serialization limit; narrow the explicit domain.")
        return write_json_new(self.path(report.property_id), payload)

    def save_analysis(self, analysis):
        analysis.assert_intact()
        payload = analysis.to_dict()
        if len(canonical(payload).encode("utf-8")) > 32 * 1024 * 1024:
            raise ValueError("Action payload exceeds the 32 MiB serialization limit.")
        return write_json_new(self.safe(self.root / "actions" / (identifier(analysis.analysis_id) + ".json")), payload)

    @staticmethod
    def read(path):
        path = Path(path).expanduser().resolve()
        if path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("Report artifact exceeds the 64 MiB read limit.")
        before = fingerprint(path)
        report = PropertyReport.from_dict(json.loads(path.read_text(encoding="utf-8-sig")))
        if fingerprint(path) != before:
            raise ValueError("Report changed while being read.")
        return report

    def load(self, property_id):
        report = self.read(self.path(property_id))
        if report.property_id != property_id:
            raise ValueError("Report identity differs from its filename.")
        return report

    def list(self, *, limit=100):
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Report list limit must be in [1,1000].")
        directory = self.safe(self.root / "reports")
        return [self.load(path.stem) for path in sorted(directory.glob("*.json"))[:limit]]
