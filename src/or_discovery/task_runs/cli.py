"""Independent JSON CLI for managed task boundaries and observability."""
import argparse
import json
from pathlib import Path
import sys

from .models import LedgerError,safe_path,safe_json,canonical_hash
from .ledger import TaskLedger
from .steps import TaskRunner
from .recovery import Recovery
from .report import TaskReporter,verify_report
from ..conjectures import validation as v


def parser():
    p=argparse.ArgumentParser(prog='python -m or_discovery.task_runs',description='Task events, immutable artifacts, human handoff and safe recovery; no external agents or model APIs.')
    p.add_argument('--ledger',default='.or-discovery/task-runs.sqlite3');p.add_argument('--json',action='store_true',help='All commands already return JSON.')
    commands=p.add_subparsers(dest='command',required=True)
    for name in ('init','create','list','show','timeline','steps','artifacts','run','skip','human','finish','report','verify','resume','health'):
        cmd=commands.add_parser(name);cmd.add_argument('--json',action='store_true')
        if name not in {'init','health'}:cmd.add_argument('--project-id',required=name!='list')
        if name not in {'init','create','list','health'}:cmd.add_argument('--task-id',required=True)
        if name=='create':
            cmd.add_argument('--title',required=True);cmd.add_argument('--question',required=True);cmd.add_argument('--task-type',default='research')
            cmd.add_argument('--profile',required=True);cmd.add_argument('--source-root',action='append',required=True)
            cmd.add_argument('--output-root',required=True);cmd.add_argument('--fixture-only',action='store_true');cmd.add_argument('--key',required=True)
        elif name=='list':cmd.add_argument('--limit',type=int,default=100)
        elif name=='run':
            cmd.add_argument('--step',required=True);cmd.add_argument('--params',required=True);cmd.add_argument('--key',required=True)
            cmd.add_argument('--retry-of');cmd.add_argument('--retry-reason');cmd.add_argument('--retry-policy',choices=['inspect_before_retry','manual_only'])
        elif name=='skip':
            cmd.add_argument('--step',required=True);cmd.add_argument('--reason',required=True);cmd.add_argument('--key',required=True)
        elif name=='human':
            cmd.add_argument('--action',required=True);cmd.add_argument('--object-ref',required=True);cmd.add_argument('--object-hash')
            cmd.add_argument('--actor',required=True);cmd.add_argument('--result',required=True);cmd.add_argument('--notes',default='Local identity declaration only; not mathematical approval.')
            cmd.add_argument('--key',required=True)
        elif name=='finish':
            cmd.add_argument('--outcome',choices=['auto','failed','cancelled'],default='auto');cmd.add_argument('--issue',action='append',default=[]);cmd.add_argument('--key',required=True)
        elif name=='report':cmd.add_argument('--output-root')
        elif name=='verify':cmd.add_argument('--report')
        elif name=='resume':cmd.add_argument('--apply',action='store_true')
        elif name=='health':
            cmd.add_argument('--project-id');cmd.add_argument('--registry');cmd.add_argument('--conjecture-id');cmd.add_argument('--version',type=int,default=1)
            cmd.add_argument('--search-run');cmd.add_argument('--lean-environment');cmd.add_argument('--handoff-root');cmd.add_argument('--filesystem-root',default='.')
    return p


def input_json(path):
    path=safe_path(path)
    from ..conjectures.paths import SourcePolicy
    data=v.strict_json_loads(SourcePolicy([str(path)],[str(path)],None,max_file_bytes=2*1024*1024).read(str(path)))
    safe_json(data);return data


def main(argv=None):
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8')
    args=parser().parse_args(argv)
    try:
        code=0
        if args.command=='init':
            ledger=TaskLedger.initialize(args.ledger);result={'schema_version':1,'status':'initialized','ledger_path':str(ledger.path)}
        elif args.command=='health':
            from .health import check_health
            result=check_health(ledger_path=args.ledger,filesystem_root=args.filesystem_root,registry_path=args.registry,
                project_id=args.project_id,conjecture_id=args.conjecture_id,version=args.version,search_run=args.search_run,
                lean_environment=args.lean_environment,handoff_root=args.handoff_root)
        else:
            ledger=TaskLedger(args.ledger)
            if args.command=='create':
                result=ledger.create_task(project_id=args.project_id,task_type=args.task_type,task_title=args.title,research_question=args.question,
                    workflow_profile=input_json(args.profile),source_roots=args.source_root,output_root=args.output_root,config={},
                    fixture_only=args.fixture_only,idempotency_key=args.key)
            elif args.command=='list':result=ledger.list(project_id=args.project_id,limit=args.limit)
            else:
                project,tid=args.project_id,args.task_id
                if args.command=='show':result={'task':ledger.get(project,tid),'current_verification':ledger.verify(project,tid)}
                elif args.command=='timeline':result=ledger.events(project,tid)
                elif args.command=='steps':result=ledger.steps(project,tid)
                elif args.command=='artifacts':result=ledger.artifacts(project,tid)
                elif args.command=='run':
                    result=TaskRunner(ledger).run(project,tid,args.step,parameters=input_json(args.params),idempotency_key=args.key,
                        parent_attempt_ref=args.retry_of,retry_reason=args.retry_reason,retry_policy=args.retry_policy)
                    if result['step']['status'] in {'failed','blocked'}:code=3
                elif args.command=='skip':result=ledger.skip_step(project,tid,args.step,reason=args.reason,idempotency_key=args.key)
                elif args.command=='human':
                    digest=args.object_hash
                    if digest is None:
                        state=ledger.replay(project,tid);target=state['steps'].get(args.object_ref) or state['artifacts'].get(args.object_ref)
                        if target is not None:digest=canonical_hash(target)
                        else:
                            target=next((r for r in state['task']['source_observations'] if r['digest']==args.object_ref),None)
                            if target is None:raise LedgerError('human_object_not_found')
                            digest=target['digest']
                    result=ledger.human_action(project,tid,action=args.action,object_ref=args.object_ref,object_hash=digest,
                        actor=args.actor,result=args.result,notes=args.notes,idempotency_key=args.key)
                elif args.command=='finish':result=TaskReporter(ledger).finalize(project,tid,outcome=args.outcome,issues=args.issue,idempotency_key=args.key)
                elif args.command=='report':
                    result=TaskReporter(ledger).export_view(project,tid,args.output_root) if args.output_root else {'task_run_id':tid,'reports':ledger.get(project,tid)['report_refs']}
                elif args.command=='verify':
                    result=verify_report(ledger,project,tid,args.report) if args.report else ledger.verify(project,tid)
                    if not result['valid']:code=2
                else:result=Recovery(ledger).resume(project,tid,apply=args.apply)
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False));return code
    except (ValueError,OSError,KeyError,TypeError,UnicodeError,__import__('sqlite3').Error):
        print(json.dumps({'status':'invalid_or_blocked','error_code':'task_input_or_integrity_validation_failed',
            'formal_verification':False},ensure_ascii=False));return 2
