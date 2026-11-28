import unittest

from or_discovery.optimization.base import model_hash
from or_discovery.optimization.distributions import FiniteDemand
from or_discovery.optimization.inventory import InventoryParameters, TwoProductInventory, create_inventory
from tests.optimization_helpers import inventory_spec


class OptimizationModelTests(unittest.TestCase):
    def test_shared_capacity_and_nonnegative_integer_feasible_domain(self):
        model = create_inventory(inventory_spec(capacity=2))
        actions = list(model.feasible_actions(0, (0, 0)))
        self.assertEqual(actions, [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (2, 0)])
        self.assertTrue(model.is_feasible_action(0, (0, 0), (1, 1)))
        for action in ((2, 1), (-1, 1), (0.5, 0), (True, 0), (0,)):
            self.assertFalse(model.is_feasible_action(0, (0, 0), action))

    def test_zero_order_capacity_is_valid(self):
        model = create_inventory(inventory_spec(capacity=0))
        self.assertEqual(list(model.feasible_actions(0, (0, 0))), [(0, 0)])

    def test_lost_sales_transition_has_no_hidden_inventory_truncation(self):
        model = create_inventory(inventory_spec(capacity=3, initial_inventory=[5, 2]))
        self.assertEqual(model.transition(0, (5, 2), (2, 1), (1, 4)), (6, 0))
        self.assertEqual(model.transition(0, (5, 2), (3, 0), (0, 0)), (8, 2))

    def test_cost_uses_order_end_inventory_and_lost_units(self):
        model = create_inventory(inventory_spec(capacity=2, order_cost=[2, 3], holding_cost=[1, 2], lost_sales_cost=[5, 7]))
        # available=(2,2), demand=(3,0), ending=(0,2), lost=(1,0).
        self.assertEqual(model.stage_cost(0, (1, 1), (1, 1), (3, 0)), 2 + 3 + 4 + 5)

    def test_terminal_cost_and_variable_descriptors(self):
        model = create_inventory(inventory_spec(terminal_inventory_cost=[2, 3]))
        self.assertEqual(model.terminal_cost((4, 1)), 11)
        self.assertEqual([variable.name for variable in model.state_variables], ["inventory_1", "inventory_2"])
        self.assertEqual([variable.name for variable in model.decision_variables], ["q1", "q2"])

    def test_invalid_inventory_parameters_are_rejected(self):
        for changes in ({"capacity": -1}, {"capacity": True}, {"horizon": 0}, {"initial_inventory": [-1, 0]}, {"order_cost": [float("inf"), 1]}, {"holding_cost": [-1, 1]}, {"lost_sales_cost": [1]}, {"surprise": 1}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                create_inventory(inventory_spec(**changes))

    def test_independent_joint_probabilities(self):
        model = create_inventory(inventory_spec(demand=[{"family": "categorical", "pmf": [[0, 0.25], [2, 0.75]]}, {"family": "categorical", "pmf": [[0, 0.4], [1, 0.6]]}]))
        probabilities = {outcome.demand: outcome.probability for outcome in model.outcomes(0, (0, 0), (0, 0))}
        self.assertAlmostEqual(sum(probabilities.values()), 1)
        self.assertAlmostEqual(probabilities[(2, 1)], 0.75 * 0.6)
        self.assertAlmostEqual(probabilities[(0, 0)], 0.25 * 0.4)

    def test_supported_distributions_are_finite_and_reproducible(self):
        cases = [({"family": "deterministic", "value": 3}, [(3, 1.0)]),
                 ({"family": "uniform", "low": 1, "high": 2}, [(1, 0.5), (2, 0.5)]),
                 ({"family": "binomial", "n": 2, "p": 0.5}, [(0, 0.25), (1, 0.5), (2, 0.25)])]
        for spec, expected in cases:
            with self.subTest(spec=spec):
                law = FiniteDemand.from_spec(spec)
                self.assertEqual(list(law.pmf), expected)
                self.assertEqual(FiniteDemand.from_spec(law.to_spec()).pmf, law.pmf)

    def test_bad_probability_mass_duplicate_values_and_nonfinite_laws_fail(self):
        for spec in ({"family": "categorical", "pmf": [[0, 0.3], [1, 0.3]]}, {"family": "categorical", "pmf": [[0, 0.5], [0, 0.5]]}, {"family": "categorical", "pmf": [[0, -0.1], [1, 1.1]]}, {"family": "binomial", "n": 1, "p": float("nan")}, {"family": "uniform", "low": 2, "high": 1}, {"family": "poisson", "rate": 2}):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                FiniteDemand.from_spec(spec)

    def test_hash_is_order_independent_and_tracks_model_parameters(self):
        spec = inventory_spec()
        self.assertEqual(model_hash(create_inventory(spec)), model_hash(create_inventory(dict(reversed(list(spec.items()))))))
        self.assertNotEqual(model_hash(create_inventory(spec)), model_hash(create_inventory(inventory_spec(capacity=2))))
        self.assertNotEqual(model_hash(create_inventory(spec)), model_hash(create_inventory(inventory_spec(demand=[{"family": "deterministic", "value": 0}] * 2))))

    def test_configuration_is_detached_from_mutable_inputs(self):
        spec = inventory_spec()
        model = create_inventory(spec)
        before = model_hash(model)
        spec["order_cost"][0] = 900
        spec["demand"][0]["p"] = 0.9
        self.assertEqual(model_hash(model), before)

    def test_model_and_parameters_can_be_constructed_without_a_solver(self):
        params = InventoryParameters(capacity=1, horizon=1, initial_inventory=(0, 0), order_cost=(0, 0), holding_cost=(0, 0), lost_sales_cost=(1, 1))
        law = FiniteDemand.from_spec({"family": "deterministic", "value": 1})
        model = TwoProductInventory(params, (law, law))
        self.assertEqual(model.describe()["assumptions"]["shortage_handling"], "lost_sales")

    def test_categorical_roundoff_normalization_is_idempotent(self):
        weights = [0.13747533272071438, 0.13026763541880035, 0.0904888135354541, 0.3059556460265888, 0.004382917893444373, 0.07101455603332221, 0.2604150983716757]
        law = FiniteDemand.from_spec({"family": "categorical", "pmf": [[i, p] for i, p in enumerate(weights)]})
        self.assertEqual(FiniteDemand.from_spec(law.to_spec()).to_dict(), law.to_dict())
        model = create_inventory(inventory_spec(demand=[law.to_spec(), {"family": "deterministic", "value": 0}]))
        self.assertEqual(model_hash(create_inventory(model.configuration())), model_hash(model))

    def test_terminal_cost_overflow_is_an_explicit_validation_error(self):
        model = create_inventory(inventory_spec(terminal_inventory_cost=[1e308, 1e308]))
        with self.assertRaises(ValueError):
            model.terminal_cost((1, 1))
