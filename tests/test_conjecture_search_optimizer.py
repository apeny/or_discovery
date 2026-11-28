"""Real tiny DP action sets and terminal/reachability boundaries."""
from unittest.mock import patch
import subprocess

from tests.helpers import FileTestCase
from tests.test_conjecture_search_service import inputs
from or_discovery.conjectures.ast import VALUE_KEY, EPSILON_KEY, STRICT_KEY
from or_discovery.conjectures.counterexample_search.optimizer import DPOptimizer, OptimizationFunctions
from or_discovery.conjectures.counterexample_search.evaluator import InfeasiblePoint
from or_discovery.conjectures.counterexample_search.models import SearchIssue
from or_discovery.optimization.dp import SolverConfig


class SearchOptimizerTests(FileTestCase):
    def test_all_strict_and_epsilon_optima_are_not_a_selected_policy(self):
        *_,record=inputs()
        config={'capacity':1,'horizon':1,'initial_inventory':[0,0],'order_cost':[5e-10,0],
            'holding_cost':[0,0],'lost_sales_cost':[0,0],
            'demand':[{'family':'deterministic','value':0}]*2,'terminal_inventory_cost':[0,0]}
        solved=DPOptimizer().solve(config,output_root=self.root/'solve',solver_config=SolverConfig(),
            project_snapshot=record['project_snapshot'],random_seed=None,timeout_seconds=20,need_actions={'epsilon':1e-9})
        ast={'symbols':[{'symbol_id':name,'kind':'function','semantic_key':key}
            for name,key in [('V',VALUE_KEY),('strict',STRICT_KEY),('eps',EPSILON_KEY)]]}
        provider=OptimizationFunctions(ast,solved,[0,1])
        self.assertEqual(set(provider.call('strict',[0,(0,0)])),{(0,0),(0,1)})
        self.assertEqual(set(provider.call('eps',[0,(0,0),1e-9])),{(0,0),(0,1),(1,0)})
        self.assertEqual(provider.call('V',[1,(0,1)]),0.)
        with self.assertRaises(InfeasiblePoint): provider.call('eps',[1,(0,1),1e-9])
        with self.assertRaises(InfeasiblePoint): provider.call('V',[1,(100,100)])
        with self.assertRaises(InfeasiblePoint): provider.call('eps',[0,(0,0),1e-6])
        self.assertEqual(provider.metadata('V',[1,(0,1)])['period_role'],'terminal')
        self.assertEqual(len(solved.record.optimal_policy[0]['action']),2)

    def test_worker_timeout_stops_bounded_solve(self):
        *_,record=inputs()
        with patch('or_discovery.conjectures.counterexample_search.optimizer.subprocess.run',
                   side_effect=subprocess.TimeoutExpired('TEST_ONLY',.01)):
            with self.assertRaises(SearchIssue) as caught:
                DPOptimizer().solve(record['configuration'],output_root=self.root/'timeout',solver_config=SolverConfig(),
                    project_snapshot=record['project_snapshot'],random_seed=None,timeout_seconds=.01,need_actions=None)
        self.assertEqual(caught.exception.status,'inconclusive')
