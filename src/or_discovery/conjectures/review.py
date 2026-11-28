"""Phase 3 review commands: acceptance authorizes testing only, never proof."""
import argparse
from pathlib import Path
import json
import sqlite3
import sys
from uuid import uuid4

from ..agent_models import now
from ..storage import write_json_new
from . import validation as v
from .paths import _path, _no_links
from .generation_models import record_ref, secret_present
from .review_models import (ACKNOWLEDGEMENT, HumanReviewRecord, validate_ref, validate_reviewer, version_ref)
from .critic import ConjectureCritic, CriticContext, semantic_fingerprint, critic_source_hash
from .review_registry import ReviewRegistry

POLICY_VERSION='review-for-testing-v1'


def _paths(values): return [str(_path(path)) for path in values]


class ReviewService:
    def __init__(self,registry): self.registry=registry

    def _context(self,candidate,bundle_path,roots):
        project=candidate['project_id']
        patterns=[self.registry.get_record(project,ref) for ref in candidate['payload']['pattern_refs']]
        context=CriticContext.load(bundle_path,patterns,approved_source_roots=roots)
        if record_ref(context.bundle)!=candidate['payload']['bundle_ref']: raise ValueError('Different Bundle from the generated candidate.')
        assumptions=[self.registry.get_record(project,ref) for ref in candidate['payload']['assumptions']]
        return context,assumptions

    def critic(self,project_id,conjecture_id,*,bundle_path,approved_source_roots=(),expected_sequence,idempotency_key):
        v._integer(expected_sequence,'expected sequence',1,100000); v._text(idempotency_key,'idempotency key')
        candidate=self.registry.get_candidate(project_id,conjecture_id)
        command={'operation':'critic','project_id':project_id,'conjecture_id':conjecture_id,
            'candidate_hash':candidate['payload']['candidate_content_hash'],'expected_sequence':expected_sequence,
            'bundle_path':str(_path(bundle_path)),'approved_source_roots':_paths(approved_source_roots),
            'policy_version':POLICY_VERSION,'critic_source_hash':critic_source_hash()}
        if secret_present(command): raise ValueError('Credential-like command cannot be persisted.')
        digest=v.canonical_hash(command)
        replay=self.registry.command(project_id,idempotency_key,digest)
        if replay: return self.registry.command_result(project_id,conjecture_id,replay)
        if candidate['payload']['as_of_event_seq']!=expected_sequence: raise ValueError('Stale expected event sequence.')
        context,assumptions=self._context(candidate,bundle_path,approved_source_roots)
        result=ConjectureCritic().evaluate(candidate,context,assumptions=assumptions)
        entry=self.registry.store_critic(result['report'],result['quality'],expected_sequence=expected_sequence,
                                        key=idempotency_key,command_hash=digest)
        return self.registry.command_result(project_id,conjecture_id,entry)

    def decide(self,project_id,conjecture_id,*,critic_ref,expected_candidate_hash,expected_sequence,decision,reviewer,
               comments,requested_changes=(),acknowledgement=None,bundle_path,approved_source_roots=(),
               idempotency_key,scope='review_for_testing'):
        validate_ref(critic_ref,'conjecture_critic_report'); v._sha(expected_candidate_hash,'expected content hash')
        v._integer(expected_sequence,'expected sequence',1,100000); v._text(idempotency_key,'idempotency key')
        validate_reviewer(reviewer); v._text(comments,'comments'); v._literal(scope,'review_for_testing','scope')
        v._literal(acknowledgement,ACKNOWLEDGEMENT,'acknowledgement'); v._enum(decision,{'accept','reject','request_changes'},'decision')
        requested_changes=list(requested_changes)
        command={'operation':'human_review','project_id':project_id,'conjecture_id':conjecture_id,'critic_ref':critic_ref,
            'expected_candidate_hash':expected_candidate_hash,'expected_sequence':expected_sequence,'decision':decision,
            'reviewer':reviewer,'comments':comments,'requested_changes':requested_changes,'acknowledgement':acknowledgement,
            'scope':scope,'bundle_path':str(_path(bundle_path)),'approved_source_roots':_paths(approved_source_roots),'policy_version':POLICY_VERSION}
        if secret_present(command): raise ValueError('Credential-like review comments/identity cannot be persisted.')
        digest=v.canonical_hash(command)
        replay=self.registry.command(project_id,idempotency_key,digest)
        if replay: return self.registry.command_result(project_id,conjecture_id,replay)
        candidate=self.registry.get_candidate(project_id,conjecture_id); p=candidate['payload']
        if p['candidate_content_hash']!=expected_candidate_hash or p['as_of_event_seq']!=expected_sequence:
            raise ValueError('Candidate content or event sequence is stale.')
        latest=self.registry.latest_critic(project_id,conjecture_id)['report']
        if record_ref(latest)!=critic_ref: raise ValueError('Approval must bind the latest exact Critic report.')
        if decision=='accept':
            if p['status']!='critic_reviewed' or latest['payload']['verdict']!='pass_with_limits': raise ValueError('Unresolved Critic findings prevent acceptance.')
            # Re-check before approval. No new report overwrites the persisted
            # assessment; changed code, files or findings demand a new review.
            context,assumptions=self._context(candidate,bundle_path,approved_source_roots)
            fresh=ConjectureCritic().evaluate(candidate,context,assumptions=assumptions)['report']
            if fresh['payload']['verdict']!='pass_with_limits' or semantic_fingerprint(fresh)!=semantic_fingerprint(latest):
                raise ValueError('Evidence/code/freshness no longer matches this approval context.')
        review_id=str(uuid4())
        state_change=None if decision=='request_changes' else {'from':p['status'],'to':'human_reviewed' if decision=='accept' else 'rejected'}
        record=v.make_record('conjecture_human_review',project_id,{'human_review_id':review_id,'reviewer':reviewer,
            'reviewed_at':now(),'candidate':version_ref(candidate),'bundle_ref':p['bundle_ref'],'critic_report_ref':critic_ref,
            'counterexample_result_ref':None,'scope':scope,'decision':decision,'comments':comments,
            'requested_changes':requested_changes,'requested_state_change':state_change,'policy_version':POLICY_VERSION,
            'acknowledgement':acknowledgement},review_id)
        HumanReviewRecord.from_dict(record)
        entry=self.registry.store_review(record,expected_sequence=expected_sequence,key=idempotency_key,command_hash=digest)
        return self.registry.command_result(project_id,conjecture_id,entry)


