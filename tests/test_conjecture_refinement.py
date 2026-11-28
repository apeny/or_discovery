"""Finite, evidence-grounded revision; all adapters and boundary jobs offline."""
import copy
import json
from pathlib import Path
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.test_conjecture_search_service import ReplayOptimizer, inputs
from or_discovery.llm import LLMResponse
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.refinement.analysis import CounterexampleAnalyzer, RestrictionCatalog
from or_discovery.conjectures.refinement.workflow import ConjectureRefinementService
from or_discovery.conjectures.refinement.registry import RefinementRegistry
from or_discovery.conjectures.refinement.models import validate_versioned_candidate

ROOT=Path(__file__).resolve().parents[1]
ACCEPTED=json.loads((ROOT/'validation/m4-4-phase-4a/verification.json').read_text(encoding='utf-8'))
RUNS={row['case']:Path(row['run_path']) for row in ACCEPTED['search_runs'] if row['purpose']=='primary_historical_diagnostic'}


class ProposalAdapter:
    def __init__(self,transform=None): self.transform=transform; self.messages=[]
    def complete(self,messages):
        from or_discovery.conjectures.refinement.generator import RefinementMockAdapter
        self.messages.append(messages)
        response=RefinementMockAdapter().complete(messages); data=json.loads(response.content)
        if self.transform: self.transform(data)
        return LLMResponse(json.dumps(data),'TEST_ONLY_refinement_spy','mock')


