"""Two-product periodic-review lost-sales inventory with shared order capacity."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import product
import math

from .base import Outcome, Variable, integer, number, vector
from .distributions import FiniteDemand

MODEL_ID = "two-product-stochastic-inventory"
MODEL_VERSION = "1.0.0"


@dataclass(frozen=True, slots=True)
class InventoryParameters:
    capacity: int
    horizon: int
    initial_inventory: tuple[int, int]
    order_cost: tuple[float, float]
    holding_cost: tuple[float, float]
    lost_sales_cost: tuple[float, float]
    terminal_inventory_cost: tuple[float, float] = (0.0, 0.0)

    def __post_init__(self):
        integer(self.capacity, "capacity")
        integer(self.horizon, "horizon", 1)
        object.__setattr__(self, "initial_inventory", vector(self.initial_inventory, 2, "initial_inventory", 0))
        for name in ("order_cost", "holding_cost", "lost_sales_cost", "terminal_inventory_cost"):
            values = getattr(self, name)
            if not isinstance(values, (tuple, list)) or len(values) != 2:
                raise ValueError(f"{name} must contain two cost coefficients.")
            object.__setattr__(self, name, tuple(number(value, name, 0) for value in values))


@dataclass(frozen=True, slots=True)
class TwoProductInventory:
    parameters: InventoryParameters
    demand: tuple[FiniteDemand, FiniteDemand]

    def __post_init__(self):
        if not isinstance(self.parameters, InventoryParameters) or not isinstance(self.demand, tuple) or len(self.demand) != 2 or any(not isinstance(law, FiniteDemand) for law in self.demand):
            raise ValueError("Inventory needs validated parameters and two finite demand distributions.")

    @property
    def horizon(self): return self.parameters.horizon

    @property
    def initial_state(self): return self.parameters.initial_inventory

    @property
    def state_variables(self):
        return (Variable("inventory_1", "integer", 0, None), Variable("inventory_2", "integer", 0, None))

    @property
    def decision_variables(self):
        return (Variable("q1", "integer", 0, self.parameters.capacity), Variable("q2", "integer", 0, self.parameters.capacity))

    def _period_state(self, period, state):
        integer(period, "period")
        if period >= self.horizon:
            raise ValueError("A decision period must be smaller than the horizon.")
        return vector(state, 2, "inventory state", 0)

    def is_feasible_action(self, period, state, action):
        try:
            self._period_state(period, state)
            q = vector(action, 2, "order action", 0)
            return sum(q) <= self.parameters.capacity
        except ValueError:
            return False

    def feasible_actions(self, period, state):
        self._period_state(period, state)
        for q1 in range(self.parameters.capacity + 1):
            for q2 in range(self.parameters.capacity - q1 + 1):
                yield (q1, q2)

    def outcomes(self, period, state, action):
        if not self.is_feasible_action(period, state, action):
            raise ValueError("Infeasible shared-capacity order action.")
        for (d1, p1), (d2, p2) in product(self.demand[0].pmf, self.demand[1].pmf):
            probability = p1 * p2
            if probability == 0:
                raise ValueError("Joint probability underflow; support must not be silently dropped.")
            yield Outcome((d1, d2), probability)

    def transition(self, period, state, action, demand):
        if not self.is_feasible_action(period, state, action):
            raise ValueError("Infeasible shared-capacity order action.")
        d = vector(demand, 2, "demand", 0)
        return tuple(max(state[i] + action[i] - d[i], 0) for i in range(2))

    def stage_cost(self, period, state, action, demand):
        ending = self.transition(period, state, action, demand)
        p = self.parameters
        try:
            result = math.fsum(p.order_cost[i] * action[i] + p.holding_cost[i] * ending[i] + p.lost_sales_cost[i] * max(demand[i] - state[i] - action[i], 0) for i in range(2))
        except OverflowError:
            raise ValueError("Inventory cost overflow.") from None
        return number(result, "stage cost")

    def terminal_cost(self, state):
        state = vector(state, 2, "terminal state", 0)
        try:
            cost = math.fsum(self.parameters.terminal_inventory_cost[i] * state[i] for i in range(2))
        except OverflowError:
            raise ValueError("Terminal inventory cost overflow.") from None
        return number(cost, "terminal cost")

    def configuration(self):
        return {**{key: list(value) if isinstance(value, tuple) else value for key, value in asdict(self.parameters).items()}, "demand": [law.to_spec() for law in self.demand]}

    def describe(self):
        return {"model_id": MODEL_ID, "model_version": MODEL_VERSION, "parameters": self.configuration(),
                "state_variables": [asdict(v) for v in self.state_variables], "decision_variables": [asdict(v) for v in self.decision_variables],
                "assumptions": {"objective": "min_expected_total_cost", "shortage_handling": "lost_sales", "timing": "order_then_demand_then_holding_and_shortage_cost",
                                "lead_time": 0, "independent_products": True, "independent_periods": True, "stationary_demand": True,
                                "discount_factor": 1.0, "shared_order_constraint": "q1 + q2 <= capacity", "storage_capacity": "unbounded; exact finite-horizon reachable states",
                                "probability_roundoff_normalization_tolerance": 1e-12},
                "demand_distribution": {"independent_products": True, "independent_periods": True, "products": [law.to_dict() for law in self.demand]}}


def create_inventory(spec):
    required = {"capacity", "horizon", "initial_inventory", "order_cost", "holding_cost", "lost_sales_cost", "demand"}
    if not isinstance(spec, dict) or not required.issubset(spec) or set(spec) - (required | {"terminal_inventory_cost"}):
        raise ValueError("Provide the explicit two-product inventory configuration; unknown/missing fields are not accepted.")
    demands = spec["demand"]
    if not isinstance(demands, (list, tuple)) or len(demands) != 2:
        raise ValueError("Specify one finite demand distribution per product.")
    parameters = InventoryParameters(**{key: value for key, value in spec.items() if key != "demand"})
    return TwoProductInventory(parameters, tuple(FiniteDemand.from_spec(value) for value in demands))
