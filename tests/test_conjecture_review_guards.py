"""Adversarial review tests using temporary, explicitly labelled copied fixtures."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import copy
import json
from pathlib import Path
import sqlite3
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.test_conjecture_evidence_sources import copied_case
from tests.test_conjecture_review import PROJECT, APPROVED, CASES, ORIGINAL_DB, REVIEWER
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.evidence import EvidenceClosureService
from or_discovery.conjectures.patterns import MathematicalPatternMiner
from or_discovery.conjectures.generation_models import record_ref, render_ast
from or_discovery.conjectures.registry import ConjectureRegistry
from or_discovery.conjectures.review_registry import ReviewRegistry
from or_discovery.conjectures.review import ReviewService
from or_discovery.conjectures.critic import CriticContext, ConjectureCritic
from or_discovery.conjectures.mocks import ConjectureMockAdapter
from or_discovery.conjectures.workflow import ConjectureWorkflow
from or_discovery.discovery.actions import action_row
from or_discovery.llm import LLMResponse
from or_discovery.storage import write_json_new


def fixture(root,*,positive=True,repeat=0,action=False,inner_exists=False):
    request,report,report_path=copied_case(root)
    if repeat:
        row=next(r for r in report['difference_values'] if r['status']=='violated')
        report['difference_values']=[copy.deepcopy(row) for _ in range(repeat)]
        report['tested_state_count']=2; report['tested_periods']=[row['period']]
        report['coverage'].update(checked_stencils=repeat,decision_checked_stencils=repeat,terminal_checked_stencils=0)
        report['counterexamples']=[]
    if action:
        row=report['difference_values'][0]; capacity=report['tested_experiments'][0]['parameters']['capacity']
        actions=[(a,b) for a in range(capacity+1) for b in range(capacity+1-a)]
        witnesses=[action_row(row['period'],state,{a:value+(0 if a==(0,0) else 1) for a in actions},
                     report['tolerance'],report['tolerance'],value,[0,0]) for state,value in zip(row['states'],row['values'])]
        row.update(action_values=witnesses,difference=0.,status='holds_on_tested_domain',inequality='all numerical optimal response differences <= 0')
        row.pop('coefficients'); row.pop('step')
        report.update(property_type='threshold_structure',difference_values=[row],tested_state_count=2,
                      tested_periods=[row['period']],status='holds_on_tested_domain',counterexamples=[])
        report['metadata'].update(mode='own_order',fixture_origin='TEST ONLY manually labelled Q witnesses, not a new optimization run')
        report['coverage'].update(checked_stencils=1,decision_checked_stencils=1,terminal_checked_stencils=0)
    report_path.write_text(json.dumps(report),encoding='utf-8')
    closed=EvidenceClosureService().collect(request)
    patterns=MathematicalPatternMiner().mine(closed['bundle_path'],{})
    pattern=patterns[0].to_dict(); path=root/'patterns'/'selected.json'; write_json_new(path,pattern)
    class FixtureAdapter:
        def complete(self,messages):
            response=ConjectureMockAdapter().complete(messages); obj=json.loads(response.content); p=obj['proposals'][0]
            if positive and not action: p['formal_ast']['expression']['node_type']='Exists'
            if inner_exists:
                p['formal_ast']['expression']['body']['consequent']['node_type']='Exists'
            p['natural_language']=('There exists a monotone optimal policy selection.' if action and not inner_exists else
                'Unproved conjecture on the listed finite domain: '+render_ast(p['formal_ast']))
            return LLMResponse(json.dumps(obj),'TEST ONLY fixture','mock')
    phase2=ConjectureRegistry(root/'fixture-v1.sqlite3')
    generated=ConjectureWorkflow(phase2,adapter=FixtureAdapter()).generate(bundle_path=closed['bundle_path'],pattern_paths=[path],
        research_question='TEST ONLY controlled review fixture, not a new numerical study.',output_root=root/'generation')
    candidate=generated['candidates'][0]
    reg=ReviewRegistry.migrate(phase2.path,root/'fixture-v2.sqlite3')
    return reg,candidate,closed['bundle_path'],report_path


class ReviewGuardTests(FileTestCase):
    def setup_positive(self):
        reg,candidate,bundle,source=fixture(self.root)
        service=ReviewService(reg); cid=candidate['payload']['conjecture_id']
        result=service.critic(PROJECT,cid,bundle_path=bundle,approved_source_roots=[self.root],expected_sequence=3,idempotency_key='critic-1')
        self.assertEqual(result['report']['payload']['verdict'],'pass_with_limits',result)
        args=dict(critic_ref=record_ref(result['report']),expected_candidate_hash=candidate['payload']['candidate_content_hash'],
            expected_sequence=4,decision='accept',reviewer=REVIEWER,comments='TEST ONLY bounded testing acceptance.',requested_changes=[],
            acknowledgement='numerical_evidence_is_not_proof',bundle_path=bundle,approved_source_roots=[self.root],idempotency_key='accept-1')
        return reg,service,cid,bundle,source,args

    def test_changed_original_source_blocks_acceptance_without_mutating_old_candidate(self):
        reg,service,cid,bundle,source,args=self.setup_positive()
        with source.open('ab') as f: f.write(b' ')
        with self.assertRaises(ValueError): service.decide(PROJECT,cid,**args)
        self.assertEqual(reg.get_candidate(PROJECT,cid)['payload']['status'],'critic_reviewed')

    def test_new_critic_makes_old_report_approval_stale(self):
        reg,service,cid,bundle,source,args=self.setup_positive()
        service.critic(PROJECT,cid,bundle_path=bundle,approved_source_roots=[self.root],expected_sequence=4,idempotency_key='critic-2')
        with self.assertRaises(ValueError): service.decide(PROJECT,cid,**args)

    def test_concurrent_accept_reject_only_one_state_transition_commits(self):
        reg,service,cid,bundle,source,args=self.setup_positive()
        def decide(decision):
            try:
                local=ReviewService(ReviewRegistry(reg.path)); local.decide(PROJECT,cid,**{**args,'decision':decision,'idempotency_key':decision})
                return 'committed'
            except ValueError: return 'conflict'
        with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(decide,('accept','reject')))
        self.assertEqual(sorted(results),['committed','conflict'])
        self.assertEqual(len(reg.events(PROJECT,cid)),5)
        with closing(sqlite3.connect(reg.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM review_decisions').fetchone()[0],1)

    def test_review_transaction_rolls_back_record_event_and_idempotency_row(self):
        reg,service,cid,bundle,source,args=self.setup_positive(); original=reg._append
        def fail(*a,**k): raise sqlite3.IntegrityError('TEST ONLY failed event insert')
        with patch.object(reg,'_append',side_effect=fail):
            with self.assertRaises(sqlite3.IntegrityError): service.decide(PROJECT,cid,**{**args,'decision':'reject'})
        with closing(sqlite3.connect(reg.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM review_decisions').fetchone()[0],0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM records WHERE record_type='conjecture_human_review'").fetchone()[0],0)
        self.assertEqual(reg.get_candidate(PROJECT,cid)['payload']['status'],'critic_reviewed')

    def test_more_than_twenty_witnesses_are_all_retained_in_findings(self):
        reg,candidate,bundle,source=fixture(self.root,positive=False,repeat=26)
        p=candidate['payload']; patterns=[reg.get_record(PROJECT,r) for r in p['pattern_refs']]
        context=CriticContext.load(bundle,patterns,approved_source_roots=[self.root])
        result=ConjectureCritic().evaluate(candidate,context)
        expected=set(context.bundle['payload']['counterexample_refs'])
        refs={rid for f in result['report']['payload']['findings'] for rid in f['evidence_ref_ids']}
        self.assertEqual(len(expected),26); self.assertTrue(expected<=refs)
        self.assertEqual(result['report']['payload']['checks']['counterexample_conflict']['status'],'fail')

    def test_existential_policy_wording_does_not_match_all_epsilon_action_pairs(self):
        reg,candidate,bundle,source=fixture(self.root,action=True)
        context=CriticContext.load(bundle,[reg.get_record(PROJECT,r) for r in candidate['payload']['pattern_refs']],approved_source_roots=[self.root])
        result=ConjectureCritic().evaluate(candidate,context)
        self.assertEqual(result['report']['payload']['checks']['mathematical_expression']['status'],'fail')

    def test_changed_inner_action_quantifier_is_inconclusive_not_falsely_refuted(self):
        reg,candidate,bundle,source=fixture(self.root,action=True,inner_exists=True)
        context=CriticContext.load(bundle,[reg.get_record(PROJECT,r) for r in candidate['payload']['pattern_refs']],approved_source_roots=[self.root])
        result=ConjectureCritic().evaluate(candidate,context)
        self.assertEqual(result['report']['payload']['checks']['counterexample_conflict']['status'],'inconclusive')

    def test_cross_project_decision_and_manual_theorem_status_not_allowed(self):
        reg,service,cid,bundle,source,args=self.setup_positive()
        with self.assertRaises(ValueError): service.decide('00000000-0000-0000-0000-000000000001',cid,**args)
        with reg._connection(True) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT INTO review_events VALUES(?,?,?,?,?,?)",(PROJECT,cid,1,5,'fake','formally_verified'))

    def test_critic_never_calls_llm_search_or_optimizer(self):
        reg=ReviewRegistry.migrate(ORIGINAL_DB,self.root/'review.sqlite3')
        with patch('or_discovery.llm.create_adapter',side_effect=AssertionError('No LLM')), \
             patch('or_discovery.discovery.counterexamples.CounterexampleSearch.find',side_effect=AssertionError('No search')), \
             patch('or_discovery.experiments.engine.ExperimentEngine.run',side_effect=AssertionError('No optimization')):
            result=ReviewService(reg).critic(PROJECT,CASES[0]['conjecture_id'],bundle_path=CASES[0]['bundle_path'],
                approved_source_roots=APPROVED,expected_sequence=3,idempotency_key='readonly-critic')
        self.assertEqual(result['report']['payload']['method'],'deterministic_rules')

