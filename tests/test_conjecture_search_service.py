"""Phase 4A uses frozen real cases and explicitly identified optimizer doubles."""
import copy
import json
from pathlib import Path
from unittest.mock import patch

from tests.helpers import FileTestCase
from or_discovery.conjectures.review_registry import ReviewRegistry
from or_discovery.conjectures.generation_models import record_ref
from or_discovery.conjectures.counterexample_search.search import CounterexampleSearchService
from or_discovery.conjectures.counterexample_search.optimizer import SolvedModel
from or_discovery.conjectures.counterexample_search.storage import verify_run
from or_discovery.conjectures import validation as v
from or_discovery.experiments.models import ExperimentRecord, calculate_result_hash
from or_discovery.storage import write_json_new

ROOT=Path(__file__).resolve().parents[1]
P3=json.loads((ROOT/'validation/m4-4-phase-3/verification.json').read_text(encoding='utf-8'))['acceptance']
CASES=P3['real_cases']; REGISTRY=P3['review_registry_path']
P2=json.loads((ROOT/'validation/m4-4-phase-2/verification.json').read_text(encoding='utf-8'))['acceptance']['primary_cases']
APPROVED=[str(ROOT/'validation/milestone-4-3-implementation/cli-demo-accepted/properties'),
          str(ROOT/'validation/milestone-4-implementation/cli-demo'),str(ROOT/'validation/m4-4-phase-3/demo')]


def inputs(case=0):
    reg=ReviewRegistry(REGISTRY); row=CASES[case]; candidate=reg.get_candidate(row['project_id'],row['conjecture_id'])
    bundle_path=Path(P2[case]['bundle_path']); bundle=json.loads(bundle_path.read_text(encoding='utf-8'))
    p=candidate['payload']; pattern=reg.get_record(candidate['project_id'],p['pattern_refs'][0])
    report=reg.latest_critic(candidate['project_id'],p['conjecture_id'])['report']
    spec={'schema_version':1,'candidate_id':p['conjecture_id'],'project_id':candidate['project_id'],
        'bundle_ref':p['bundle_ref'],'pattern_ref':p['pattern_refs'][0],'search_mode':'conjecture_domain',
        'variable_domains':{},'parameter_domains':{},'period_scope':pattern['payload']['coverage']['tested_periods'],
        'numerical_tolerance':p['model_scope']['precision']['comparison_tolerance'],
        'max_evaluations':20000,'max_solver_runs':4,'timeout_seconds':30,'random_seed':None,'stop_on_first_witness':True,
        'authorization':{'mode':'diagnostic_existing_conflict','registry_path':REGISTRY,'critic_report_ref':record_ref(report),'human_review_ref':None},
        'approved_source_roots':APPROVED,'extension_acknowledged':False}
    exp_ref=next(r for r in bundle['payload']['refs'] if r['kind']=='experiment')
    record=json.loads(Path(exp_ref['artifact']['snapshot_path']).read_text(encoding='utf-8'))
    return candidate,bundle,bundle_path,spec,record


class ReplayOptimizer:
    """TEST ONLY copied numeric table, never claimed as a real new solve."""
    kind='test_mock_optimizer'
    def __init__(self,record,*,change_on_verification=False,bad_hash=False):
        self.record=record; self.calls=0; self.change=change_on_verification; self.bad_hash=bad_hash
    def solve(self,configuration,*,output_root,solver_config,project_snapshot,random_seed,timeout_seconds,need_actions):
        self.calls+=1; record=copy.deepcopy(self.record)
        if self.change and self.calls>1:
            for row in record['objective_values']['value_function']: row['value']=0.
            record['objective_values']['initial_expected_cost']=0.
            record['result_hash']=calculate_result_hash(record)
        path=Path(output_root)/'mock-result.json'
        write_json_new(path,{'record_type':'TEST_ONLY_mock_optimizer_output','data':record})
        solved=SolvedModel(ExperimentRecord.from_dict(record),path,None,self.kind)
        if self.bad_hash: solved.expected_model_hash_override='0'*64
        return solved