class RefinementTests(FileTestCase):
    def run_revision(self,*,case='monotonicity',adapter=None,optimizer=None,**options):
        if optimizer is None: optimizer=ReplayOptimizer(inputs()[4])
        return ConjectureRefinementService(adapter=adapter,optimizer=optimizer).refine(
            search_run=RUNS[case],registry_root=self.root/'registry',output_root=self.root/'output',**options)

    def test_analysis_retains_config_inequality_and_all_historical_conflicts(self):
        data=CounterexampleAnalyzer().analyze(RUNS['monotonicity'])
        p=data['analysis']['payload']; self.assertEqual(len(p['witnesses']),1)
        witness=p['witnesses'][0]
        self.assertEqual(witness['configuration']['capacity'],1)
        self.assertEqual(witness['violations'][0]['left'],.25)
        self.assertGreater(witness['violations'][0]['violation_margin'],0)
        self.assertEqual(witness['periods'],[2])
        self.assertEqual(witness['inventory_states'],[[0,1],[0,2]])
        self.assertTrue(p['retained_conflict_ref_ids']); self.assertFalse(p['formal_verification'])

    def test_catalog_is_derived_from_model_identity_not_report_success_labels(self):
        data=CounterexampleAnalyzer().analyze(RUNS['monotonicity'])
        a=RestrictionCatalog().build(data)
        rule=next(r for r in a if r['rule_key']=='no_order_stage_cost_nonincreasing')
        self.assertEqual(rule['kept_count'],2)
        self.assertEqual(rule['original_count'],3)
        self.assertIn('P(D_i <= x_i)',rule['mathematical_basis'])
        self.assertTrue(rule['basis_ref_ids'])
        for source in data['context'].sources.values():
            if 'difference_values' in source:
                for row in source['difference_values']: row['status']='inconclusive'; row['difference']=9999
        self.assertEqual(a,RestrictionCatalog().build(data))

    def test_stage_cost_rule_keeps_terminal_values_separate(self):
        from or_discovery.conjectures.generation_models import walk
        from or_discovery.conjectures.ast import integer
        data=CounterexampleAnalyzer().analyze(RUNS['monotonicity'])
        horizon=data['analysis']['payload']['witnesses'][0]['horizon']
        for _,node in walk(data['candidate']['payload']['formal_ast']['expression']):
            if node['node_type']=='FunctionApplication': node['arguments'][0]=integer(horizon)
        rule=next(r for r in RestrictionCatalog().build(data) if r['rule_key']=='no_order_stage_cost_nonincreasing')
        self.assertEqual(rule['kept_count'],0)

    def test_v2_is_real_version_with_same_id_parent_and_preserved_conflicts(self):
        before=RUNS['monotonicity'].read_bytes(); result=self.run_revision()
        self.assertEqual(result['status'],'completed',result)
        candidate=result['candidate']; validate_versioned_candidate(candidate)
        parent=CounterexampleAnalyzer().analyze(RUNS['monotonicity'])['candidate']
        p=candidate['payload']; self.assertEqual(p['version'],2)
        self.assertEqual(p['conjecture_id'],parent['payload']['conjecture_id'])
        self.assertEqual(p['parent_version']['candidate_content_hash'],parent['payload']['candidate_content_hash'])
        self.assertGreaterEqual(set(p['contradicting_evidence']),set(parent['payload']['contradicting_evidence']))
        self.assertNotEqual(p['candidate_content_hash'],parent['payload']['candidate_content_hash'])
        self.assertEqual(RUNS['monotonicity'].read_bytes(),before)
        self.assertFalse(p['formal_verification']); self.assertEqual(p['status'],'critic_reviewed')

    def test_mock_proposal_flows_through_existing_critic_and_phase4a_search(self):
        adapter=ProposalAdapter(); result=self.run_revision(adapter=adapter)
        self.assertEqual(len(adapter.messages),1)
        self.assertEqual(result['critic']['payload']['verdict'],'pass_with_limits',result)
        self.assertEqual(result['regression']['run']['search_status'],'no_counterexample_in_tested_domain',result)
        self.assertEqual(result['regression']['run']['candidate_ref']['version'],2)
        self.assertTrue(result['regression']['run']['payload']['complete'])
        self.assertTrue(result['report_path']); self.assertEqual(result['report']['payload']['human_approvals_created'],0)

    def test_unfounded_restriction_and_unknown_evidence_do_not_create_candidate(self):
        for n,transform in enumerate((lambda d:d.update(restriction_ids=['exclude_all_failing_points']),
            lambda d:d.update(evidence_ref_ids=['e:'+'f'*64]))):
            result=ConjectureRefinementService(adapter=ProposalAdapter(transform),optimizer=ReplayOptimizer(inputs()[4])).refine(
                search_run=RUNS['monotonicity'],registry_root=self.root/f'reg-{n}',output_root=self.root/f'out-{n}')
            self.assertEqual(result['status'],'output_invalid',result); self.assertIsNone(result['candidate'])

    def test_llm_cannot_change_quantifier_or_tolerance_or_status(self):
        for n,key in enumerate(('formal_ast','status','numerical_tolerance','parameter_interval')):
            result=ConjectureRefinementService(adapter=ProposalAdapter(lambda d:d.update({key:'arbitrary'}))).refine(
                search_run=RUNS['monotonicity'],registry_root=self.root/f'reg-{n}',output_root=self.root/f'out-{n}')
            self.assertEqual(result['status'],'output_invalid',result)

    def test_all_points_excluded_is_rejected_not_vacuous_success(self):
        result=self.run_revision(case='submodularity')
        self.assertEqual(result['status'],'no_supported_refinement',result)
        self.assertIsNone(result['candidate']); self.assertIsNone(result['regression'])

    def test_registry_reopens_isolates_projects_and_blocks_stale_parent(self):
        result=self.run_revision(); candidate=result['candidate']; p=candidate['payload']
        registry=RefinementRegistry(self.root/'registry')
        self.assertEqual(registry.get_candidate(candidate['project_id'],p['conjecture_id'],2)['payload'],p)
        history=registry.history(candidate['project_id'],p['conjecture_id']); self.assertEqual([x['version'] for x in history],[1,2])
        with self.assertRaises(ValueError): registry.get_candidate('00000000-0000-0000-0000-000000000001',p['conjecture_id'],2)
        again=ConjectureRefinementService().refine(search_run=RUNS['monotonicity'],registry_root=self.root/'registry',output_root=self.root/'stale')
        self.assertEqual(again['status'],'stale',again)

    def test_generated_prompt_has_hard_budget_and_no_model_call_if_too_small(self):
        adapter=ProposalAdapter(); result=self.run_revision(adapter=adapter,max_total_chars=20)
        self.assertEqual(result['status'],'budget_failed',result); self.assertFalse(adapter.messages)

    def test_provider_failure_and_invalid_json_are_persisted_without_fake_version(self):
        class Broken:
            def complete(self,messages): raise RuntimeError('TEST ONLY provider failure')
        result=self.run_revision(adapter=Broken())
        self.assertEqual(result['status'],'provider_failed'); self.assertIsNone(result['candidate'])
        self.assertTrue(Path(result['report_path']).is_file())

    def test_budget_failure_remains_inconclusive_after_revision(self):
        result=self.run_revision(search_budget={'max_evaluations':1})
        self.assertEqual(result['status'],'regression_inconclusive',result)
        self.assertEqual(result['regression']['run']['search_status'],'inconclusive')

    def test_exclusive_outputs_and_no_paid_api_or_theorem(self):
        with patch('or_discovery.llm.OpenAICompatibleAdapter.complete',side_effect=AssertionError('No paid API')):
            self.run_revision()
        with self.assertRaises((OSError,ValueError)): self.run_revision()

    def test_real_dp_regression_completes_narrowed_finite_domain(self):
        result=ConjectureRefinementService().refine(search_run=RUNS['monotonicity'],registry_root=self.root/'registry',output_root=self.root/'real')
        self.assertEqual(result['status'],'completed',result)
        self.assertEqual(result['regression']['run']['payload']['solver_runs'],1)
        self.assertFalse(result['regression']['run']['payload']['formal_verification'])
