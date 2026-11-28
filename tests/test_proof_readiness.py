import copy
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.proof_fixtures import fixture,save_changed
from or_discovery.conjectures import validation as v
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.readiness import ProofReadinessValidator


class ProofReadinessTests(FileTestCase):
    def inspect(self,data):
        registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
        return ProofReadinessValidator(registry).inspect(data['project_id'],data['conjecture_id'],1)

    def test_valid_isolated_handoff_is_ready_without_changing_source(self):
        data=fixture(self.root); before=data['path'].read_bytes(); result=self.inspect(data)
        self.assertEqual(result['payload']['status'],'ready_for_preparation',result)
        self.assertEqual(data['path'].read_bytes(),before)

    def test_missing_proof_approval_and_testing_only_do_not_authorize(self):
        data=fixture(self.root); data['context']['payload']['human_reviews'].pop(); save_changed(data)
        result=self.inspect(data); self.assertEqual(result['payload']['status'],'blocked')
        self.assertIn('proof_handoff_acceptance_missing',[r['code'] for r in result['payload']['findings']])

    def test_blocking_critic_prevents_handoff(self):
        data=fixture(self.root); report=data['context']['payload']['critic_reports'][0]
        report['payload']['verdict']='reject'; report['payload']['checks']['structure']['status']='fail'
        report['content_sha256']=v.canonical_hash({k:x for k,x in report.items() if k!='content_sha256'}); save_changed(data)
        self.assertEqual(self.inspect(data)['payload']['status'],'blocked')

    def test_conflict_incomplete_inconclusive_and_zero_coverage_are_blocked(self):
        data=fixture(self.root); original=copy.deepcopy(data['context'])
        for field,value in [('outcome','numerical_conflict_found'),('outcome','inconclusive'),('complete',False),('checked_point_count',0),('error',{'code':'budget_exhausted'})]:
            with self.subTest(field=field,value=value):
                data['context']=copy.deepcopy(original); ce=data['context']['payload']['counterexample_results'][0]
                ce['payload'][field]=value; ce['content_sha256']=v.canonical_hash({k:x for k,x in ce.items() if k!='content_sha256'}); save_changed(data)
                self.assertEqual(self.inspect(data)['payload']['status'],'blocked')

    def test_stale_evidence_is_not_ready(self):
        data=fixture(self.root); path=data['context']['payload']['evidence']['source_manifest'][0]['path']
        with open(path,'ab') as stream: stream.write(b' ')
        self.assertEqual(self.inspect(data)['payload']['status'],'stale')

    def test_candidate_hash_cross_project_and_superseded_approval_are_rejected(self):
        data=fixture(self.root); original=copy.deepcopy(data['context'])
        for action in ('hash','project','head'):
            data['context']=copy.deepcopy(original); p=data['context']['payload']
            if action=='hash': p['candidate']['payload']['title']='changed without matching hash'
            elif action=='project': p['human_reviews'][-1]['project_id']='00000000-0000-0000-0000-000000000001'
            else: p['head_candidate']['version']=2
            save_changed(data)
            self.assertNotEqual(self.inspect(data)['payload']['status'],'ready_for_preparation')

    def test_fixture_requires_explicit_test_acknowledgment(self):
        data=fixture(self.root)
        with self.assertRaises(ValueError): SnapshotRegistry(data['path'])

    def test_latest_critic_and_counterexample_bindings_must_match_human_acceptance(self):
        data=fixture(self.root); original=copy.deepcopy(data['context'])
        for field in ('critic_reports','counterexample_results'):
            data['context']=copy.deepcopy(original); records=data['context']['payload'][field]
            added=copy.deepcopy(records[-1]); added['record_id']='00000000-0000-0000-0000-000000000001'
            added['content_sha256']=v.canonical_hash({k:x for k,x in added.items() if k!='content_sha256'})
            records.append(added); save_changed(data)
            self.assertEqual(self.inspect(data)['payload']['status'],'blocked')

    def test_scope_domain_event_chain_and_missing_model_are_blocked(self):
        data=fixture(self.root); original=copy.deepcopy(data['context'])
        for action in ('model','domain','event','coverage'):
            data['context']=copy.deepcopy(original); p=data['context']['payload']
            if action=='event': p['events'][-1]['payload']['previous_event_sha256']='0'*64
            elif action=='model': p['evidence']['source_records']={}
            elif action=='coverage': p['counterexample_results'][0]['payload']['checked_point_count']=999
            else: p['evidence']['parameter_domain_hash']='0'*64
            save_changed(data); self.assertEqual(self.inspect(data)['payload']['status'],'blocked')

    def test_assumption_cannot_be_added_without_an_exact_implication_binding(self):
        data=fixture(self.root); p=data['context']['payload']; record=v.make_record('mathematical_assumption',data['project_id'],{
            'confirmation_status':'human_confirmed','formal_ast':{'node_type':'Constant','kind':'boolean','value':True}})
        p['evidence']['assumptions']=[record]; save_changed(data)
        self.assertEqual(self.inspect(data)['payload']['status'],'needs_formalization')
