"""A small sequential CSV -> statistics -> Mock LLM -> research record flow."""

from __future__ import annotations

import errno
import json
from datetime import datetime, timezone
from pathlib import Path

from .analysis import analyze_csv
from .config import Settings
from .errors import ConfigurationError, DataImportError
from .ingest import import_dataset
from .llm import ChatMessage, create_adapter
from .models import ResearchProject
from .records import ResearchRecord, save_record


def _now() -> datetime:
    return datetime.now(timezone.utc)


def run_research(
    csv_path: str | Path, *, question: str, output: str | Path,
    project_name: str | None = None, project: ResearchProject | None = None,
    description: str = "", encoding: str = "utf-8-sig", delimiter: str = ",",
    settings: Settings | None = None,
) -> ResearchRecord:
    """Complete and save one offline research run; never modify its inputs.

    An existing project is cloned into the saved record. Reusing an unchanged
    dataset keeps its ID. A different version of the same source needs a new
    project. Failed runs do not create a completed record.
    """
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Research question must be non-empty text.")
    destination = Path(output).expanduser()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(errno.EEXIST, "Refusing to overwrite an existing research record", str(destination))
    settings = Settings.from_env() if settings is None else settings
    if settings.provider != "mock":
        raise ConfigurationError("This research workflow requires OR_DISCOVERY_LLM_PROVIDER=mock.")
    if project is not None and project_name is not None:
        raise ValueError("Choose an existing project or a new project name, not both.")
    started = _now()
    steps = []
    if project is None:
        snapshot = ResearchProject(
            name=project_name if project_name is not None else Path(csv_path).stem + " research",
            description=description,
        )
    else:
        snapshot = ResearchProject.from_dict(project.to_dict())
    if Path(csv_path).suffix.lower() != ".csv":
        raise DataImportError("Research workflow currently supports .csv files only.")
    asset = import_dataset(csv_path, encoding=encoding, delimiter=delimiter)
    existing = next((item for item in snapshot.datasets if item.path == asset.path), None)
    if existing is not None:
        if existing.sha256 != asset.sha256 or existing.columns != asset.columns or existing.row_count != asset.row_count:
            raise DataImportError("Project references a different version of this CSV; use a new project snapshot.")
        # Honor the current import options when analyzing a reused asset.
        asset.id = existing.id
        snapshot.datasets[snapshot.datasets.index(existing)] = asset
    else:
        snapshot.add_dataset(asset)
    steps.append({"stage": "import", "completed_at": _now().isoformat()})
    analysis = analyze_csv(asset)
    steps.append({"stage": "analysis", "completed_at": _now().isoformat()})
    evidence = {key: value for key, value in analysis.items() if key != "dataset_id"}
    messages = [
        ChatMessage("system", "Use the supplied CSV statistics as descriptive evidence. State data quality limits. This is an offline Mock interaction, not a validated research conclusion."),
        ChatMessage("user", "研究问题：" + question + "\n已计算的 CSV 全量统计：\n" + json.dumps(evidence, ensure_ascii=False, allow_nan=False)),
    ]
    response = create_adapter(settings).complete(messages)
    completed = _now()
    steps.append({"stage": "llm", "completed_at": completed.isoformat()})
    record = ResearchRecord(
        project=snapshot, dataset_id=asset.id, question=question, analysis=analysis,
        messages=messages, response=response, started_at=started, completed_at=completed, steps=steps,
    )
    save_record(destination, record)
    return record

