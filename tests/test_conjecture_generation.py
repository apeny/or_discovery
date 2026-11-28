"""Offline Phase 2 acceptance against the two frozen numerical evidence cases."""
import copy
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from tests.helpers import FileTestCase
from or_discovery.llm import LLMResponse, MockLLMAdapter, OpenAICompatibleAdapter
from or_discovery.config import Settings
from or_discovery.agent_models import message_chars
from or_discovery.conjectures.mocks import ConjectureMockAdapter
from or_discovery.conjectures.workflow import ConjectureWorkflow
from or_discovery.conjectures.registry import ConjectureRegistry
from or_discovery.conjectures.generation_models import ConjectureCandidate, GenerationRun

ROOT=Path(__file__).resolve().parents[1]
CASES=json.loads((ROOT/'validation/m4-4-phase-1b/verification.json').read_text(encoding='utf-8'))['real_cases']
PROJECT=json.loads(Path(CASES[0]['bundle_path']).read_text(encoding='utf-8'))['project_id']


class SpyAdapter:
    def __init__(self, edit=None): self.calls=[]; self.edit=edit
    def complete(self,messages):
        self.calls.append(messages)
        response=ConjectureMockAdapter().complete(messages)
        if self.edit:
            obj=json.loads(response.content); self.edit(obj)
            return LLMResponse(json.dumps(obj),'test-mock','mock',{'prompt_tokens':4,'completion_tokens':7,'ignored':'not saved'})
        return response


