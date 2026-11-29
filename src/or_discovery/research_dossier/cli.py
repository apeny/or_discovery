"""Independent dossier CLI. Verification checks materials, never proves a theorem."""
import argparse
import json
import sys

from .service import ResearchDossierService


def parser():
    root=argparse.ArgumentParser(prog='python -m or_discovery.research_dossier',
        description='Human-readable research material and manual proof handoff. No model or external agent invocation.')
    commands=root.add_subparsers(dest='command',required=True)
    for name in ('inspect','export'):
        command=commands.add_parser(name)
        source=command.add_mutually_exclusive_group(required=True)
        source.add_argument('--package'); source.add_argument('--registry'); source.add_argument('--test-snapshot')
        command.add_argument('--project-id'); command.add_argument('--conjecture-id'); command.add_argument('--version',type=int)
        command.add_argument('--search-run'); command.add_argument('--allow-test-fixture',action='store_true')
        command.add_argument('--graph-db'); command.add_argument('--related',action='append',default=[],metavar='SNAPSHOT_UUID:NODE_UUID')
        if name=='export': command.add_argument('--output-root',required=True)
    verify=commands.add_parser('verify'); verify.add_argument('--dossier',required=True)
    verify.add_argument('--allow-test-fixture',action='store_true'); verify.add_argument('--snapshot-only',action='store_true')
    return root


def main(argv=None):
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'): stream.reconfigure(encoding='utf-8')
    args=parser().parse_args(argv); service=ResearchDossierService()
    try:
        if args.command=='verify': result=service.verify(args.dossier,allow_test_fixture=args.allow_test_fixture,check_current_sources=not args.snapshot_only)
        else:
            if args.package:
                if any(x is not None for x in (args.project_id,args.conjecture_id,args.version,args.search_run)): raise ValueError('package_identity_is_bound_not_overridden')
                source={'kind':'proof_package','path':args.package}
            else:
                if not all((args.project_id,args.conjecture_id,args.version)): raise ValueError('explicit_project_candidate_version_required')
                source={'kind':'registry' if args.registry else 'test_snapshot','path':args.registry or args.test_snapshot,
                    'project_id':args.project_id,'conjecture_id':args.conjecture_id,'version':args.version,'search_run':args.search_run}
            refs=[]
            for value in args.related:
                fields=value.split(':')
                if len(fields)!=2: raise ValueError('related_reference_format_invalid')
                refs.append({'snapshot_id':fields[0],'node_id':fields[1]})
            options={'allow_test_fixture':args.allow_test_fixture,'graph_db':args.graph_db,'graph_references':refs}
            result=service.export(source,args.output_root,**options) if args.command=='export' else service.inspect(source,**options)
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)); return 0
    except (ValueError,OSError,KeyError,TypeError,UnicodeError):
        print(json.dumps({'status':'invalid_or_stale','error':'dossier_input_source_or_output_validation_failed',
            'formal_verification':False})); return 2
