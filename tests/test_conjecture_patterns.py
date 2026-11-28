"""Small hand-labelled fixtures; copies are test data, never new DP studies."""
import copy
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from tests.helpers import FileTestCase
from tests.test_conjecture_evidence_sources import copied_case
from or_discovery.conjectures.evidence import EvidenceClosureService
from or_discovery.conjectures.validation import canonical_hash
from or_discovery.discovery.data import PropertyDataExtractor
from or_discovery.discovery.reports import source_reference
from or_discovery.discovery.actions import action_row
from or_discovery.conjectures.property_mapping import map_property
from or_discovery.conjectures.patterns import MathematicalPatternMiner, PatternCandidate


ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / 'validation/m4-4-phase-1a/real-cases'
BUNDLES = [REAL/'monotonicity/bundles/9d271f42-799e-454c-a950-0086f429647e.json',
           REAL/'submodularity/bundles/05bbf34f-75fe-4f4a-886a-8e70263849a5.json']


class PatternTests(FileTestCase):
    def fixture(self, variants, property_id=None, replicate=False):
        request, original, path = copied_case(self.root, **({'property_id':property_id} if property_id else {}))
        if replicate:
            original_path = Path(original['tested_experiments'][0]['source']['record_path'])
            saved = json.loads(original_path.read_text(encoding='utf-8'))
            saved['experiment_id'] = str(uuid4())
            saved['reproduction_of'] = original['tested_experiments'][0]['experiment_id']
            new_path = original_path.with_name(saved['experiment_id']+'.json')
            new_path.write_text(json.dumps(saved), encoding='utf-8')
            original['tested_experiments'].append(source_reference(PropertyDataExtractor().from_file(new_path)))
            original['tested_parameter_domain']['points'] = copy.deepcopy(original['tested_experiments'])
            original['model_hash'] = [s['model_hash'] for s in original['tested_experiments']]
            original['difference_values'] += [{**copy.deepcopy(row),'experiment_id':saved['experiment_id']} for row in original['difference_values']]
        reports = []
        for change in variants:
            report = copy.deepcopy(original)
            report['property_id'] = str(uuid4())
            change(report)
            rows = report['difference_values']
            report['tested_periods'] = sorted({r['period'] for r in rows})
            report['tested_state_count'] = len({(r['experiment_id'], r['period'], tuple(s)) for r in rows for s in r['states']})
            report['status'] = ('violated' if any(r['status']=='violated' for r in rows) else
                                'inconclusive' if not rows or any(r['status']=='inconclusive' for r in rows) else 'holds_on_tested_domain')
            report['coverage'].update(checked_stencils=len(rows), missing_stencils=0, missing_stencil_examples=[],
                decision_checked_stencils=sum(r['period']<report['tested_experiments'][0]['horizon'] for r in rows),
                terminal_checked_stencils=sum(r['period']==report['tested_experiments'][0]['horizon'] for r in rows))
            report['counterexamples'] = []  # explicitly test independence of the cached top twenty
            target = path.with_name(report['property_id']+'.json')
            target.write_text(json.dumps(report), encoding='utf-8')
            reports.append(report)
        request['property_ids'] = [r['property_id'] for r in reports]
        closed = EvidenceClosureService().collect(request)
        self.assertIsNotNone(closed['bundle_path'], closed)
        return Path(closed['bundle_path']), reports

    def mine(self, path, **config):
        miner = MathematicalPatternMiner()
        result = miner.mine(path, config)
        self.assertTrue(all(isinstance(p, PatternCandidate) for p in result))
        return miner, [p.to_dict() for p in result]

    def test_monotonic_support(self):
        path, _ = self.fixture([lambda r: r.update(difference_values=r['difference_values'][:2])])
        _, patterns = self.mine(path)
        self.assertEqual([p['payload']['evidence_status'] for p in patterns], ['observed_support'])
        self.assertIsNotNone(patterns[0]['payload']['formal_ast'])

    def test_monotonic_conflict_and_every_counterexample_beyond_twenty(self):
        def change(r):
            r['difference_values'] = [copy.deepcopy(r['difference_values'][-1]) for _ in range(26)]
        path, _ = self.fixture([change])
        miner, patterns = self.mine(path)
        payload = patterns[0]['payload']
        self.assertEqual(payload['evidence_status'], 'observed_conflict')
        self.assertEqual(len(payload['counterexample_refs']), 26)
        self.assertEqual(payload['coverage']['checked_stencil_count'], 1)
        self.assertEqual(miner.audit['deduplication']['raw_rows'], 26)
        self.assertEqual(miner.audit['deduplication']['unique_stencils'], 1)

    def test_mixed_evidence_same_observed_domain(self):
        def supporting(r):
            row = copy.deepcopy(r['difference_values'][1])
            row.update(states=[[0,0],[0,2]], values=[2.1,1.1], difference=-1., step=2)
            r['difference_values'] = [r['difference_values'][1], row]
        def conflict(r):
            r['difference_values'] = r['difference_values'][1:]
        path, _ = self.fixture([supporting, conflict])
        _, patterns = self.mine(path)
        self.assertEqual(len(patterns), 1)
        self.assertEqual(patterns[0]['payload']['evidence_status'], 'mixed')

    def test_inconclusive_is_not_support(self):
        def change(r):
            r['difference_values'] = r['difference_values'][:1]
            r['difference_values'][0].update(status='inconclusive', difference=None)
        path, _ = self.fixture([change])
        _, patterns = self.mine(path)
        self.assertEqual(patterns[0]['payload']['evidence_status'], 'inconclusive')
        self.assertFalse(patterns[0]['payload']['supporting_report_refs'])

    def test_duplicate_reports_preserve_lineage_without_extra_coverage(self):
        path, _ = self.fixture([lambda r: None, lambda r: None])
        miner, patterns = self.mine(path)
        self.assertEqual(len(patterns), 1)
        self.assertEqual(patterns[0]['payload']['coverage']['checked_stencil_count'], 3)
        self.assertEqual(len(patterns[0]['payload']['contradicting_report_refs']), 2)
        self.assertEqual(len(miner.audit['groups'][0]['lineage']), 6)

    def test_different_tolerances_partition(self):
        path, _ = self.fixture([lambda r: None, lambda r: r.update(tolerance=1e-8)])
        _, patterns = self.mine(path)
        self.assertEqual(len(patterns), 2)
        self.assertEqual({p['payload']['detector_configuration']['tolerance'] for p in patterns}, {1e-9,1e-8})

    def test_decision_and_terminal_are_explicit(self):
        def terminal(r):
            row = copy.deepcopy(r['difference_values'][0])
            row.update(period=r['tested_experiments'][0]['horizon'], values=[0.,0.], difference=0.)
            r['difference_values'] = [row]
        path, _ = self.fixture([lambda r: None, terminal])
        _, patterns = self.mine(path)
        self.assertEqual(len(patterns), 2)
        self.assertEqual(sorted(p['payload']['coverage']['terminal_stencil_count'] for p in patterns), [0,1])
        self.assertTrue(any('terminal' in p['payload']['mathematical_expression'] for p in patterns))

    def test_missing_coverage_is_audit_not_fabricated_zero(self):
        path, _ = self.fixture([lambda r: None])
        # Inspect mapping of an incomplete report separately; no source file tampering.
        bundle = json.loads(path.read_text(encoding='utf-8'))
        report_ref = next(r for r in bundle['payload']['refs'] if r['kind']=='property_report')
        report = json.loads(Path(report_ref['artifact']['snapshot_path']).read_text(encoding='utf-8'))
        report['coverage'].pop('missing_stencils')
        mapped = map_property(report)
        self.assertFalse(mapped['coverage_available'])

    def test_miner_unknown_missing_count_emits_issue_and_no_candidate(self):
        request, report, path = copied_case(self.root)
        report['coverage'].pop('missing_stencils')
        path.write_text(json.dumps(report), encoding='utf-8')
        bundle = EvidenceClosureService().collect(request)
        miner, patterns = self.mine(bundle['bundle_path'])
        self.assertFalse(patterns)
        self.assertEqual(miner.audit['issues'][0]['code'], 'unknown_coverage')

    def test_submodularity_support_and_violation(self):
        def terminal(r):
            r['difference_values'][0].update(period=r['tested_experiments'][0]['horizon'], values=[0.]*4,difference=0.,status='holds_on_tested_domain')
        path, _ = self.fixture([lambda r: None,terminal], property_id='9cd1d300-e092-4d3a-abdb-59839cbcb839')
        _, patterns = self.mine(path)
        self.assertEqual({p['payload']['evidence_status'] for p in patterns}, {'observed_support','observed_conflict'})
        self.assertTrue(all(p['payload']['formal_ast'] is not None for p in patterns))

    def test_convexity_and_supermodularity_known_finite_differences(self):
        def convex(r):
            row=copy.deepcopy(r['difference_values'][-1])
            row.update(states=[[0,0],[0,1],[0,2]], values=[2.1,.8500000000000001,1.1],
                       coefficients=[1,-2,1], difference=1.5, inequality='difference >= -tolerance',status='holds_on_tested_domain')
            r.update(property_type='discrete_convexity',difference_values=[row])
        path,_=self.fixture([convex])
        _,patterns=self.mine(path)
        self.assertEqual(patterns[0]['payload']['evidence_status'],'observed_support')
        self.assertIsNotNone(patterns[0]['payload']['formal_ast'])

    def test_reproduction_is_one_observation_but_retains_both_actual_points(self):
        path,_=self.fixture([lambda r:None],replicate=True)
        miner,patterns=self.mine(path)
        self.assertEqual(len(patterns),1)
        self.assertEqual(patterns[0]['payload']['coverage']['checked_stencil_count'],3)
        self.assertEqual(len(patterns[0]['payload']['parameter_domain']['tested_points']),2)
        self.assertEqual(miner.audit['deduplication']['raw_rows'],6)

    def test_parameter_finite_points_reuse_only_saved_configs(self):
        def sensitivity(r):
            coverage=copy.deepcopy(r['coverage'])
            r['property_type']='parameter_sensitivity'
            r['tested_parameter_domain']['varying_axes']=['capacity']
            r['metadata'].update(underlying_property='monotonicity',detector_options={'axis':1,'direction':'nonincreasing'},
                per_experiment_results=[{'experiment_id':c['experiment_id'],'status':'violated','checked_stencils':3,
                    'coverage':coverage} for c in r['tested_experiments']])
        path,reports=self.fixture([sensitivity],replicate=True)
        _,patterns=self.mine(path,varying_axes=['capacity'])
        self.assertEqual(len(patterns),1)
        domain=patterns[0]['payload']['parameter_domain']
        self.assertEqual(len(domain['tested_points']),2)
        self.assertEqual(domain['domain_kind'],'finite_tested_points')
        self.assertIsNone(domain['proposed_domain'])
        self.assertFalse(domain['extrapolation']['proposed'])

    def test_actual_epsilon_action_quantifiers_do_not_become_strict(self):
        def threshold(r):
            row=r['difference_values'][0]
            exp=json.loads(Path(r['tested_experiments'][0]['source']['record_path']).read_text(encoding='utf-8'))
            capacity=exp['parameter_set']['capacity']
            actions=[(a,b) for a in range(capacity+1) for b in range(capacity+1-a)]
            witnesses=[]
            for state,value in zip(row['states'],row['values']):
                q={a:value+(0. if a==(0,0) else 1.) for a in actions}
                if state==row['states'][0] and (0,1) in q:
                    q[(0,1)]=value+5e-10  # epsilon optimum which is NOT float-strict
                # Hand-labelled saved witnesses, not recomputed Q-values.
                witnesses.append(action_row(row['period'],state,q,r['tolerance'],r['tolerance'],value,[0,0]))
            row.update(action_values=witnesses,difference=0.,status='holds_on_tested_domain',
                       inequality='all numerical optimal response differences <= 0')
            row.pop('coefficients'); row.pop('step')
            r.update(property_type='threshold_structure',difference_values=[row])
            r['metadata'].update(mode='own_order')
        path,_=self.fixture([threshold])
        miner,patterns=self.mine(path)
        ast=patterns[0]['payload']['formal_ast']
        self.assertIsNotNone(ast,miner.audit)
        keys={s['semantic_key'] for s in ast['symbols'] if s['kind']=='function'}
        self.assertEqual(keys,{'inventory.optimal_actions.epsilon.v1'})
        self.assertNotIn('Exists',json.dumps(ast))

    def test_supermodularity_support_on_actual_square(self):
        def change(r):
            r['property_type']='supermodularity'
            r['difference_values'][0].update(inequality='difference >= -tolerance',status='holds_on_tested_domain')
        path,_=self.fixture([change],property_id='9cd1d300-e092-4d3a-abdb-59839cbcb839')
        _,patterns=self.mine(path)
        self.assertEqual(patterns[0]['payload']['evidence_status'],'observed_support')
        self.assertIsNotNone(patterns[0]['payload']['formal_ast'])

    def test_different_real_models_are_separate_even_with_same_property(self):
        request,first,path=copied_case(self.root/'first')
        other,second,other_path=copied_case(self.root/'second',property_id='9cd1d300-e092-4d3a-abdb-59839cbcb839')
        row=second['difference_values'][0]
        row.update(states=row['states'][:2],values=row['values'][:2],coefficients=[-1,1],
                   difference=-1.25,inequality='difference <= tolerance',status='holds_on_tested_domain')
        second.update(property_type='monotonicity',tested_state_count=2,status='holds_on_tested_domain',counterexamples=[])
        second['metadata'].update(axis=0,direction='nonincreasing')
        second['coverage'].update(missing_stencils=0,missing_stencil_examples=[])
        path.with_name(second['property_id']+'.json').write_text(json.dumps(second),encoding='utf-8')
        request['property_ids'].append(second['property_id'])
        request['experiments_roots']+=other['experiments_roots']
        request['approved_source_roots']=[str(self.root.resolve())]
        closed=EvidenceClosureService().collect(request)
        _,patterns=self.mine(closed['bundle_path'])
        self.assertEqual(len(patterns),2)
        self.assertTrue(all(len(p['payload']['model_scope']['model_hashes'])==1 for p in patterns))
        self.assertEqual(len({p['payload']['model_scope']['model_hashes'][0] for p in patterns}),2)

    def test_changed_bundle_after_revalidation_cannot_be_used(self):
        from unittest.mock import patch
        service=EvidenceClosureService()
        checked=service.revalidate(BUNDLES[0]); checked['bundle_content_sha256']='0'*64
        with patch.object(EvidenceClosureService,'revalidate',return_value=checked):
            with self.assertRaises(ValueError): MathematicalPatternMiner().mine(BUNDLES[0],{})

    def test_schema_rejects_malformed_ast_even_after_rehash(self):
        path,_=self.fixture([lambda r:None])
        _,patterns=self.mine(path)
        bad=patterns[0]
        bad['payload']['formal_ast']['expression']['body']={'node_type':'RunPython','code':'pass'}
        bad['payload']['pattern_fingerprint']=canonical_hash({k:v for k,v in bad['payload'].items() if k not in {'pattern_id','pattern_fingerprint'}})
        bad['content_sha256']=canonical_hash({k:v for k,v in bad.items() if k!='content_sha256'})
        with self.assertRaises(ValueError): PatternCandidate.from_dict(bad)

    def test_metadata_mismatch_cannot_be_guessed_from_formula(self):
        report = {'property_type':'monotonicity', 'metadata':{'axis':1}, 'difference_values':[], 'coverage':{}}
        self.assertEqual(map_property(report)['status'], 'unsupported')

    def test_parameter_sensitivity_requires_explicit_axes_and_no_extrapolation(self):
        report = {'property_type':'parameter_sensitivity', 'metadata':{'underlying_property':'monotonicity',
                  'detector_options':{'axis':0,'direction':'nonincreasing'}},
                  'tested_parameter_domain':{'varying_axes':['capacity']}, 'difference_values':[], 'coverage':{}}
        self.assertEqual(map_property(report, varying_axes=[])['status'], 'unsupported')
        mapped = map_property(report, varying_axes=['capacity'])
        self.assertEqual(mapped['property_type'], 'parameter_sensitivity')
        self.assertEqual(mapped['varying_axes'], ['capacity'])
        self.assertFalse(mapped['extrapolation'])

    def test_threshold_all_epsilon_never_promotes_line_local_exists_or_strict(self):
        base = {'property_type':'threshold_structure', 'metadata':{'axis':0,'mode':'own_order',
                'monotone_selection_diagnostics':[{'exists_on_observed_line':True}]},
                'difference_values':[], 'coverage':{}}
        mapped = map_property(base)
        self.assertEqual(mapped['quantifier'], 'forall')
        self.assertEqual(mapped['action_semantics'], 'epsilon')
        base['metadata']['action_set_semantics'] = 'strict'
        self.assertEqual(map_property(base)['status'], 'unsupported')

    def test_unsafe_ast_mapping_remains_null_and_not_generator_eligible(self):
        path, _ = self.fixture([lambda r: r['metadata'].update(axis=0)])
        miner, patterns = self.mine(path)
        self.assertIsNone(patterns[0]['payload']['formal_ast'])
        self.assertFalse(miner.audit['groups'][0]['generator_eligible'])

    def test_fingerprint_contract_and_repeatability(self):
        path, _ = self.fixture([lambda r: None])
        _, first = self.mine(path)
        _, second = self.mine(path)
        a, b = first[0]['payload'], second[0]['payload']
        self.assertEqual(a['pattern_fingerprint'], b['pattern_fingerprint'])
        self.assertEqual(a['pattern_fingerprint'], canonical_hash({k:v for k,v in a.items() if k not in {'pattern_id','pattern_fingerprint'}}))
        self.assertNotEqual(first[0]['record_id'], second[0]['record_id'])
        broken = copy.deepcopy(first[0]); broken['payload']['formal_verification'] = True
        broken['content_sha256'] = canonical_hash({k:v for k,v in broken.items() if k!='content_sha256'})
        with self.assertRaises(ValueError):
            PatternCandidate.from_dict(broken)

    def test_unvalidated_dictionary_cannot_enter_miner(self):
        with self.assertRaises(ValueError):
            MathematicalPatternMiner().mine({'payload':{}}, {})

    def test_two_real_bundles_read_only_and_counterexample_closure(self):
        before = {p:p.read_bytes() for p in BUNDLES}
        for path in BUNDLES:
            miner, patterns = self.mine(path)
            self.assertEqual(len(patterns), 1)
            self.assertEqual(patterns[0]['payload']['evidence_status'], 'observed_conflict')
            self.assertEqual(len(patterns[0]['payload']['counterexample_refs']), 1)
            self.assertFalse(patterns[0]['payload']['formal_verification'])
            self.assertIsNotNone(patterns[0]['payload']['formal_ast'])
        self.assertTrue(all(p.read_bytes()==raw for p,raw in before.items()))

    def test_cli_exclusive_output_and_old_commands_remain(self):
        out = self.root/'patterns'
        command = [sys.executable,'-m','or_discovery.conjectures','patterns','mine','--bundle',str(BUNDLES[0]),'--output-root',str(out)]
        first = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        saved = list((out/'patterns').glob('*.json'))
        self.assertEqual(len(saved), 1)
        raw = saved[0].read_bytes()
        self.assertTrue((out/'audits/pattern-mining-audit.json').is_file())
        self.assertTrue((out/'verification.json').is_file())
        self.assertEqual(subprocess.run(command,capture_output=True).returncode, 2)
        self.assertEqual(saved[0].read_bytes(), raw)

