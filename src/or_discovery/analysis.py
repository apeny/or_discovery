"""Full-file CSV statistics, independent of the importer's five-row preview."""

from __future__ import annotations

import csv
import hashlib
import math
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from typing import Any

from .errors import DataImportError
from .models import DatasetAsset


def _fingerprint(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _finite_number(value: Decimal) -> float | None:
    number = float(value)
    return number if math.isfinite(number) else None


@dataclass
class _ColumnStats:
    missing: int = 0
    text: int = 0
    invalid_numeric: int = 0
    count: int = 0
    total: Decimal = Decimal(0)
    mean: Decimal = Decimal(0)
    m2: Decimal = Decimal(0)
    minimum: Decimal | None = None
    maximum: Decimal | None = None
    examples: list[str] = field(default_factory=list)

    def add(self, raw: str) -> None:
        value = raw.strip()
        if not value:
            self.missing += 1
            return
        example = value[:120]
        if len(self.examples) < 5 and example not in self.examples:
            self.examples.append(example)
        try:
            number = Decimal(value)
        except InvalidOperation:
            self.text += 1
            return
        if not number.is_finite():
            self.invalid_numeric += 1
            return
        converted = float(number)
        if not math.isfinite(converted) or (converted == 0 and number != 0):
            self.invalid_numeric += 1
            return
        self.count += 1
        self.total += number
        delta = number - self.mean
        self.mean += delta / self.count
        self.m2 += delta * (number - self.mean)
        self.minimum = number if self.minimum is None else min(self.minimum, number)
        self.maximum = number if self.maximum is None else max(self.maximum, number)

    def to_dict(self, rows: int) -> dict[str, Any]:
        numeric_values = self.count + self.invalid_numeric
        kind = "mixed" if numeric_values and self.text else "numeric" if numeric_values else "text" if self.text else "empty"
        numeric = None
        warnings = []
        if self.invalid_numeric:
            warnings.append("NaN, Infinity and numbers outside the finite float range were excluded from numeric statistics.")
        if self.count:
            numeric = {
                "count": self.count,
                "sum": _finite_number(self.total),
                "min": _finite_number(self.minimum),
                "max": _finite_number(self.maximum),
                "mean": _finite_number(self.mean),
                "population_stddev": _finite_number((max(self.m2, Decimal(0)) / self.count).sqrt()),
            }
            if numeric["sum"] is None:
                warnings.append("The numeric sum exceeds the finite float range and is represented as null.")
        return {
            "inferred_type": kind, "non_missing_count": rows - self.missing,
            "missing_count": self.missing, "missing_fraction": self.missing / rows if rows else 0.0,
            "numeric_count": self.count, "text_count": self.text,
            "invalid_numeric_count": self.invalid_numeric,
            "numeric": numeric, "examples": list(self.examples), "warnings": warnings,
        }


def analyze_csv(asset: DatasetAsset) -> dict[str, Any]:
    """Profile all rows and reject a source which changed since its import.

    Empty/whitespace-only cells are missing. Other strings, including NA/null,
    remain observed values. Numeric statistics use finite numeric cells, even
    in mixed columns. Memory usage is bounded by column count and field size.
    """
    if asset.format != "csv":
        raise DataImportError("Research analysis currently supports CSV datasets only.")
    path = Path(asset.path)
    encoding = asset.metadata.get("encoding", "utf-8-sig")
    delimiter = asset.metadata.get("delimiter", ",")
    try:
        if _fingerprint(path) != asset.sha256:
            raise DataImportError("CSV changed since import; import the current file again.")
        with localcontext() as context:
            context.prec = 50
            states = [_ColumnStats() for _ in asset.columns]
            rows = 0
            preview = []
            with path.open("r", encoding=encoding, newline="") as source:
                reader = csv.reader(source, delimiter=delimiter, strict=True)
                header = [name.strip() for name in next(reader, [])]
                if header != asset.columns:
                    raise DataImportError("CSV columns changed since import.")
                for row in reader:
                    if not row:
                        continue
                    if len(row) != len(states):
                        raise DataImportError(f"CSV record ending on line {reader.line_num} has an inconsistent field count.")
                    rows += 1
                    if len(preview) < 5:
                        preview.append(dict(zip(header, row)))
                    for state, value in zip(states, row):
                        state.add(value)
            if rows != asset.row_count or _fingerprint(path) != asset.sha256:
                raise DataImportError("CSV changed during analysis; retry with a stable source file.")
            if preview != asset.metadata.get("sample_rows"):
                raise DataImportError("CSV preview differs from its imported snapshot; import it again.")
            columns = {name: state.to_dict(rows) for name, state in zip(asset.columns, states)}
        return {
            "dataset_id": asset.id, "source_sha256": asset.sha256,
            "row_count": rows, "column_count": len(columns),
            "missing_cells": sum(state.missing for state in states),
            "invalid_numeric_cells": sum(state.invalid_numeric for state in states),
            "columns": columns,
            "warnings": ["CSV contains no data rows."] if rows == 0 else [],
        }
    except DataImportError:
        raise
    except (OSError, UnicodeError, LookupError, csv.Error, ValueError, TypeError, InvalidOperation):
        raise DataImportError("Unable to analyze CSV; check its encoding, layout and source availability.") from None

