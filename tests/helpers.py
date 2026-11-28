from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from or_discovery.models import DatasetAsset


class FileTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="or-discovery-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def write(self, name: str, content: str, encoding: str = "utf-8") -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding=encoding, newline="")
        return path


def asset(**changes: object) -> DatasetAsset:
    values = {"name": "sample", "path": "/sample.csv", "format": "csv", "size_bytes": 12, "sha256": "0" * 64}
    values.update(changes)
    return DatasetAsset(**values)

