"""Pure Adapter boundary and an independent offline-only Phase 2 CLI."""
import json

from ..llm import OpenAICompatibleAdapter
from .mocks import ConjectureMockAdapter
from . import validation as v
from .generation_models import ASSUMPTION_CATEGORIES, safe_error


class ProposalError(ValueError):
    def __init__(self,code,stage='schema'):
        self.error=safe_error(code,stage,stage in {'provider','parse'} and code not in {'credential_like_output','response_size_limit'})
        super().__init__(code)


class ConjectureGenerator:
    """No filesystem, registry, experiment, Critic or counterexample capability."""
    def __init__(self,adapter=None): self.adapter=adapter if adapter is not None else ConjectureMockAdapter()

    def generate(self,messages):
        if isinstance(self.adapter,OpenAICompatibleAdapter):
            raise ValueError('Direct real-provider transport is disabled in this phase. Use an explicitly offline HTTP substitute for tests.')
        return self.adapter.complete(messages)

    @staticmethod
    def decode(content,max_candidates,visible_refs):
        try:
            envelope=v.strict_json_loads(content,max_bytes=1024*1024)
            v._obj(envelope,{'schema_version','record_type','proposals'},'ProposalEnvelope')
            v._literal(envelope['schema_version'],1,'proposal version'); v._literal(envelope['record_type'],'conjecture_proposal','proposal type')
            proposals=v._array(envelope['proposals'],'proposals',1,max_candidates)
            for p in proposals:
                v._obj(p,{'title','natural_language','formal_ast','assumption_ids','proposed_assumptions','supporting_evidence',
                    'contradicting_evidence','related_theorem_ref_ids','proposed_domain','rationale','unresolved_questions','uncertainties'},'Proposal')
                for key in ('title','natural_language','rationale'): v._text(p[key],key)
                v._literal(p['assumption_ids'],[],'unavailable preconfirmed assumptions')
                v._literal(p['related_theorem_ref_ids'],[],'unavailable graph references')
                v._literal(p['proposed_domain'],None,'no unverified domain extension in this phase')
                for key,limit in (('supporting_evidence',1000),('contradicting_evidence',10000)):
                    for rid in v._array(p[key],key,maximum=limit,unique=True):
                        v._refid(rid,key)
                        if rid not in visible_refs: raise ProposalError('reference_not_rendered','references')
                for item in v._array(p['proposed_assumptions'],'proposed assumptions',maximum=100):
                    v._obj(item,{'statement','formal_ast','category','source_ref_ids'},'ProposedAssumption')
                    v._text(item['statement'],'assumption statement'); v._enum(item['category'],ASSUMPTION_CATEGORIES,'assumption category')
                    for rid in v._array(item['source_ref_ids'],'assumption sources',maximum=32,unique=True):
                        if rid not in visible_refs: raise ProposalError('assumption_source_not_rendered','references')
                for key,minimum in (('unresolved_questions',0),('uncertainties',1)):
                    for text in v._array(p[key],key,minimum,100): v._text(text,key)
            return proposals
        except ProposalError: raise
        except (ValueError,TypeError,KeyError,UnicodeError,OverflowError): raise ProposalError('proposal_contract_invalid','parse') from None


def main(argv=None):
    import argparse
    from pathlib import Path
    import sys
    import sqlite3
    from .workflow import ConjectureWorkflow
    from .registry import ConjectureRegistry
    parser=argparse.ArgumentParser(prog='python -m or_discovery.conjectures.generation',description='Phase 2: structured offline Mock conjecture generation, never a proof.')
    sub=parser.add_subparsers(dest='command',required=True)
    run=sub.add_parser('run'); run.add_argument('--bundle',required=True,type=Path); run.add_argument('--pattern',required=True,type=Path,action='append')
    run.add_argument('--registry',required=True,type=Path); run.add_argument('--output-root',required=True,type=Path); run.add_argument('--question',required=True)
    run.add_argument('--max-total-chars',type=int,default=200000); run.add_argument('--max-source-chars',type=int,default=64000)
    run.add_argument('--max-attempts',type=int,default=1); run.add_argument('--max-candidates',type=int,default=1)
    for name in ('show','runs'):
        p=sub.add_parser(name); p.add_argument('--registry',required=True,type=Path); p.add_argument('--project-id',required=True)
        if name=='show': p.add_argument('--conjecture-id',required=True)
    args=parser.parse_args(argv)
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'): stream.reconfigure(encoding='utf-8')
    try:
        registry=ConjectureRegistry(args.registry,create=args.command=='run')
        if args.command=='run':
            result=ConjectureWorkflow(registry).generate(bundle_path=args.bundle,pattern_paths=args.pattern,research_question=args.question,
                output_root=args.output_root,max_total_chars=args.max_total_chars,max_source_chars=args.max_source_chars,
                max_attempts=args.max_attempts,max_candidates=args.max_candidates)
            code=0 if result['candidates'] else 2
        elif args.command=='show': result=registry.get_candidate(args.project_id,args.conjecture_id); code=0
        else: result=registry.list_runs(args.project_id); code=0
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)); return code
    except (ValueError,OSError,TypeError,KeyError,sqlite3.Error):
        print('error: Phase 2 request or immutable storage validation failed; no real API was called.',file=sys.stderr); return 2


if __name__=='__main__': raise SystemExit(main())

