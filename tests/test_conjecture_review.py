"""Phase 3 known-result tests; synthetic decisions are explicitly test-only."""
import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from unittest.mock import patch

from tests.helpers import FileTestCase
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.generation_models import candidate_hash, render_ast, record_ref
from or_discovery.conjectures.registry import ConjectureRegistry
from or_discovery.conjectures.workflow import ConjectureWorkflow
from or_discovery.conjectures.mocks import ConjectureMockAdapter
from or_discovery.llm import LLMResponse
from or_discovery.conjectures.critic import ConjectureCritic, CriticContext
from or_discovery.conjectures.review_models import CriticReport
from or_discovery.conjectures.review_registry import ReviewRegistry
from or_discovery.conjectures.review import ReviewService

ROOT=Path(__file__).resolve().parents[1]
DELIVERED=json.loads((ROOT/'validation/m4-4-phase-2/verification.json').read_text(encoding='utf-8'))
CASES=DELIVERED['acceptance']['primary_cases']
ORIGINAL_DB=Path(DELIVERED['acceptance']['registry_path'])
PROJECT=CASES[0]['project_id']
APPROVED=[ROOT/'validation/milestone-4-3-implementation/cli-demo-accepted/properties',
          ROOT/'validation/milestone-4-implementation/cli-demo']
REVIEWER={'reviewer_id':'TEST_REVIEWER_SIMULATED','display_name':'TEST ONLY simulated reviewer',
          'authentication':'local_assertion','identity_evidence':None}


def variant(candidate,edit):
    obj=copy.deepcopy(candidate); edit(obj['payload'])
    obj['payload']['candidate_content_hash']=candidate_hash(obj['payload'])
    obj['content_sha256']=v.canonical_hash({k:x for k,x in obj.items() if k!='content_sha256'})
    return obj


def original(case=0):
    return ConjectureRegistry(ORIGINAL_DB,create=False).get_candidate(PROJECT,CASES[case]['conjecture_id'])


def context(case=0,current=True):
    registry=ConjectureRegistry(ORIGINAL_DB,create=False); obj=original(case)
    patterns=[registry.get_record(PROJECT,ref) for ref in obj['payload']['pattern_refs']]
    return CriticContext.load(CASES[case]['bundle_path'],patterns,approved_source_roots=APPROVED if current else ())


