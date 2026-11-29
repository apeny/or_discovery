import json
from pathlib import Path
import unittest

from tests.helpers import FileTestCase
from tests.task_run_fixtures import profile
from or_discovery.task_runs.ledger import TaskLedger
from or_discovery.task_runs.steps import TaskRunner
from or_discovery.task_runs.report import TaskReporter
from or_discovery.proof_preparation.packages import load_package

ROOT=Path(__file__).resolve().parents[1]
ENVIRONMENT=ROOT/'validation/m4-5/lean-environment-final/environment.json'


@unittest.skipUnless(ENVIRONMENT.is_file(),'Existing pinned Lean environment optional; never installed.')
class TaskNativeVerificationTests(FileTestCase):
    def test_managed_manual_return_reuses_actual_lean_success_and_failure_without_real_proof_promotion(self):
        data=json.loads((ROOT/'validation/m4-7/acceptance.json').read_text(encoding='utf-8'))
        package=data['isolated_source']['path'];loaded=load_package(package);project=loaded['manifest']['project_id']
        good=ROOT/'validation/m4-7/TEST_ONLY-returned.lean'
        bad=self.write('inputs/wrong.lean','theorem '+loaded['task']['theorem_name']+' : '+loaded['task']['goal']+' := by\n  decide\n')
        ledger=TaskLedger.initialize(self.root/'ledger.sqlite3');runner=TaskRunner(ledger)
        workflow=profile(('proof_handoff','required',[],'proof.dispatch',None),('proof_receive','required',['proof_handoff'],'proof.receive',None),
            ('lean_verification','required',['proof_receive'],'proof.collect',None),('finalization','required',['lean_verification'],'task.finalize',None))
        for label,proof,expected in [('good',good,'proof_kernel_verified'),('bad',bad,'proof_compile_failed')]:
            task=ledger.create_task(project_id=project,task_type='isolated_lean_handoff',task_title='TEST ONLY managed '+label,
                research_question='Verify actual Lean without agents or real research promotion.',workflow_profile=workflow,
                source_roots=[str(ROOT),str(self.root)],output_root=str(self.root/'outputs'),config={},fixture_only=True,idempotency_key=label)
            tid=task['task_run_id']
            dispatched=runner.run(project,tid,'proof_handoff',parameters={'package_path':package,'backend':'archon'},idempotency_key='dispatch')
            self.assertEqual(dispatched['step']['status'],'completed',dispatched)
            self.assertEqual(dispatched['task']['execution_status'],'waiting_for_human')
            job=dispatched['result']['job_path']
            receipt=runner.run(project,tid,'proof_receive',parameters={'job_path':job,'proof_path':str(proof)},idempotency_key='receive')
            self.assertEqual(receipt['step']['status'],'completed',receipt)
            verified=runner.run(project,tid,'lean_verification',parameters={'job_path':job,'environment_path':str(ENVIRONMENT)},idempotency_key='collect')
            self.assertEqual(verified['result']['status'] if 'result' in verified else ledger.get(project,tid)['formal_status'],expected if 'result' in verified else 'proof_failed',verified)
            state=ledger.get(project,tid);self.assertFalse(state['formal_verification']);self.assertNotEqual(state['formal_status'],'kernel_verified')
            if expected=='proof_kernel_verified':
                self.assertEqual(verified['step']['status'],'completed',verified)
                self.assertEqual(verified['result']['verification_scope'],'isolated_test_fixture')
                final=TaskReporter(ledger).finalize(project,tid,idempotency_key='finish')
            else:
                self.assertEqual(verified['step']['status'],'failed',verified)
                final=TaskReporter(ledger).finalize(project,tid,outcome='failed',idempotency_key='finish')
            self.assertTrue(ledger.verify(project,tid)['valid'],final)
