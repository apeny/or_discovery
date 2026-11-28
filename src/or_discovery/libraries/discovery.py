"""Local metadata proposals from inert files. No imports, commands or downloads."""

from __future__ import annotations

from pathlib import Path
import tomllib
from typing import Any

from .models import LibraryResource


def discover_local(path: str | Path) -> dict[str, Any]:
    try:
        location = Path(path).expanduser().resolve(strict=True)
    except OSError:
        raise ValueError("Local resource path does not exist or is unavailable.") from None
    root = location if location.is_dir() else location.parent
    files = [location] if location.is_file() else list(root.iterdir())
    evidence = []
    payload = LibraryResource(name=root.name or "local-resource", local_path=str(location)).to_dict()
    lean_toolchain = root / "lean-toolchain"
    lakefile = root / "lakefile.toml"
    pyproject = root / "pyproject.toml"
    if lean_toolchain.is_file() or any(p.suffix == ".lean" for p in files):
        payload.update(resource_type="lean", programming_language="Lean4")
        if lean_toolchain.is_file():
            payload["runtime"] = lean_toolchain.read_text(encoding="utf-8").strip()
            evidence.append("lean-toolchain")
        if lakefile.is_file():
            data = tomllib.loads(lakefile.read_text(encoding="utf-8"))
            payload["dependencies"] = [str(item.get("name", "unknown")) + "@" + str(item.get("rev", "unknown")) for item in data.get("require", [])]
            evidence.append("lakefile.toml")
    elif pyproject.is_file() or any(p.suffix == ".py" for p in files):
        payload.update(resource_type="python", programming_language="Python")
        if pyproject.is_file():
            project = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project", {})
            payload["version"] = project.get("version", "unknown")
            payload["dependencies"] = project.get("dependencies", ["unknown"])
            payload["runtime"] = project.get("requires-python", "unknown")
            evidence.append("pyproject.toml")
    elif any(p.suffix.lower() in {".md", ".txt", ".pdf"} for p in files):
        payload["resource_type"] = "paper"
    if (root / "LICENSE").is_file():
        evidence.append("LICENSE (present; license interpretation not verified)")
    payload["evidence"] = evidence
    payload["proposal_only"] = True
    return payload