def main(argv=None):
    parser=argparse.ArgumentParser(prog='python -m or_discovery.conjectures.review',description='Conjecture Critic and local human decisions. Never proves a theorem.')
    sub=parser.add_subparsers(dest='command',required=True)
    migrate=sub.add_parser('migrate'); migrate.add_argument('--source',required=True,type=Path); migrate.add_argument('--target',required=True,type=Path)
    criticize=sub.add_parser('critic'); decide=sub.add_parser('decide'); show=sub.add_parser('show')
    for p in (criticize,decide,show):
        p.add_argument('--registry',required=True,type=Path); p.add_argument('--project-id',required=True); p.add_argument('--conjecture-id',required=True)
    for p in (criticize,decide):
        p.add_argument('--bundle',required=True,type=Path); p.add_argument('--approved-source-root',type=Path,action='append',default=[])
        p.add_argument('--expected-event-seq',type=int,required=True); p.add_argument('--idempotency-key',required=True)
        p.add_argument('--output-root',type=Path)
    decide.add_argument('--critic-id',required=True); decide.add_argument('--critic-hash',required=True); decide.add_argument('--candidate-hash',required=True)
    decide.add_argument('--decision',choices=('accept','reject','request_changes'),required=True)
    decide.add_argument('--reviewer-id',required=True); decide.add_argument('--reviewer-name',required=True); decide.add_argument('--comments',required=True)
    decide.add_argument('--request-change',action='append',default=[],help='JSON_POINTER=COMMENT; records a request, never edits the candidate')
    decide.add_argument('--acknowledge-numerical-evidence-is-not-proof',action='store_true',required=True)
    args=parser.parse_args(argv)
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'): stream.reconfigure(encoding='utf-8')
    try:
        if args.command=='migrate':
            reg=ReviewRegistry.migrate(args.source,args.target); result={'registry_path':str(reg.path),'schema_version':2,'source_unchanged':True}
        else:
            reg=ReviewRegistry(args.registry); service=ReviewService(reg)
            output=None
            if args.command in {'critic','decide'} and args.output_root:
                output=_path(args.output_root); _no_links(output); output.mkdir(parents=True,exist_ok=False)
            if args.command=='show':
                result={'candidate':reg.get_candidate(args.project_id,args.conjecture_id),'events':reg.events(args.project_id,args.conjecture_id)}
                try: result['latest_critic']=reg.latest_critic(args.project_id,args.conjecture_id)
                except ValueError: result['latest_critic']=None
                with reg._connection() as db:
                    result['human_reviews']=[v.strict_json_loads(row[0]) for row in db.execute('SELECT r.json_text FROM review_decisions d JOIN records r ON d.project_id=r.project_id AND d.review_id=r.record_id WHERE d.project_id=? AND d.conjecture_id=? ORDER BY d.rowid DESC LIMIT 100',(args.project_id,args.conjecture_id))]
            elif args.command=='critic':
                result=service.critic(args.project_id,args.conjecture_id,bundle_path=args.bundle,approved_source_roots=args.approved_source_root,
                    expected_sequence=args.expected_event_seq,idempotency_key=args.idempotency_key)
            else:
                changes=[]
                for value in args.request_change:
                    path,separator,comment=value.partition('=')
                    if not separator: raise ValueError('Requested change must have a JSON pointer and comment.')
                    changes.append({'path':path,'comment':comment})
                result=service.decide(args.project_id,args.conjecture_id,critic_ref={'record_type':'conjecture_critic_report','record_id':args.critic_id,'content_sha256':args.critic_hash},
                    expected_candidate_hash=args.candidate_hash,expected_sequence=args.expected_event_seq,decision=args.decision,
                    reviewer={'reviewer_id':args.reviewer_id,'display_name':args.reviewer_name,'authentication':'local_assertion','identity_evidence':None},
                    comments=args.comments,requested_changes=changes,acknowledgement=ACKNOWLEDGEMENT,bundle_path=args.bundle,
                    approved_source_roots=args.approved_source_root,idempotency_key=args.idempotency_key)
            if output is not None:
                write_json_new(output/'result.json',result)
                if 'report' in result:
                    write_json_new(output/'critic-report.json',result['report']); write_json_new(output/'quality.json',result['quality'])
                if 'review' in result: write_json_new(output/'human-review.json',result['review'])
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)); return 0
    except (ValueError,OSError,TypeError,KeyError,sqlite3.Error):
        print('error: invalid/stale/blocked review request, or an immutable output collision; no evidence or theorem was changed.',file=sys.stderr); return 2


if __name__=='__main__': raise SystemExit(main())

