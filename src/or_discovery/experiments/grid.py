"""Deterministic, bounded Cartesian parameter grids over explicit model inputs."""

from itertools import product
import math

from ..agent_models import clone
from ..optimization.base import canonical
from ..optimization.inventory import create_inventory

FIELDS = {"capacity", "horizon", "initial_inventory", "order_cost", "holding_cost", "lost_sales_cost", "terminal_inventory_cost"}
PAIR_FIELDS = FIELDS - {"capacity", "horizon"}


def valid_path(path):
    if not isinstance(path, str):
        return False
    parts = path.split(".")
    return (len(parts) == 1 and path in FIELDS) or (len(parts) == 2 and parts[0] in PAIR_FIELDS | {"demand"} and parts[1] in {"0", "1"})


def value_at(configuration, path):
    parts = path.split(".")
    value = configuration[parts[0]]
    return value[int(parts[1])] if len(parts) == 2 else value


def generate_grid(base_configuration, axes, *, max_runs=100):
    create_inventory(base_configuration)
    if not isinstance(axes, dict) or type(max_runs) is not int or not 1 <= max_runs <= 1000:
        raise ValueError("Grid axes must be an object and max_runs must be in [1,1000].")
    paths = sorted(axes)
    if any(not valid_path(path) for path in paths):
        raise ValueError("Unsupported grid path; use model parameters, pair components, or demand.0/demand.1.")
    for index, first in enumerate(paths):
        if any(second.startswith(first + ".") for second in paths[index + 1:]):
            raise ValueError("Overlapping parent/component grid axes are ambiguous.")
    for path in paths:
        values = axes[path]
        if not isinstance(values, (list, tuple)) or not values or len({canonical(value) for value in values}) != len(values):
            raise ValueError("Each grid axis needs a nonempty list of unique JSON values.")
    if math.prod(len(axes[path]) for path in paths) > max_runs:
        raise ValueError("Parameter grid exceeds max_runs; no experiments were started.")
    result = []
    # Resolve defaults first, so a component of terminal_inventory_cost can vary.
    base = create_inventory(base_configuration).configuration()
    for values in product(*(axes[path] for path in paths)):
        configuration = clone(base)
        for path, value in zip(paths, values):
            parts = path.split(".")
            if len(parts) == 1:
                configuration[path] = clone(value)
            else:
                configuration[parts[0]][int(parts[1])] = clone(value)
        create_inventory(configuration)  # Validate EVERY case before any output.
        result.append(configuration)
    return result