class CounterexampleServiceTests(FileTestCase):
    def run_case(self,case=0,optimizer=None,**changes):
        candidate,bundle,path,spec,record=inputs(case); spec.update(changes)
        result=CounterexampleSearchService(optimizer=optimizer or ReplayOptimizer(record)).search(
            candidate=candidate,evidence_bundle=bundle,search_spec=spec,bundle_path=path,output_root=self.root/'run')
        return result

    def test_forall_witness_found_recomputed_and_saved_with_full_trace(self):
        result=self.run_case()
        self.assertEqual(result['run']['search_status'],'witness_validated',result)
        self.assertEqual(len(result['witnesses']),1)
        witness=result['witnesses'][0]
        self.assertEqual(witness['payload']['status'],'validated_numerical_witness')
        self.assertEqual(witness['payload']['discovery_origin'],'historical_counterexample_recheck')
        self.assertTrue(witness['payload']['historical_ref_ids'])
        self.assertGreater(witness['payload']['verification']['initial_violations'][0]['violation_margin'],0)
        self.assertFalse(witness['payload']['formal_verification'])
        self.assertTrue(verify_run(result['run_path'])['valid'])

    def test_reverification_failure_remains_unconfirmed(self):
        *_,record=inputs(); optimizer=ReplayOptimizer(record,change_on_verification=True)
        result=self.run_case(optimizer=optimizer)
        self.assertEqual(result['witnesses'][0]['payload']['status'],'unconfirmed_numerical_candidate')
        self.assertNotEqual(result['run']['search_status'],'witness_validated')

    def test_evaluation_and_solver_budget_exhaustion_are_inconclusive(self):
        result=self.run_case(max_evaluations=2)
        self.assertEqual(result['run']['search_status'],'inconclusive')
        self.assertFalse(result['run']['payload']['complete'])

    def test_solver_budget_includes_independent_verification(self):
        result=self.run_case(max_solver_runs=1)
        self.assertEqual(result['run']['search_status'],'inconclusive')
        self.assertFalse(result['run']['payload']['witnesses_validated'])

    def test_project_mismatch_never_calls_optimizer(self):
        *_,record=inputs(); optimizer=ReplayOptimizer(record)
        result=self.run_case(optimizer=optimizer,project_id='00000000-0000-0000-0000-000000000001')
        self.assertEqual(result['run']['search_status'],'failed'); self.assertEqual(optimizer.calls,0)

    def test_model_hash_mismatch_is_stale(self):
        *_,record=inputs()
        result=self.run_case(optimizer=ReplayOptimizer(record,bad_hash=True))
        self.assertEqual(result['run']['search_status'],'stale')

    def test_parameter_extension_without_mode_is_rejected(self):
        result=self.run_case(parameter_domains={'holding_cost.1':[100.]})
        self.assertEqual(result['run']['search_status'],'failed')
        self.assertFalse(result['witnesses'])

    def test_infeasible_parameter_domain_rejected(self):
        result=self.run_case(parameter_domains={'capacity':[-1]})
        self.assertEqual(result['run']['search_status'],'failed')

    def test_diagnostic_mode_does_not_authorize_exploratory_extension(self):
        result=self.run_case(search_mode='exploratory_extension',extension_acknowledged=True,parameter_domains={'capacity':[2]})
        self.assertEqual(result['run']['search_status'],'failed')

    def test_determinism_and_original_inputs_unchanged(self):
        candidate,bundle,path,spec,record=inputs(); before=copy.deepcopy([candidate,bundle])
        service=CounterexampleSearchService(optimizer=ReplayOptimizer(record))
        first=service.search(candidate=candidate,evidence_bundle=bundle,search_spec=spec,bundle_path=path,output_root=self.root/'one')
        second=service.search(candidate=candidate,evidence_bundle=bundle,search_spec=spec,bundle_path=path,output_root=self.root/'two')
        self.assertEqual(first['run']['payload']['determinism_fingerprint'],second['run']['payload']['determinism_fingerprint'])
        self.assertEqual([candidate,bundle],before)
        with self.assertRaises((ValueError,OSError)): service.search(candidate=candidate,evidence_bundle=bundle,search_spec=spec,bundle_path=path,output_root=self.root/'one')

    def test_real_optimizer_independently_reproduces_both_historical_cases(self):
        for i in (0,1):
            with self.subTest(case=i):
                candidate,bundle,path,spec,record=inputs(i)
                result=CounterexampleSearchService().search(candidate=candidate,evidence_bundle=bundle,search_spec=spec,
                    bundle_path=path,output_root=self.root/f'real-{i}')
                self.assertEqual(result['run']['search_status'],'witness_validated',result)
                self.assertEqual(result['witnesses'][0]['payload']['discovery_origin'],'historical_counterexample_recheck')
                self.assertEqual(result['run']['payload']['original_conjecture_new_witnesses'],0)

