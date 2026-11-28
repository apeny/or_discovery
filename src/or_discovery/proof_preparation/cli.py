"""Independent CLI; frozen root and conjecture CLIs remain unchanged."""
import argparse
import json
from pathlib import Path
import sys

from ..storage import write_json_new
from ..conjectures.paths import SourcePolicy
from .models import read,PreparationError
from .registry import SnapshotRegistry,ExistingRegistry
from .readiness import ProofReadinessValidator
from .service import ProofPreparationService
from .packages import export_package
from .backends import DanusAdapter,ArchonAdapter,FakeProofBackend
from .environment import LeanEnvironment
from .verification import ProofVerifier
from .attestation import show_attestation


def parser():
    p=argparse.ArgumentParser(prog='python -m or_discovery.proof_preparation',description='Read-only preparation and independent Lean verification; never approves a research conjecture.')
    commands=p.add_subparsers(dest='command',required=True)
    for name in ('inspect','prepare'):
        s=commands.add_parser(name); s.add_argument('--project-id',required=True); s.add_argument('--conjecture-id',required=True); s.add_argument('--version',required=True,type=int)
        group=s.add_mutually_exclusive_group(required=True); group.add_argument('--registry'); group.add_argument('--test-snapshot')
        s.add_argument('--allow-test-fixture',action='store_true'); s.add_argument('--search-run'); s.add_argument('--output-root',required=name=='prepare')
    s=commands.add_parser('export-lean'); s.add_argument('--obligation',required=True); s.add_argument('--output-root',required=True)
    s=commands.add_parser('handoff'); s.add_argument('--package',required=True); s.add_argument('--backend',choices=['danus','archon','fake'],required=True)
    s.add_argument('--dry-run',action='store_true',default=True); s.add_argument('--output-root',required=True); s.add_argument('--audit'); s.add_argument('--allow-test-fixture',action='store_true')
    s=commands.add_parser('verify'); s.add_argument('--package',required=True); s.add_argument('--proof',required=True); s.add_argument('--environment',required=True); s.add_argument('--output-root',required=True); s.add_argument('--timeout',type=float,default=30)
    s=commands.add_parser('attestation'); sub=s.add_subparsers(dest='attestation_command',required=True); show=sub.add_parser('show'); show.add_argument('--file',required=True)
    return p


def main(argv=None):
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'): stream.reconfigure(encoding='utf-8')
    args=parser().parse_args(argv)
    try:
        if args.command in ('inspect','prepare'):
            registry=SnapshotRegistry(args.test_snapshot,allow_test_fixture=args.allow_test_fixture) if args.test_snapshot else ExistingRegistry(args.registry,search_run=args.search_run)
            if args.command=='inspect':
                result=ProofReadinessValidator(registry).inspect(args.project_id,args.conjecture_id,args.version)
                if args.output_root:
                    policy=SourcePolicy([str(registry.path)],[str(registry.path)],args.output_root)
                    root=policy.output(Path(args.output_root).absolute()); root.mkdir(parents=True,exist_ok=False); write_json_new(root/'readiness.json',result)
            else: result=ProofPreparationService(registry).prepare(args.project_id,args.conjecture_id,args.version,args.output_root)
        elif args.command=='export-lean': result=export_package(read(args.obligation),args.output_root); result={k:x for k,x in result.items() if k not in {'obligation','translation'}}
        elif args.command=='handoff':
            if args.backend=='fake' and not args.allow_test_fixture: raise PreparationError('fake_backend_requires_explicit_test_acknowledgement','blocked')
            backend=FakeProofBackend(args.output_root) if args.backend=='fake' else (DanusAdapter if args.backend=='danus' else ArchonAdapter)(args.audit)
            request=backend.prepare_request(args.package); submission=backend.submit(request); result={'request':request,'result':backend.collect_result(submission)}
            if args.backend!='fake':
                policy=SourcePolicy([args.package],[args.package],args.output_root)
                root=policy.output(Path(args.output_root).absolute()); root.mkdir(parents=True,exist_ok=False); write_json_new(root/'handoff.json',result)
        elif args.command=='verify': result=ProofVerifier(LeanEnvironment(args.environment)).verify(args.package,args.proof,args.output_root,timeout=args.timeout)
        else: result=show_attestation(args.file)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        if args.command in ('inspect','prepare'):
            return 0 if result.get('status',result.get('payload',{}).get('status'))=='ready_for_preparation' else 3
        if args.command=='handoff' and result['result'].get('backend_status')=='unsupported': return 4
        if args.command=='verify' and not result['kernel_checked']: return 5
        return 0
    except (ValueError,KeyError,TypeError,OSError) as exc:
        print(json.dumps({'status':getattr(exc,'status','error'),'error':getattr(exc,'code',type(exc).__name__)},ensure_ascii=False)); return 2
