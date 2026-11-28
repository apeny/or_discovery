from dataclasses import replace
import unittest

from or_discovery.optimization.base import Outcome, Variable
from or_discovery.optimization.dp import FiniteHorizonDP, SolverConfig, SolverLimitExceeded
from or_discovery.optimization.inventory import create_inventory
from tests.optimization_helpers import inventory_spec


class OptimizationDPTests(unittest.TestCase):
    def test_one_period_instance_matches_hand_calculation(self):
        model = create_inventory(inventory_spec(horizon=1, order_cost=[1, 2], holding_cost=[0.5, 0.25], lost_sales_cost=[5, 4], demand=[{"family": "deterministic", "value": 1}] * 2))
        solved = FiniteHorizonDP().solve(model)
        self.assertEqual(solved.initial_value, 5)
        self.assertEqual(solved.policy[0][(0, 0)], (1, 0))

    def test_two_period_stochastic_bellman_recursion_matches_hand_values(self):
        solved = FiniteHorizonDP().solve(create_inventory(inventory_spec()))
        self.assertAlmostEqual(solved.values[1][(0, 0)], 1.6)
        self.assertAlmostEqual(solved.values[1][(1, 0)], 1.1)
        self.assertAlmostEqual(solved.values[1][(0, 1)], 1.1)
        self.assertAlmostEqual(solved.initial_value, 2.95)
        self.assertEqual(solved.policy[0][(0, 0)], (1, 0))
        self.assertEqual(solved.policy[1][(1, 0)], (0, 1))

    def test_values_match_independent_small_brute_force_recursion(self):
        model = create_inventory(inventory_spec(horizon=3))

        def oracle(period, state):
            if period == 3:
                return 0
            alternatives = []
            for q in ((0, 0), (0, 1), (1, 0)):
                value = 0
                for d in ((0, 0), (0, 1), (1, 0), (1, 1)):
                    next_state = tuple(max(state[i] + q[i] - d[i], 0) for i in range(2))
                    lost = tuple(max(d[i] - state[i] - q[i], 0) for i in range(2))
                    cost = 0.1 * sum(q) + sum(next_state) + 4 * lost[0] + 2 * lost[1]
                    value += 0.25 * (cost + oracle(period + 1, next_state))
                alternatives.append(value)
            return min(alternatives)

        self.assertAlmostEqual(FiniteHorizonDP().solve(model).initial_value, oracle(0, (0, 0)))

    def test_terminal_boundary_and_zero_capacity(self):
        model = create_inventory(inventory_spec(capacity=0, horizon=2, initial_inventory=[1, 0], holding_cost=[0, 0], terminal_inventory_cost=[3, 0], demand=[{"family": "deterministic", "value": 0}] * 2))
        solved = FiniteHorizonDP().solve(model)
        self.assertEqual(solved.initial_value, 3)
        self.assertEqual(solved.values[2][(1, 0)], 3)
        self.assertNotIn(2, solved.policy)

    def test_exact_reachable_state_layers_are_closed_under_all_actions(self):
        model = create_inventory(inventory_spec(horizon=3))
        solved = FiniteHorizonDP().solve(model)
        self.assertEqual(set(solved.values[0]), {(0, 0)})
        for period in range(model.horizon):
            for state in solved.values[period]:
                self.assertTrue(model.is_feasible_action(period, state, solved.policy[period][state]))
                for action in model.feasible_actions(period, state):
                    for outcome in model.outcomes(period, state, action):
                        self.assertIn(model.transition(period, state, action, outcome.demand), solved.values[period + 1])

    def test_deterministic_lexicographic_ties_do_not_use_a_tolerance_to_worsen_cost(self):
        model = create_inventory(inventory_spec(horizon=1, order_cost=[0, 0], holding_cost=[0, 0], lost_sales_cost=[1, 1], demand=[{"family": "deterministic", "value": 1}] * 2))
        solved = FiniteHorizonDP(SolverConfig(numerical_tolerance=0.01)).solve(model)
        self.assertEqual(solved.policy[0][(0, 0)], (0, 1))
        near = create_inventory(inventory_spec(horizon=1, order_cost=[0, 0.0001], holding_cost=[0, 0], lost_sales_cost=[1, 1], demand=[{"family": "deterministic", "value": 1}] * 2))
        self.assertEqual(FiniteHorizonDP(SolverConfig(numerical_tolerance=0.01)).solve(near).policy[0][(0, 0)], (1, 0))

    def test_solver_is_not_hardwired_to_two_product_inventory(self):
        class OneDimensionModel:
            horizon = 2
            initial_state = (2,)
            state_variables = (Variable("x", "integer", 0, None),)
            decision_variables = (Variable("u", "integer", 0, 0),)

            def feasible_actions(self, period, state): return [(0,)]
            def outcomes(self, period, state, action): return [Outcome((0,), 1.0)]
            def transition(self, period, state, action, demand): return (max(state[0] - 1, 0),)
            def stage_cost(self, period, state, action, demand): return float(state[0])
            def terminal_cost(self, state): return 0.0

        self.assertEqual(FiniteHorizonDP().solve(OneDimensionModel()).initial_value, 3)

    def test_resource_limits_fail_explicitly_without_truncating_a_solution(self):
        for changes in ({"max_actions_per_state": 2}, {"max_states_per_period": 1}, {"max_transition_evaluations": 1}, {"max_outcomes_per_action": 2}, {"max_horizon": 1}):
            with self.subTest(changes=changes), self.assertRaises(SolverLimitExceeded):
                FiniteHorizonDP(SolverConfig(**changes)).solve(create_inventory(inventory_spec()))

    def test_invalid_solver_config_is_rejected(self):
        for changes in ({"numerical_tolerance": -1}, {"numerical_tolerance": float("nan")}, {"max_states_per_period": True}, {"max_transition_evaluations": 0}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                SolverConfig(**changes)
