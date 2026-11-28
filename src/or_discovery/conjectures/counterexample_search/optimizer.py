"""Trusted existing optimizer in a timeout-bounded isolated Python worker."""
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys

from ...experiments.models import ExperimentRecord
from ...optimization.base import model_hash
from ...optimization.inventory import create_inventory
from ...optimization.dp import SolverConfig
from ...storage import write_json_new
from .. import validation as v
from ..ast import VALUE_KEY, EPSILON_KEY, STRICT_KEY
from .evaluator import InfeasiblePoint, UnsupportedExpression
from .models import SearchIssue


@dataclass
class SolvedModel:
    record:ExperimentRecord
    path:Path
    action_analysis:dict|None
    optimizer_kind:str
    expected_model_hash_override:str|None=None

    @property
    def model_hash(self): return self.expected_model_hash_override or self.record.model_hash


class DPOptimizer:
    kind='existing_ExperimentEngine_isolated_worker'

    def solve(self,configuration,*,output_root,solver_config,project_snapshot,random_seed,timeout_seconds,need_actions):
        root=Path(output_root); root.mkdir(parents=True,exist_ok=False)
        job=root/'job.json'; response=root/'response.json'
        write_json_new(job,{'configuration':configuration,'solver_config':solver_config.to_dict(),'project_snapshot':project_snapshot,
            'random_seed':random_seed,'need_actions':need_actions})
        try:
            result=subprocess.run([sys.executable,'-m',__name__,'--job',str(job),'--response',str(response)],
                capture_output=True,text=True,encoding='utf-8',timeout=max(.001,timeout_seconds),
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except subprocess.TimeoutExpired: raise SearchIssue('solver_timeout','inconclusive') from None
        if result.returncode or not response.is_file(): raise SearchIssue('optimizer_worker_failed')
        data=v.strict_json_loads(response.read_bytes())
        if data['status']!='completed': raise SearchIssue(data['code'],data['search_status'])
        path=Path(data['experiment_path'])
        if not path.resolve().is_relative_to(root.resolve()): raise SearchIssue('optimizer_output_escaped')
        record=ExperimentRecord.from_dict(v.strict_json_loads(path.read_bytes()))
        analysis_path=Path(data['action_analysis_path']) if data['action_analysis_path'] else None
        if analysis_path and not analysis_path.resolve().is_relative_to(root.resolve()): raise SearchIssue('action_analysis_output_escaped')
        analysis=v.strict_json_loads(analysis_path.read_bytes()) if analysis_path else None
        return SolvedModel(record,path,analysis,self.kind)


class OptimizationFunctions:
    def __init__(self,ast,solved,period_scope):
        self.symbols={s['symbol_id']:s for s in ast['symbols'] if s['kind']=='function'}
        self.solved=solved; self.period_scope=set(period_scope)
        self.values={(row['period'],tuple(row['state'])):row['value'] for row in solved.record.objective_values['value_function']}
        rows=solved.action_analysis['rows'] if solved.action_analysis else []
        self.actions={(row['period'],tuple(row['state'])):row for row in rows}

    def call(self,name,args):
        symbol=self.symbols[name]; key=symbol['semantic_key']; period=args[0]; state=tuple(args[1])
        if type(period) is not int or period not in self.period_scope or (period,state) not in self.values:
            raise InfeasiblePoint('unreachable_state_or_unselected_period')
        if key==VALUE_KEY: return self.values[(period,state)]
        if key not in {EPSILON_KEY,STRICT_KEY}: raise UnsupportedExpression('function_has_no_optimization_semantics')
        if period==self.solved.record.horizon: raise InfeasiblePoint('terminal_period_has_no_order_action')
        row=self.actions.get((period,state))
        if row is None: raise UnsupportedExpression('full_optimal_action_analysis_unavailable')
        if key==EPSILON_KEY and args[2]!=row['precision']['absolute_tolerance']: raise InfeasiblePoint('epsilon_differs_from_full_action_analysis')
        return tuple(tuple(a) for a in row['optimal_actions' if key==EPSILON_KEY else 'strict_optimal_actions'])

    def metadata(self,name,args):
        period=args[0]; state=tuple(args[1]); row=self.actions.get((period,state))
        return {'model_hash':self.solved.model_hash,'experiment_id':self.solved.record.experiment_id,
            'optimizer_kind':self.solved.optimizer_kind,'period_role':'terminal' if period==self.solved.record.horizon else 'decision',
            'state':list(state),'action_set_semantics':self.symbols[name]['semantic_key'],
            'strict_optimal_count':len(row['strict_optimal_actions']) if row else None,
            'epsilon_optimal_count':len(row['optimal_actions']) if row else None}


def _worker(job_path,response_path):
    from ...experiments.engine import ExperimentEngine
    from ...experiments.storage import ExperimentStore
    from ...models import ResearchProject
    from ...discovery.data import PropertyDataExtractor
    from ...discovery.actions import OptimalActionSetAnalyzer
    from ...optimization.dp import SolverLimitExceeded
    job_path=Path(job_path); response_path=Path(response_path); root=job_path.parent
    job=v.strict_json_loads(job_path.read_bytes())
    try:
        cfg=SolverConfig.from_dict(job['solver_config'])
        project=ResearchProject.from_dict(job['project_snapshot'])
        store=ExperimentStore(root/'experiment')
        record=ExperimentEngine(store).run(job['configuration'],solver_config=cfg,project=project,random_seed=job['random_seed'])
        path=store.path(record.experiment_id); analysis_path=None
        if job['need_actions']:
            data=PropertyDataExtractor(max_evaluations=cfg.max_transition_evaluations).from_file(path)
            analysis=OptimalActionSetAnalyzer(tolerance=job['need_actions']['epsilon'],max_evaluations=cfg.max_transition_evaluations).analyze(data)
            analysis_path=root/'action-analysis.json'; write_json_new(analysis_path,analysis.to_dict())
        result={'status':'completed','experiment_path':str(path),'action_analysis_path':str(analysis_path) if analysis_path else None}
    except SolverLimitExceeded:
        result={'status':'failed','code':'optimizer_work_limit','search_status':'inconclusive'}
    except ValueError as exc:
        resource_limit=str(exc) in {'Q-value work limit exceeded; no partial optimal-action result returned.',
            'Reachability audit limit exceeded; no partial property data returned.'}
        result={'status':'failed','code':'optimizer_work_limit' if resource_limit else 'optimizer_model_or_analysis_failed',
            'search_status':'inconclusive' if resource_limit else 'failed'}
    except (TypeError,KeyError,OSError):
        result={'status':'failed','code':'optimizer_model_or_analysis_failed','search_status':'failed'}
    write_json_new(response_path,result)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument('--job',required=True); parser.add_argument('--response',required=True)
    args=parser.parse_args(); _worker(args.job,args.response)

