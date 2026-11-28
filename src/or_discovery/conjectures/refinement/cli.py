"""Independent bounded refinement CLI. Default offline Mock, no paid transport."""
import argparse
import json
from pathlib import Path
import sys

from .workflow import ConjectureRefinementService
from .analysis import CounterexampleAnalyzer, verify_search
from .registry import RefinementRegistry
from .models import version_ref


def main(argv=None):
    parser=argparse.ArgumentParser(prog='python -m or_discovery.conjectures.refine',
        description='Evidence-grounded finite conjecture revisions with offline Mock and numerical regression; never a theorem.')
    sub=parser.add_subparsers(dest='command',required=True)
    run=sub.add_parser('run'); run.add_argument('--search-run',type=Path,required=True)
    run.add_argument('--registry-root',type=Path,required=True); run.add_argument('--output-root',type=Path,required=True)
    run.add_argument('--max-iterations',type=int,default=1); run.add_argument('--max-total-chars',type=int,default=200000)
    run.add_argument('--max-evaluations',type=int); run.add_argument('--max-solver-runs',type=int); run.add_argument('--timeout-seconds',type=float)
    analyze=sub.add_parser('analyze'); analyze.add_argument('--search-run',type=Path,required=True)
    show=sub.add_parser('show'); show.add_argument('--registry-root',type=Path,required=True)
    show.add_argument('--project-id',required=True); show.add_argument('--conjecture-id',required=True); show.add_argument('--version',type=int)
    verify=sub.add_parser('verify'); verify.add_argument('--run',type=Path,required=True)
    args=parser.parse_args(argv)
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'): stream.reconfigure(encoding='utf-8')
    try:
        code=0
        if args.command=='run':
            budget={key:getattr(args,key) for key in ('max_evaluations','max_solver_runs','timeout_seconds') if getattr(args,key) is not None}
            result=ConjectureRefinementService().refine(search_run=args.search_run,registry_root=args.registry_root,
                output_root=args.output_root,max_iterations=args.max_iterations,max_total_chars=args.max_total_chars,search_budget=budget)
            result={'status':result['status'],'project_id':result['report']['project_id'],
                'candidate':version_ref(result['candidate']) if result['candidate'] else None,
                'report_path':result['report_path'],'regression_run_path':result['regression']['run_path'] if result['regression'] else None,
                'iterations':result['iterations'],'formal_verification':False,'human_approvals_created':0}
            code=0 if result['status'] in {'completed','counterexample_retained'} else 2
        elif args.command=='analyze': result=CounterexampleAnalyzer().analyze(args.search_run)['analysis']
        elif args.command=='verify': result=verify_search(args.run); code=0 if result['valid'] else 2
        else:
            registry=RefinementRegistry(args.registry_root)
            result={'candidate':registry.get_candidate(args.project_id,args.conjecture_id,args.version),
                'history':registry.history(args.project_id,args.conjecture_id),'formal_verification':False}
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)); return code
    except (ValueError,TypeError,KeyError,OSError):
        print('error: invalid/stale refinement input, version conflict, or immutable output collision; no existing version was overwritten.',file=sys.stderr)
        return 2
