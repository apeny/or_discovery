"""Counterexample preservation, atomic version publication and bounded iteration."""
import copy
import json
from pathlib import Path
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.test_conjecture_refinement import RUNS, ProposalAdapter
from tests.test_conjecture_search_service import ReplayOptimizer, inputs
from or_discovery.llm import LLMResponse
from or_discovery.experiments.models import calculate_result_hash, ExperimentRecord
from or_discovery.storage import write_json_new
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.refinement.workflow import ConjectureRefinementService
from or_discovery.conjectures.refinement.registry import RefinementRegistry
from or_discovery.conjectures.refinement.analysis import read, CounterexampleAnalyzer, RestrictionCatalog
from or_discovery.conjectures.counterexample_search.optimizer import SolvedModel
from or_discovery.conjectures.counterexample_search.search import CounterexampleSearchService
from or_discovery.conjectures.refinement.models import RefinementError


class IncreasingMockOptimizer:
    """TEST ONLY fabricated table, used exclusively to force retained conflicts."""
    kind='TEST_ONLY_increasing_table_not_a_real_DP_experiment'
    def solve(self,configuration,*,output_root,**kwargs):
        record=copy.deepcopy(inputs()[4])
        for row in record['objective_values']['value_function']:
            if row['period']<record['horizon']: row['value']=float(row['state'][1])
        record['objective_values']['initial_expected_cost']=0.
        record['result_hash']=calculate_result_hash(record)
        path=Path(output_root)/'TEST_ONLY_mock_values.json'
        write_json_new(path,{'fixture':'TEST ONLY invented numeric values, never real DP evidence','record':record})
        return SolvedModel(ExperimentRecord.from_dict(record),path,None,self.kind)