class CriticTests(FileTestCase):
    def evaluate(self,obj=None,ctx=None):
        result=ConjectureCritic().evaluate(obj or original(),ctx or context())
        CriticReport.from_dict(result['report'])
        self.assertEqual(len(result['report']['payload']['checks']),9)
        self.assertFalse(result['report']['payload']['formal_verification'])
        return result

    def test_real_forall_counterexample_conflicts_and_retains_ref(self):
        for i in (0,1):
            with self.subTest(case=i):
                before=original(i); result=self.evaluate(before,context(i))
                p=result['report']['payload']
                self.assertEqual(p['checks']['counterexample_conflict']['status'],'fail')
                self.assertEqual(p['verdict'],'reject')
                refs={r for f in p['findings'] for r in f['evidence_ref_ids']}
                self.assertTrue(set(CASES[i]['counterexample_refs'])<=refs)
                self.assertEqual(before['payload']['contradicting_evidence'],original(i)['payload']['contradicting_evidence'])

    def test_exists_not_refuted_by_one_bad_stencil_when_good_one_exists(self):
        def edit(p):
            p['formal_ast']['expression']['node_type']='Exists'
            p['variables'],p['quantifiers'],p['conclusion']=__import__('or_discovery.conjectures.generation_models',fromlist=['projections']).projections(p['formal_ast'])
            p['mathematical_statement']=render_ast(p['formal_ast'])
            p['natural_language']='Unproved conjecture on the listed finite domain: '+p['mathematical_statement']
        result=self.evaluate(variant(original(),edit))
        self.assertEqual(result['report']['payload']['checks']['counterexample_conflict']['status'],'pass')
        self.assertEqual(result['report']['payload']['verdict'],'pass_with_limits',result)

    def test_out_of_scope_witness_not_falsely_called_a_counterexample(self):
        def edit(p):
            ast=p['formal_ast']; root=ast['expression']; clauses=root['body']['operands']
            bad=None
            for clause in clauses:
                states=[n for _,n in __import__('or_discovery.conjectures.generation_models',fromlist=['walk']).walk(clause) if n['node_type']=='FunctionApplication']
                if any(n['arguments'][1]['items'][1].get('value')=='2' for n in states):
                    bad=clause['antecedent']['right']['value']
            self.assertIsNotNone(bad)
            root['domain']['elements']=[n for n in root['domain']['elements'] if n['value']!=bad]
            from or_discovery.conjectures.generation_models import projections
            p['variables'],p['quantifiers'],p['conclusion']=projections(ast)
            p['mathematical_statement']=render_ast(ast)
            p['natural_language']='Unproved conjecture on the listed finite domain: '+p['mathematical_statement']
        p=self.evaluate(variant(original(),edit))['report']['payload']
        self.assertNotEqual(p['checks']['counterexample_conflict']['status'],'fail')
        self.assertTrue(any(f['code']=='witness_outside_candidate_domain' for f in p['findings']))

    def test_global_claim_and_proof_claim_are_blocked(self):
        obj=variant(original(),lambda p:p.update(natural_language='This is a proved theorem for all real parameter values, not just the finite observations.'))
        result=self.evaluate(obj)
        self.assertEqual(result['report']['payload']['checks']['coverage_and_precision']['status'],'fail')
        self.assertEqual(result['report']['payload']['verdict'],'reject')

    def test_explicit_negation_is_not_misreported_as_a_proof_or_global_claim(self):
        obj=variant(original(),lambda p:p.update(natural_language='This is not formally verified and is not a proved theorem. Finite samples do not establish all parameter values.'))
        codes={f['code'] for f in self.evaluate(obj)['report']['payload']['findings']}
        self.assertNotIn('unverified_proof_or_verification_claim',codes)
        self.assertNotIn('finite_evidence_overgeneralized',codes)

    def test_natural_language_exists_disagrees_with_forall(self):
        obj=variant(original(),lambda p:p.update(natural_language='There exists a checked stencil satisfying the predicate.'))
        result=self.evaluate(obj)
        self.assertEqual(result['report']['payload']['checks']['mathematical_expression']['status'],'fail')

    def test_uncontrolled_prose_is_inconclusive_not_auto_verified(self):
        p=self.evaluate()['report']['payload']
        self.assertEqual(p['checks']['mathematical_expression']['status'],'inconclusive')

    def test_quantifier_projection_mismatch_is_found(self):
        obj=variant(original(),lambda p:p['quantifiers'][0].update(quantifier='Exists'))
        p=self.evaluate(obj)['report']['payload']
        self.assertEqual(p['checks']['quantifiers']['status'],'fail')

    def test_missing_ast_returns_findings_instead_of_crashing(self):
        obj=variant(original(),lambda p:p.update(formal_ast=None))
        p=self.evaluate(obj)['report']['payload']
        self.assertEqual(p['checks']['structure']['status'],'fail')

    def test_wrong_kind_model_reference_is_rejected_without_a_crash(self):
        ctx=context(); rid=next(r for r,vv in ctx.refs.items() if vv['kind']=='property_report')
        obj=variant(original(),lambda p:p['model_scope'].update(configuration_refs=[rid]))
        p=self.evaluate(obj,ctx)['report']['payload']
        self.assertEqual(p['checks']['model_compatibility']['status'],'fail')

    def test_missing_model_assumption_is_not_passed(self):
        ctx=context(); rid=original()['payload']['model_scope']['configuration_refs'][0]
        ctx.sources[rid]=copy.deepcopy(ctx.sources[rid]); ctx.sources[rid]['model_description']['assumptions'].pop('independent_products')
        p=self.evaluate(ctx=ctx)['report']['payload']
        self.assertNotEqual(p['checks']['assumption_completeness']['status'],'pass')

    def test_unknown_theorem_reference_and_lean_verification_claim_rejected(self):
        def edit(p):
            p['related_theorems']=[{'graph_ref_id':'e:'+'0'*64}]
            p['natural_language']='The Lean static index formally verified this theorem.'
        p=self.evaluate(variant(original(),edit))['report']['payload']
        self.assertEqual(p['checks']['evidence_consistency']['status'],'fail')
        self.assertTrue(any('verification' in f['code'] or 'theorem' in f['code'] for f in p['findings']))

    def test_snapshot_only_freshness_is_inconclusive_and_score_not_truth_probability(self):
        result=self.evaluate(ctx=context(current=False))
        self.assertEqual(result['report']['payload']['checks']['provenance_and_freshness']['status'],'inconclusive')
        self.assertEqual(result['quality']['score_interpretation'],'rule_completeness_not_probability_of_truth')
        self.assertLessEqual(result['quality']['score'],39)