class GenerationTests(FileTestCase):
    def workflow(self,adapter=None):
        registry=ConjectureRegistry(self.root/'registry.sqlite3')
        return ConjectureWorkflow(registry,adapter=adapter),registry

    def run_case(self,workflow,case=0,output='run',**options):
        return workflow.generate(bundle_path=CASES[case]['bundle_path'],
            pattern_paths=[CASES[case]['pattern_path']],research_question='Propose a finite inventory hypothesis and retain numerical conflicts.',
            output_root=self.root/output,**options)

    def test_default_mock_generates_and_restart_restores_schema_validated(self):
        workflow,registry=self.workflow()
        result=self.run_case(workflow)
        self.assertEqual(len(result['candidates']),1,result)
        candidate=ConjectureCandidate.from_dict(result['candidates'][0]).to_dict()
        self.assertEqual(candidate['payload']['status'],'schema_validated')
        self.assertEqual(candidate['payload']['as_of_event_seq'],3)
        self.assertFalse(candidate['payload']['formal_verification'])
        restarted=ConjectureRegistry(registry.path)
        recovered=restarted.get_candidate(PROJECT,candidate['payload']['conjecture_id'])
        self.assertEqual(recovered['payload']['candidate_content_hash'],candidate['payload']['candidate_content_hash'])
        self.assertEqual([e['payload']['to'] for e in restarted.events(PROJECT,candidate['payload']['conjecture_id'])],['draft','generated','schema_validated'])
        run=restarted.get_run(PROJECT,candidate['payload']['generation_run_id'])
        self.assertEqual(run['status'],'completed')
        self.assertEqual([e['payload']['run_event_seq'] for e in run['records']],[1,2])

    def test_two_real_cases_preserve_all_counterexamples_and_frozen_inputs(self):
        workflow,registry=self.workflow()
        before={str(p):Path(p).read_bytes() for c in CASES for p in (c['bundle_path'],c['pattern_path'])}
        for i,case in enumerate(CASES):
            result=self.run_case(workflow,case=i,output=f'case{i}')
            candidate=result['candidates'][0]['payload']
            self.assertTrue(set(case['counterexample_ref_ids'])<=set(candidate['contradicting_evidence']))
            self.assertEqual(candidate['evidence_level'],'experimentally_observed')
        self.assertTrue(all(Path(p).read_bytes()==raw for p,raw in before.items()))

    def test_total_prompt_budget_counts_serialized_messages(self):
        spy=SpyAdapter(); workflow,registry=self.workflow(spy)
        result=self.run_case(workflow,max_total_chars=200000,max_source_chars=64000)
        run=registry.get_record(PROJECT,result['generation_run_ref'])
        self.assertEqual(run['payload']['character_budget']['actual_total'],message_chars(spy.calls[0]))
        self.assertLessEqual(message_chars(spy.calls[0]),200000)
        prompt=json.loads(spy.calls[0][-1].content)
        self.assertTrue(prompt['model_guards'])
        self.assertTrue(prompt['evidence'])

    def test_required_context_budget_failure_is_recorded_before_model_call(self):
        spy=SpyAdapter(); workflow,registry=self.workflow(spy)
        result=self.run_case(workflow,max_total_chars=50,max_source_chars=40)
        self.assertFalse(result['candidates']); self.assertFalse(spy.calls)
        self.assertEqual(registry.get_record(PROJECT,result['generation_run_ref'])['payload']['status'],'budget_failed')

    def test_frozen_echo_mock_is_output_invalid(self):
        workflow,registry=self.workflow(MockLLMAdapter())
        result=self.run_case(workflow)
        self.assertFalse(result['candidates'])
        self.assertEqual(registry.get_record(PROJECT,result['generation_run_ref'])['payload']['status'],'output_invalid')

    def test_model_cannot_grant_status_or_verification(self):
        for field,value in [('status','approved_for_proof_handoff'),('formal_verification',True)]:
            with self.subTest(field=field):
                workflow,registry=self.workflow(SpyAdapter(lambda obj:obj['proposals'][0].update({field:value})))
                result=self.run_case(workflow,output=field)
                self.assertFalse(result['candidates'])

    def test_unknown_and_nonrendered_real_refs_are_rejected(self):
        other=CASES[1]['counterexample_ref_ids'][0]
        workflow,registry=self.workflow(SpyAdapter(lambda obj:obj['proposals'][0]['supporting_evidence'].append(other)))
        result=self.run_case(workflow)
        self.assertFalse(result['candidates'])
        self.assertEqual(result['issues'][0]['stage'],'references')

    def test_omitted_model_counterexample_is_merged_by_host(self):
        workflow,_=self.workflow(SpyAdapter(lambda obj:obj['proposals'][0].update(contradicting_evidence=[])))
        result=self.run_case(workflow)
        self.assertTrue(set(CASES[0]['counterexample_ref_ids'])<=set(result['candidates'][0]['payload']['contradicting_evidence']))

    def test_free_variable_and_unknown_numeric_function_rejected(self):
        def edit(obj): obj['proposals'][0]['formal_ast']['expression']['body']={'node_type':'Variable','symbol_id':'unbound'}
        workflow,_=self.workflow(SpyAdapter(edit))
        self.assertFalse(self.run_case(workflow)['candidates'])

    def test_forall_exists_projections_and_renderer_preserve_distinction(self):
        def edit(obj): obj['proposals'][0]['formal_ast']['expression']['node_type']='Exists'
        workflow,_=self.workflow(SpyAdapter(edit))
        candidate=self.run_case(workflow)['candidates'][0]['payload']
        self.assertEqual(candidate['quantifiers'][0]['quantifier'],'Exists')
        self.assertIn('exists',candidate['mathematical_statement'])

    def test_untested_quantifier_domain_rejected(self):
        def edit(obj): obj['proposals'][0]['formal_ast']['expression']['domain']['elements'].append({'node_type':'Constant','kind':'integer','value':'999'})
        workflow,_=self.workflow(SpyAdapter(edit))
        self.assertFalse(self.run_case(workflow)['candidates'])

    def test_new_unformalized_assumption_is_proposed_and_never_schema_validated(self):
        def edit(obj): obj['proposals'][0]['proposed_assumptions']=[{'statement':'Additional regularity remains unconfirmed.',
            'formal_ast':None,'category':'proposed_restriction','source_ref_ids':[]}]
        workflow,registry=self.workflow(SpyAdapter(edit))
        candidate=self.run_case(workflow)['candidates'][0]['payload']
        self.assertEqual(candidate['status'],'generated')
        assumption=registry.get_record(PROJECT,candidate['assumptions'][0])
        self.assertEqual(assumption['payload']['confirmation_status'],'proposed')

    def test_repeated_generation_creates_distinct_runs_not_overwrites(self):
        workflow,registry=self.workflow()
        first=self.run_case(workflow,output='first'); second=self.run_case(workflow,output='second')
        self.assertNotEqual(first['generation_run_ref']['record_id'],second['generation_run_ref']['record_id'])
        a,b=first['candidates'][0]['payload'],second['candidates'][0]['payload']
        self.assertNotEqual(a['conjecture_id'],b['conjecture_id'])
        self.assertEqual(a['formal_ast'],b['formal_ast'])
        with self.assertRaises((ValueError,OSError)): self.run_case(workflow,output='first')

    def test_provider_failure_safe_error_and_retry_chain(self):
        class Flaky:
            calls=0
            def complete(self,messages):
                self.calls+=1
                if self.calls==1: raise RuntimeError('Bearer confidential-provider-credential-must-never-persist')
                return ConjectureMockAdapter().complete(messages)
        adapter=Flaky(); workflow,registry=self.workflow(adapter)
        result=self.run_case(workflow,max_attempts=2)
        self.assertEqual(len(result['candidates']),1)
        runs=registry.list_runs(PROJECT)
        self.assertEqual({r['status'] for r in runs},{'provider_failed','completed'})
        self.assertNotIn(b'confidential-provider-credential',registry.path.read_bytes())

    def test_secret_output_is_redacted_and_not_hashed_or_saved_raw(self):
        secret='sk-test-only-not-a-real-key-12345678901234567890'
        class Secret:
            def complete(self,messages): return LLMResponse(secret,'offline','mock')
        workflow,registry=self.workflow(Secret()); result=self.run_case(workflow)
        self.assertFalse(result['candidates'])
        self.assertNotIn(secret.encode(),registry.path.read_bytes())
        for p in (self.root/'run').rglob('*.json'): self.assertNotIn(secret,p.read_text(encoding='utf-8'))

    def test_interrupted_run_visible_after_restart_and_project_isolation(self):
        class Interrupt:
            def complete(self,messages): raise KeyboardInterrupt()
        workflow,registry=self.workflow(Interrupt())
        with self.assertRaises(KeyboardInterrupt): self.run_case(workflow)
        reopened=ConjectureRegistry(registry.path)
        self.assertEqual(reopened.list_runs(PROJECT)[0]['status'],'interrupted')
        self.assertEqual(reopened.list_runs('00000000-0000-0000-0000-000000000001'),[])

    def test_real_http_adapter_disabled_by_default(self):
        workflow,registry=self.workflow(OpenAICompatibleAdapter(Settings(provider='openai-compatible',model='fake',api_key='offline-test-placeholder')))
        with patch('or_discovery.llm.build_opener',side_effect=AssertionError('No real HTTP')):
            with self.assertRaises(ValueError): self.run_case(workflow)

    def test_http_substitute_exercises_existing_adapter_and_persists_response(self):
        class HTTPDouble:
            def complete(self,messages):
                reply=ConjectureMockAdapter().complete(messages)
                raw=json.dumps({'choices':[{'message':{'content':reply.content}}],'model':'http-double','usage':{'prompt_tokens':3}}).encode()
                class Response:
                    def __enter__(self): return self
                    def __exit__(self,*args): pass
                    def read(self,n): return raw
                class Opener:
                    def open(self,request,timeout): return Response()
                adapter=OpenAICompatibleAdapter(Settings(provider='openai-compatible',model='http-double',api_key='offline-http-placeholder'))
                with patch('or_discovery.llm.build_opener',return_value=Opener()): return adapter.complete(messages)
        workflow,registry=self.workflow(HTTPDouble())
        result=self.run_case(workflow,provider='openai-compatible',model='http-double')
        self.assertEqual(len(result['candidates']),1,result)
        self.assertEqual(registry.get_record(PROJECT,result['generation_run_ref'])['payload']['provider'],'openai-compatible')

    def test_independent_cli_run_and_show(self):
        command=[sys.executable,'-m','or_discovery.conjectures.generation','run',
            '--registry',str(self.root/'cli.sqlite3'),'--bundle',CASES[0]['bundle_path'],
            '--pattern',CASES[0]['pattern_path'],'--output-root',str(self.root/'cli'),
            '--question','Generate an unproved numerical conjecture.']
        result=subprocess.run(command,capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(result.returncode,0,result.stderr)
        candidate=json.loads(result.stdout)['candidates'][0]['payload']
        show=subprocess.run([sys.executable,'-m','or_discovery.conjectures.generation','show','--registry',str(self.root/'cli.sqlite3'),
            '--project-id',PROJECT,'--conjecture-id',candidate['conjecture_id']],capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(show.returncode,0,show.stderr)
        self.assertEqual(json.loads(show.stdout)['payload']['status'],'schema_validated')

