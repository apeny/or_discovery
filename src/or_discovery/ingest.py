"""CSV imports with lazy optional PDF and Parquet support.

Source files are read without modifying or copying them. Large tabular inputs
are streamed; only a small sample is retained in the asset manifest.
"""

from __future__ import annotations

import csv
import hashlib
import importlib
import math
from pathlib import Path
from typing import Any

from .errors import DataImportError, OptionalDependencyError
from .models import DatasetAsset

PREVIEW_ROWS = 5


def _optional(module: str, extra: str) -> Any:
    try:
        return importlib.import_module(module)
    except ImportError:
        raise OptionalDependencyError(
            f"{extra.upper()} support requires an optional dependency. "
            f'Install with: python -m pip install -e ".[{extra}]"'
        ) from None


def _csv_metadata(path: Path, encoding: str, delimiter: str) -> tuple[int, list[str], dict[str, Any]]:
    if len(delimiter) != 1 or delimiter in {"\r", "\n", '"', "\0"}:
        raise DataImportError("CSV delimiter must be a single non-quote, non-newline character.")
    with path.open("r", encoding=encoding, newline="") as source:
        reader = csv.reader(source, delimiter=delimiter, strict=True)
        columns = [column.strip() for column in next(reader, [])]
        if not columns or any(not column for column in columns):
            raise DataImportError("CSV must have a non-empty header with named columns.")
        if len(set(columns)) != len(columns):
            raise DataImportError("CSV column names must be unique after trimming whitespace.")
        count = 0
        sample = []
        for row in reader:
            if not row:  # Ignore truly empty lines, but keep records such as ',,'.
                continue
            if len(row) != len(columns):
                raise DataImportError(f"CSV record ending on line {reader.line_num} has {len(row)} fields; expected {len(columns)}.")
            count += 1
            if len(sample) < PREVIEW_ROWS:
                sample.append(dict(zip(columns, row)))
    return count, columns, {"encoding": encoding, "delimiter": delimiter, "sample_rows": sample}


def _pdf_metadata(path: Path) -> tuple[None, list[str], dict[str, Any]]:
    pypdf = _optional("pypdf", "pdf")
    with path.open("rb") as source:
        reader = pypdf.PdfReader(source)
        if reader.is_encrypted:
            raise DataImportError("Encrypted PDFs are not supported by this MVP.")
        previews = []
        remaining = 2000
        for page in reader.pages[:3]:
            text = (page.extract_text() or "")[:remaining]
            previews.append(text)
            remaining -= len(text)
            if remaining <= 0:
                break
        return None, [], {"page_count": len(reader.pages), "text_preview": "\n".join(previews), "ocr_performed": False}


def _json_preview(value: Any) -> Any:
    """Normalize Arrow samples, including NaN/Infinity, to portable JSON."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(key): _json_preview(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_preview(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _parquet_metadata(path: Path) -> tuple[int, list[str], dict[str, Any]]:
    parquet = _optional("pyarrow.parquet", "parquet")
    with parquet.ParquetFile(path) as source:
        # Batches avoid loading a complete large file just to inspect five rows.
        batch = next(iter(source.iter_batches(batch_size=PREVIEW_ROWS)), None)
        sample = batch.to_pylist() if batch is not None else []
        # Arrow values can contain dates, Decimals or bytes; samples use strings
        # for non-JSON values while preserving standard JSON scalar types.
        sample = _json_preview(sample)
        return source.metadata.num_rows, list(source.schema_arrow.names), {"sample_rows": sample}


def import_dataset(
    path: str | Path, *, name: str | None = None, encoding: str = "utf-8-sig", delimiter: str = ","
) -> DatasetAsset:
    source = Path(path).expanduser()
    try:
        if not source.is_file():
            raise DataImportError(f"Dataset file does not exist or is not a file: {source}")
        source = source.resolve(strict=True)
        kind = source.suffix.lower().lstrip(".")
        if kind == "csv":
            row_count, columns, metadata = _csv_metadata(source, encoding, delimiter)
        elif kind == "pdf":
            row_count, columns, metadata = _pdf_metadata(source)
        elif kind == "parquet":
            row_count, columns, metadata = _parquet_metadata(source)
        else:
            raise DataImportError("Unsupported file type; use .csv, .pdf or .parquet.")
        digest = hashlib.sha256()
        with source.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return DatasetAsset(
            name=source.stem if name is None else name, path=str(source), format=kind,
            row_count=row_count, columns=columns, metadata=metadata,
            size_bytes=source.stat().st_size, sha256=digest.hexdigest(),
        )
    except DataImportError:
        raise
    except (UnicodeError, LookupError):
        raise DataImportError("Unable to decode the dataset. For CSV, try --encoding gb18030 or the source encoding.") from None
    except csv.Error as exc:
        raise DataImportError(f"Invalid CSV: {exc}") from None
    except (OSError, ValueError) as exc:
        raise DataImportError(f"Unable to import dataset: {exc}") from None
    except Exception:
        # Third-party parser errors are intentionally not dumped to the CLI.
        raise DataImportError("The optional parser could not read the file; check its format and integrity.") from None