class ReviewTests(FileTestCase):
    def migrated(self): return ReviewRegistry.migrate(ORIGINAL_DB,self.root/'review-v2.sqlite3')

    def reviewed(self,reg=None):
        reg=reg or self.migrated(); service=ReviewService(reg)
        result=service.critic(PROJECT,CASES[0]['conjecture_id'],bundle_path=CASES[0]['bundle_path'],
            approved_source_roots=APPROVED,expected_sequence=3,idempotency_key='test-critic')
        return reg,service,result

    def decide(self,service,critic,decision='request_changes',**kwargs):
        obj=critic['candidate']; p=obj['payload']
        args=dict(critic_ref=record_ref(critic['report']),expected_candidate_hash=p['candidate_content_hash'],
            expected_sequence=p['as_of_event_seq'],decision=decision,reviewer=REVIEWER,comments='TEST ONLY review decision.',
            requested_changes=[{'path':'/natural_language','comment':'Use explicit finite-domain mathematical wording.'}] if decision=='request_changes' else [],
            acknowledgement='numerical_evidence_is_not_proof',bundle_path=CASES[0]['bundle_path'],approved_source_roots=APPROVED,
            idempotency_key='test-'+decision)
        args.update(kwargs)
        return service.decide(PROJECT,p['conjecture_id'],**args)

    def test_migration_preserves_source_database_and_old_projection(self):
        before=ORIGINAL_DB.read_bytes(); reg=self.migrated()
        self.assertEqual(ORIGINAL_DB.read_bytes(),before)
        candidate=reg.get_candidate(PROJECT,CASES[0]['conjecture_id'])
        self.assertEqual(candidate['payload']['status'],'schema_validated')
        with self.assertRaises((ValueError,OSError)): ReviewRegistry.migrate(ORIGINAL_DB,reg.path)

    def test_critic_and_quality_persist_without_editing_body_or_counterexamples(self):
        reg,service,result=self.reviewed(); old=original()['payload']; new=result['candidate']['payload']
        self.assertEqual(new['status'],'critic_reviewed')
        self.assertEqual(new['candidate_content_hash'],old['candidate_content_hash'])
        self.assertEqual(new['contradicting_evidence'],old['contradicting_evidence'])
        self.assertEqual(ReviewRegistry(reg.path).latest_critic(PROJECT,new['conjecture_id'])['report'],result['report'])

    def test_blocking_conflicts_cannot_be_human_accepted(self):
        reg,service,result=self.reviewed()
        with self.assertRaises(ValueError): self.decide(service,result,'accept')
        self.assertEqual(reg.get_candidate(PROJECT,CASES[0]['conjecture_id'])['payload']['status'],'critic_reviewed')

    def test_human_reject_and_request_changes_are_distinct(self):
        reg,service,result=self.reviewed()
        request=self.decide(service,result,'request_changes')
        self.assertEqual(request['candidate']['payload']['status'],'critic_reviewed')
        self.assertEqual(request['review']['payload']['decision'],'request_changes')
        rejected=self.decide(service,result,'reject')
        self.assertEqual(rejected['candidate']['payload']['status'],'rejected')
        self.assertEqual(rejected['candidate']['payload']['contradicting_evidence'],original()['payload']['contradicting_evidence'])

    def test_idempotency_same_command_and_conflicting_key(self):
        reg,service,result=self.reviewed()
        one=self.decide(service,result); two=self.decide(service,result)
        self.assertEqual(one['review'],two['review'])
        with self.assertRaises(ValueError): self.decide(service,result,comments='Different command with the same key.')

    def test_wrong_hash_stale_sequence_and_wrong_critic_rejected(self):
        reg,service,result=self.reviewed()
        for change in ({'expected_candidate_hash':'0'*64},{'expected_sequence':3},
                       {'critic_ref':{'record_type':'conjecture_critic_report','record_id':CASES[1]['conjecture_id'],'content_sha256':'0'*64}}):
            with self.subTest(change=change),self.assertRaises(ValueError): self.decide(service,result,**change)

    def test_unauthenticated_reviewer_cannot_claim_verified_identity(self):
        reg,service,result=self.reviewed(); fake={**REVIEWER,'authentication':'verified_identity'}
        with self.assertRaises(ValueError): self.decide(service,result,reviewer=fake)

    def test_missing_acknowledgement_and_proof_handoff_rejected(self):
        reg,service,result=self.reviewed()
        with self.assertRaises(ValueError): self.decide(service,result,acknowledgement='proved')
        with self.assertRaises(ValueError): self.decide(service,result,scope='proof_handoff')

    def test_test_only_positive_exists_candidate_can_be_accepted_for_testing(self):
        class Fixture:
            def complete(self,messages):
                response=ConjectureMockAdapter().complete(messages); obj=json.loads(response.content)
                p=obj['proposals'][0]; p['formal_ast']['expression']['node_type']='Exists'
                p['natural_language']='Unproved conjecture on the listed finite domain: '+render_ast(p['formal_ast'])
                return LLMResponse(json.dumps(obj),'test-fixture','mock')
        p2=ConjectureRegistry(self.root/'fixture-v1.sqlite3')
        generated=ConjectureWorkflow(p2,adapter=Fixture()).generate(bundle_path=CASES[0]['bundle_path'],
            pattern_paths=[CASES[0]['pattern_path']],research_question='TEST ONLY finite existential review fixture.',output_root=self.root/'fixture-generation')
        cid=generated['candidates'][0]['payload']['conjecture_id']
        reg=ReviewRegistry.migrate(p2.path,self.root/'fixture-v2.sqlite3'); service=ReviewService(reg)
        result=service.critic(PROJECT,cid,bundle_path=CASES[0]['bundle_path'],approved_source_roots=APPROVED,
            expected_sequence=3,idempotency_key='fixture-critic')
        self.assertEqual(result['report']['payload']['verdict'],'pass_with_limits',result)
        accepted=self.decide(service,result,'accept')
        self.assertEqual(accepted['candidate']['payload']['status'],'human_reviewed')
        self.assertEqual(accepted['review']['payload']['scope'],'review_for_testing')
        self.assertFalse(accepted['candidate']['payload']['formal_verification'])

    def test_review_cli_help_and_old_generation_cli_remain(self):
        for args in (['-m','or_discovery.conjectures.review','--help'],['-m','or_discovery.conjectures.generation','--help']):
            result=subprocess.run([sys.executable,*args],capture_output=True,text=True,encoding='utf-8')
            self.assertEqual(result.returncode,0,result.stderr)

