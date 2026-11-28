"""JSON persistence with exclusive creation: existing outputs are preserved."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import ResearchProject


def write_json_new(path: str | Path, payload: dict[str, Any]) -> Path:
    destination = Path(path).expanduser()
    # Serialize first so a bad payload cannot leave an empty output file.
    text = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8", newline="\n") as output:
        output.write(text)
    return destination


def read_project(path: str | Path) -> ResearchProject:
    return ResearchProject.from_dict(json.loads(Path(path).expanduser().read_text(encoding="utf-8-sig")))

