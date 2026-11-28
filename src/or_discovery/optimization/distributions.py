"""Finite discrete demand; no sampling or implicit infinite-tail truncation."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math

from .base import PROBABILITY_TOLERANCE, canonical, integer, number


@dataclass(frozen=True, slots=True)
class FiniteDemand:
    spec_json: str
    pmf: tuple[tuple[int, float], ...]

    def __post_init__(self):
        if not self.pmf or len(self.pmf) > 512 or len({value for value, _ in self.pmf}) != len(self.pmf):
            raise ValueError("Demand needs 1..512 unique finite support values.")
        for value, probability in self.pmf:
            integer(value, "demand")
            if not 0 < number(probability, "probability") <= 1:
                raise ValueError("Positive support probabilities must be in (0,1].")
        if not math.isclose(math.fsum(p for _, p in self.pmf), 1.0, rel_tol=0, abs_tol=PROBABILITY_TOLERANCE):
            raise ValueError("Demand probabilities must sum to one.")

    @classmethod
    def from_spec(cls, spec):
        if not isinstance(spec, dict):
            raise ValueError("Demand distribution must be an explicit object.")
        family = spec.get("family")
        keys = {"deterministic": {"family", "value"}, "uniform": {"family", "low", "high"}, "binomial": {"family", "n", "p"}, "categorical": {"family", "pmf"}}
        if not isinstance(family, str) or family not in keys or set(spec) != keys[family]:
            raise ValueError("Supported exact finite families: deterministic, uniform, binomial, categorical; provide all required fields.")
        resolved = dict(spec)
        if family == "deterministic":
            raw = [(integer(spec["value"], "demand"), 1.0)]
        elif family == "uniform":
            low, high = integer(spec["low"], "low"), integer(spec["high"], "high")
            if high < low or high - low + 1 > 512:
                raise ValueError("Uniform support must contain 1..512 nonnegative integers.")
            raw = [(value, 1 / (high - low + 1)) for value in range(low, high + 1)]
        elif family == "binomial":
            n, p = integer(spec["n"], "n"), number(spec["p"], "p", 0)
            if n > 256 or p > 1:
                raise ValueError("Binomial requires n<=256 and p in [0,1].")
            raw = [(k, math.comb(n, k) * p ** k * (1 - p) ** (n - k)) for k in range(n + 1)]
            if 0 < p < 1 and any(probability == 0 for _, probability in raw):
                raise ValueError("Binomial probability underflow; this float solver cannot silently truncate support.")
            resolved["p"] = p
        else:
            rows = spec["pmf"]
            if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 512:
                raise ValueError("Categorical pmf must contain 1..512 [demand, probability] rows.")
            raw = []
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    raise ValueError("Invalid categorical probability row.")
                raw.append((integer(row[0], "demand"), number(row[1], "probability", 0)))
            if len({value for value, _ in raw}) != len(raw):
                raise ValueError("Duplicate categorical demand values are ambiguous.")
        total = math.fsum(probability for _, probability in raw)
        if not math.isclose(total, 1.0, rel_tol=0, abs_tol=PROBABILITY_TOLERANCE):
            raise ValueError("Demand probabilities must sum to one; arbitrary normalization is not allowed.")
        pmf = tuple((value, probability / total) for value, probability in sorted(raw) if probability > 0)
        if family == "categorical":
            # Preserve canonical INPUT weights separately from effective weights.
            # Reconstructing then normalizes the same inputs once, instead of
            # repeatedly normalizing already-rounded probabilities.
            resolved["pmf"] = [list(row) for row in sorted(raw)]
        return cls(canonical(resolved), pmf)

    def to_spec(self):
        return json.loads(self.spec_json)

    def to_dict(self):
        return {"specification": self.to_spec(), "effective_pmf": [list(row) for row in self.pmf]}
