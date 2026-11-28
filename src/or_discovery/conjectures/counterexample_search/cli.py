"""Thin, offline, independent Phase 4A entry point."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

from .. import validation as v
from ..paths import SourcePolicy
from .models import validate_search_record
from .search import CounterexampleSearchService
from .storage import verify_run


def main(argv=None):
    parser=argparse.ArgumentParser(prog='python -m or_discovery.conjectures.search',
        description='Bounded numerical counterexample search. Does not prove or change conjectures.')
    sub=parser.add_subparsers(dest='command',required=True)
    run=sub.add_parser('run',help='Search an explicit finite domain and independently recompute witnesses')
    for key in ('candidate','bundle','search-spec','output-root'): run.add_argument('--'+key,type=Path,required=True)
    verify=sub.add_parser('verify',help='Verify saved artifact integrity; no new optimization solve')
    verify.add_argument('--run',type=Path,required=True)
    show=sub.add_parser('show',help='Show a complete run, witness or audit including verification details')
    choice=show.add_mutually_exclusive_group(required=True)
    for name in ('run','witness','audit'): choice.add_argument('--'+name,type=Path)
    args=parser.parse_args(argv)
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'): stream.reconfigure(encoding='utf-8')
    try:
        code=0
        if args.command=='run':
            result=CounterexampleSearchService().search(candidate=args.candidate,evidence_bundle=args.bundle,
                search_spec=args.search_spec,output_root=args.output_root)
            record=result['run']; p=record['payload']
            result={'record_id':record['record_id'],'search_status':record['search_status'],'run_path':result['run_path'],
                'witnesses_found':p['witnesses_found'],'witnesses_validated':p['witnesses_validated'],
                'historical_rechecks':p['historical_rechecks'],'complete':p['complete'],
                'witnesses':p['witness_refs'],'errors':p['errors'],'formal_verification':False}
            code=0 if record['search_status'] in {'witness_validated','counterexample_found','no_counterexample_in_tested_domain'} else 2
        elif args.command=='verify':
            result=verify_run(args.run); code=0 if result['valid'] else 2
        else:
            path=(args.run or args.witness or args.audit).absolute()
            policy=SourcePolicy([str(path.parent)],[str(path.parent)],None)
            result=v.strict_json_loads(policy.read(path)); validate_search_record(result)
            expected='counterexample_search_run' if args.run else 'counterexample_witness' if args.witness else 'counterexample_search_audit'
            if result['record_type']!=expected: raise ValueError('Wrong search record type.')
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)); return code
    except (ValueError,OSError,KeyError,TypeError,sqlite3.Error):
        print('error: invalid/stale search input, unsupported source path, or immutable output collision; no existing record was changed.',file=sys.stderr)
        return 2
