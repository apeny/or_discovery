"""Temporary TEST ONLY accepted candidates for non-diagnostic authorization."""
from tests.helpers import FileTestCase
from tests.test_conjecture_review_guards import fixture
from tests.test_conjecture_review import PROJECT, REVIEWER
from or_discovery.conjectures.review import ReviewService
from or_discovery.conjectures.generation_models import record_ref
from or_discovery.conjectures.counterexample_search.search import CounterexampleSearchService


def accepted_inputs(root):
    reg,candidate,bundle,source=fixture(root)
    service=ReviewService(reg); cid=candidate['payload']['conjecture_id']
    criticized=service.critic(PROJECT,cid,bundle_path=bundle,approved_source_roots=[root],expected_sequence=3,idempotency_key='critic-test-only')
    result=service.decide(PROJECT,cid,critic_ref=record_ref(criticized['report']),
        expected_candidate_hash=candidate['payload']['candidate_content_hash'],expected_sequence=4,decision='accept',
        reviewer=REVIEWER,comments='TEST ONLY isolated finite search authorization.',requested_changes=[],
        acknowledgement='numerical_evidence_is_not_proof',bundle_path=bundle,approved_source_roots=[root],idempotency_key='accept-test-only')
    candidate=reg.get_candidate(PROJECT,cid); p=candidate['payload']
    pattern=reg.get_record(PROJECT,p['pattern_refs'][0])
    spec={'schema_version':1,'candidate_id':cid,'project_id':PROJECT,'bundle_ref':p['bundle_ref'],'pattern_ref':p['pattern_refs'][0],
        'search_mode':'conjecture_domain','variable_domains':{},'parameter_domains':{},
        'period_scope':pattern['payload']['coverage']['tested_periods'],
        'numerical_tolerance':p['model_scope']['precision']['comparison_tolerance'],
        'max_evaluations':20000,'max_solver_runs':4,'timeout_seconds':30,'random_seed':None,'stop_on_first_witness':False,
        'authorization':{'mode':'human_reviewed','registry_path':str(reg.path),'critic_report_ref':record_ref(criticized['report']),
            'human_review_ref':record_ref(result['review'])},'approved_source_roots':[str(root)],'extension_acknowledged':False}
    return reg,candidate,bundle,source,spec


class SearchAuthorizationTests(FileTestCase):
    def test_accepted_finite_exists_search_has_no_counterexample_and_is_not_proof(self):
        reg,candidate,bundle,source,spec=accepted_inputs(self.root/'auth')
        result=CounterexampleSearchService().search(candidate=candidate,evidence_bundle=bundle,search_spec=spec,output_root=self.root/'search')
        self.assertEqual(result['run']['search_status'],'no_counterexample_in_tested_domain',result)
        self.assertTrue(result['run']['payload']['complete']); self.assertFalse(result['run']['payload']['formal_verification'])
        self.assertEqual(reg.get_candidate(PROJECT,candidate['payload']['conjecture_id'])['payload'],candidate['payload'])

    def test_explicit_parameter_extension_cannot_refute_original_candidate(self):
        reg,candidate,bundle,source,spec=accepted_inputs(self.root/'auth')
        spec.update(search_mode='exploratory_extension',extension_acknowledged=True,parameter_domains={'holding_cost.1':[100.]})
        result=CounterexampleSearchService().search(candidate=candidate,evidence_bundle=bundle,search_spec=spec,output_root=self.root/'search')
        self.assertEqual(result['run']['search_status'],'witness_validated',result)
        self.assertFalse(result['witnesses'][0]['payload']['violates_original_conjecture'])
        self.assertEqual(result['witnesses'][0]['payload']['discovery_origin'],'exploratory_extension')
        self.assertTrue(result['witnesses'][0]['payload']['verification']['repeated_violations'])
        self.assertEqual(result['run']['payload']['original_conjecture_new_witnesses'],0)

    def test_changed_original_source_is_stale_and_never_runs_optimizer(self):
        reg,candidate,bundle,source,spec=accepted_inputs(self.root/'auth')
        with source.open('ab') as output: output.write(b' ')
        class ForbiddenOptimizer:
            def solve(self,*args,**kwargs): raise AssertionError('Must refuse stale inputs before any solve')
        result=CounterexampleSearchService(ForbiddenOptimizer()).search(candidate=candidate,evidence_bundle=bundle,search_spec=spec,output_root=self.root/'search')
        self.assertEqual(result['run']['search_status'],'stale',result)

    def test_revoked_human_acceptance_is_not_reused(self):
        reg,candidate,bundle,source,spec=accepted_inputs(self.root/'auth')
        p=candidate['payload']
        ReviewService(reg).decide(PROJECT,p['conjecture_id'],critic_ref=spec['authorization']['critic_report_ref'],
            expected_candidate_hash=p['candidate_content_hash'],expected_sequence=5,decision='reject',reviewer=REVIEWER,
            comments='TEST ONLY revoke testing approval.',acknowledgement='numerical_evidence_is_not_proof',
            bundle_path=bundle,approved_source_roots=[self.root/'auth'],idempotency_key='revoke-test-only')
        result=CounterexampleSearchService().search(candidate=candidate,evidence_bundle=bundle,search_spec=spec,output_root=self.root/'search')
        self.assertEqual(result['run']['search_status'],'stale',result)