class RefinementGuardTests(FileTestCase):
    def run_case(self,adapter=None,optimizer=None,**kwargs):
        return ConjectureRefinementService(adapter,optimizer or ReplayOptimizer(inputs()[4])).refine(
            search_run=RUNS['monotonicity'],registry_root=self.root/'registry',output_root=self.root/'output',**kwargs)

    def test_retained_witness_drives_v3_and_critic_blocks_remaining_conflict(self):
        result=self.run_case(optimizer=IncreasingMockOptimizer(),max_iterations=2)
        self.assertEqual(len(result['iterations']),2,result)
        self.assertEqual(result['candidate']['payload']['version'],3,result)
        self.assertEqual(result['status'],'critic_blocked',result)
        self.assertEqual(result['critic']['payload']['checks']['counterexample_conflict']['status'],'fail')
        self.assertTrue(any(m['in_new_domain'] for m in result['report']['payload']['witness_membership']))
        history=RefinementRegistry(self.root/'registry').history(result['candidate']['project_id'],result['candidate']['payload']['conjecture_id'])
        self.assertEqual([r['version'] for r in history],[1,2,3])

    def test_max_iteration_limit_is_enforced_and_does_not_invent_v3(self):
        result=self.run_case(optimizer=IncreasingMockOptimizer(),max_iterations=1)
        self.assertEqual(result['status'],'counterexample_retained',result)
        self.assertEqual(len(result['iterations']),1); self.assertEqual(result['candidate']['payload']['version'],2)
        with self.assertRaises(ValueError):
            ConjectureRefinementService().refine(search_run=RUNS['monotonicity'],registry_root=self.root/'none',output_root=self.root/'none-output',max_iterations=4)

    def test_atomic_publication_failure_leaves_no_half_registered_version(self):
        with patch('or_discovery.conjectures.refinement.registry.os.link',side_effect=OSError('TEST ONLY atomic publication failure')):
            result=self.run_case()
        self.assertEqual(result['status'],'failed',result); self.assertIsNone(result['candidate'])
        parent=CounterexampleAnalyzer().analyze(RUNS['monotonicity'])['candidate']
        self.assertEqual(len(RefinementRegistry(self.root/'registry').history(parent['project_id'],parent['payload']['conjecture_id'])),1)
        self.assertTrue(list((self.root/'registry').rglob('staged/*.json')))

    def test_audit_sequence_and_parent_snapshot_survive_process_reopen(self):
        result=self.run_case(); c=result['candidate']; reg=RefinementRegistry(self.root/'registry')
        commit=reg.commits(c['project_id'],c['payload']['conjecture_id'])[0]
        events=commit['payload']['events']
        self.assertEqual([e['payload']['sequence'] for e in events],[5,6,7,8,9])
        self.assertEqual(events[0]['payload']['to'],'refined')
        self.assertEqual(reg.get_candidate(c['project_id'],c['payload']['conjecture_id'],1)['payload']['status'],'critic_reviewed')
        self.assertEqual(commit['payload']['refinement']['payload']['new_status'],'draft')
        self.assertTrue(commit['payload']['source_snapshot']['payload']['witness_artifacts'])

    def test_corrupted_commit_is_rejected_on_reopen(self):
        result=self.run_case(); c=result['candidate']; reg=RefinementRegistry(self.root/'registry')
        path=reg.commit_path(c['project_id'],c['payload']['conjecture_id'],2)
        data=read(path); data['payload']['events'][0]['payload']['sequence']=999
        with path.open('w',encoding='utf-8') as stream: json.dump(data,stream)
        with self.assertRaises(ValueError): reg.get_candidate(c['project_id'],c['payload']['conjecture_id'],2)

    def test_credential_like_output_is_rejected_and_not_persisted(self):
        fake='sk-'+'TEST_ONLY_SYNTHETIC_NOT_REAL_CREDENTIAL'
        class Bad:
            def complete(self,messages): return LLMResponse(fake,'TEST_ONLY','mock')
        result=self.run_case(adapter=Bad()); self.assertEqual(result['status'],'output_invalid',result)
        for path in (self.root/'output').rglob('*.json'): self.assertNotIn(fake,path.read_text(encoding='utf-8'))

    def test_unproved_or_unparseable_llm_output_cannot_produce_version(self):
        adapter=ProposalAdapter(lambda d:d.update(rationale='This is a proved theorem for all parameter values.'))
        result=self.run_case(adapter); self.assertEqual(result['status'],'output_invalid',result)
        self.assertIsNone(result['candidate'])

    def test_original_phase4a_does_not_accept_automatic_regression_mode(self):
        result=self.run_case(); regression=result['regression']; spec=regression['run']['payload']['search_spec']
        self.assertEqual(spec['authorization']['mode'],'refinement_regression')
        with self.assertRaises(ValueError):
            CounterexampleSearchService().search(candidate=result['candidate'],evidence_bundle=inputs()[2],
                search_spec=spec,output_root=self.root/'forbidden')

    def test_source_stale_after_provider_call_prevents_publishing_version(self):
        data=CounterexampleAnalyzer().analyze(RUNS['monotonicity']); calls=0
        def source_check(path):
            nonlocal calls
            calls+=1
            if calls>1: raise RefinementError('TEST_ONLY_source_changed_after_provider','stale')
            return data
        with patch('or_discovery.conjectures.refinement.workflow.CounterexampleAnalyzer.analyze',side_effect=source_check):
            result=self.run_case()
        self.assertEqual(result['status'],'stale',result); self.assertIsNone(result['candidate'])
        p=data['candidate']; self.assertEqual(len(RefinementRegistry(self.root/'registry').history(p['project_id'],p['payload']['conjecture_id'])),1)

    def test_refinement_change_hashes_resolve_to_actual_payload_fields(self):
        result=self.run_case(); candidate=result['candidate']; reg=RefinementRegistry(self.root/'registry')
        commit=reg.commits(candidate['project_id'],candidate['payload']['conjecture_id'])[0]
        parent=reg.get_candidate(candidate['project_id'],candidate['payload']['conjecture_id'],1)
        for change in commit['payload']['refinement']['payload']['changes']:
            self.assertEqual(change['before_subtree_hash'],v.canonical_hash(v.resolve_pointer(parent['payload'],change['path'])))
            self.assertEqual(change['after_subtree_hash'],v.canonical_hash(v.resolve_pointer(candidate['payload'],change['path'])))

    def test_malformed_adapter_response_is_a_persisted_failure(self):
        class Bad:
            def complete(self,messages): return LLMResponse(None,None,'mock')
        result=self.run_case(adapter=Bad())
        self.assertEqual(result['status'],'output_invalid',result); self.assertIsNone(result['candidate'])
