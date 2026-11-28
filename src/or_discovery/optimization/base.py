"""An enumerable finite-horizon model contract, independent of any solver."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from typing import Iterable, Protocol

Vector = tuple[int, ...]
PROBABILITY_TOLERANCE = 1e-12


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def digest(value) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer >= {minimum}.")
    return value


def number(value, label, minimum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number.")
    try:
        result = float(value)
    except OverflowError:
        raise ValueError(f"{label} exceeds supported numeric precision.") from None
    if not math.isfinite(result) or (minimum is not None and result < minimum):
        raise ValueError(f"{label} must be finite" + (f" and >= {minimum}." if minimum is not None else "."))
    return result


def vector(value, size, label, minimum=None):
    if not isinstance(value, (list, tuple)) or len(value) != size or any(type(item) is not int or (minimum is not None and item < minimum) for item in value):
        raise ValueError(f"{label} must contain {size} valid integer components.")
    return tuple(value)


@dataclass(frozen=True, slots=True)
class Variable:
    name: str
    kind: str
    lower: int | None
    upper: int | None

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name or self.kind != "integer":
            raise ValueError("This finite-grid interface requires named integer variables.")
        if any(value is not None and type(value) is not int for value in (self.lower, self.upper)) or (self.lower is not None and self.upper is not None and self.upper < self.lower):
            raise ValueError("Invalid variable bounds.")


@dataclass(frozen=True, slots=True)
class Outcome:
    demand: Vector
    probability: float


class FiniteHorizonModel(Protocol):
    horizon: int
    initial_state: Vector
    state_variables: tuple[Variable, ...]
    decision_variables: tuple[Variable, ...]

    def feasible_actions(self, period: int, state: Vector) -> Iterable[Vector]: ...
    def outcomes(self, period: int, state: Vector, action: Vector) -> Iterable[Outcome]: ...
    def transition(self, period: int, state: Vector, action: Vector, demand: Vector) -> Vector: ...
    def stage_cost(self, period: int, state: Vector, action: Vector, demand: Vector) -> float: ...
    def terminal_cost(self, state: Vector) -> float: ...
    def describe(self) -> dict: ...


def model_hash(model: FiniteHorizonModel) -> str:
    """Hash the declared mathematics, resolved parameters and distributions."""
    return digest(model.describe())
