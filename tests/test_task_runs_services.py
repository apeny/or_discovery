import json
from pathlib import Path
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.optimization_helpers import inventory_spec
from tests.task_run_fixtures import profile,create
from or_discovery.models import ResearchProject
from or_discovery.task_runs.ledger import TaskLedger
from or_discovery.task_runs.steps import TaskRunner
from or_discovery.task_runs.report import TaskReporter
from or_discovery.task_runs.adapters import RecordInspector
from or_discovery.task_runs.models import STAGES
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]


class TaskServiceBoundaryTests(FileTestCase):
    def setUp(self):super().setUp();self.ledger=TaskLedger.initialize(self.root/'ledger.sqlite3')

    def test_numeric_evidence_pattern_mock_generation_uses_original_services(self):
        project=ResearchProject('TEST ONLY managed numerical pipeline')
        manifest=self.write('inputs/project.json',json.dumps(project.to_dict()))
        configuration=self.write('inputs/model.json',json.dumps(inventory_spec()))
        workflow=profile(('experiment_analysis','required',[],'experiment.run',None),
            ('property_detection','required',['experiment_analysis'],'property.detect',None),
            ('evidence_collection','required',['property_detection'],'evidence.collect',None),
            ('pattern_mining','required',['evidence_collection'],'patterns.mine',None),
            ('conjecture_generation','required',['pattern_mining'],'conjecture.generate',None),
            ('finalization','required',['conjecture_generation'],'task.finalize',None))
        task=self.ledger.create_task(project_id=project.id,task_type='isolated_numerical_pipeline',task_title='TEST ONLY numerical pipeline',
            research_question='Inspect finite numerical monotonicity without proof.',workflow_profile=workflow,
            source_roots=[str(self.root),str(ROOT)],output_root=str(self.root/'outputs'),config={},fixture_only=True,idempotency_key='create')
        runner=TaskRunner(self.ledger);tid=task['task_run_id']
        def run(stage,parameters):
            result=runner.run(project.id,tid,stage,parameters=parameters,idempotency_key=stage)
            self.assertEqual(result['step']['status'],'completed',result);return result
        experiment=run('experiment_analysis',{'configuration_path':str(configuration),'project_manifest_path':str(manifest)})['result']
        report=run('property_detection',{'experiment_path':experiment['path'],'property_type':'monotonicity','detector_config':{'axis':0}})['result']
        request=self.write('inputs/closure.json',json.dumps({'project_id':project.id,'properties_root':str(Path(report['path']).parent.parent),
            'property_ids':[report['property_id']],'experiments_roots':[str(Path(experiment['path']).parent.parent)],
            'approved_source_roots':[str(self.root)],'project_manifest_path':str(manifest),'research_question':'Finite numerical inventory observation.'}))
        bundle=run('evidence_collection',{'request_path':str(request)})['result']['bundle_path']
        mined=run('pattern_mining',{'bundle_path':bundle})['result'];self.assertGreater(mined['pattern_count'],0)
        generated=run('conjecture_generation',{'bundle_path':bundle,'pattern_paths':[mined['patterns'][0]['path']]})['result']
        self.assertEqual(generated['candidate_count'],1)
        stored=self.ledger.get(project.id,tid)
        self.assertEqual(stored['research_status'],'schema_validated');self.assertFalse(stored['formal_verification'])
        final=TaskReporter(self.ledger).finalize(project.id,tid,idempotency_key='finish')
        self.assertTrue(self.ledger.verify(project.id,tid)['valid']);self.assertEqual(final['task']['formal_status'],'not_requested')

    def test_all_twenty_stages_are_declared_without_faking_unexecuted_math(self):
        operation={'task_created':'task.create','input_received':'inputs.validate','input_validation':'inputs.validate',
            'source_snapshot':'inputs.snapshot','evidence_collection':'evidence.collect','experiment_analysis':'experiment.run',
            'property_detection':'property.detect','pattern_mining':'patterns.mine','conjecture_generation':'conjecture.generate',
            'schema_validation':'candidate.validate','critic_review':'critic.evaluate','counterexample_search':'counterexample.search',
            'human_review':'records.inspect','proof_preparation':'proof.prepare','proof_handoff':'proof.dispatch','proof_receive':'proof.receive',
            'lean_verification':'proof.collect','dossier_export':'dossier.export','dossier_verification':'dossier.verify','finalization':'task.finalize'}
        specs=[]
        for name in STAGES:
            requirement='required' if name in {'task_created','finalization'} else 'optional' if name in {'input_received','input_validation'} else 'not_applicable'
            specs.append((name,requirement,[],operation[name],'Not selected in this explicit bookkeeping profile.' if requirement=='not_applicable' else None))
        task=create(self.ledger,self.root,workflow=profile(*specs))
        final=TaskReporter(self.ledger).finalize(task['project_id'],task['task_run_id'],idempotency_key='finish')
        self.assertEqual(len(self.ledger.steps(task['project_id'],task['task_run_id'])),20)
        self.assertEqual(final['task']['research_status'],'not_started');self.assertEqual(final['task']['formal_status'],'not_requested')

    def test_unapproved_registry_root_is_rejected_before_old_service_call(self):
        data=json.loads((ROOT/'validation/m4-7/acceptance.json').read_text(encoding='utf-8'))['real_research_dossiers'][0]
        task=create(self.ledger,self.root,project=data['source']['project_id'])
        with patch('or_discovery.proof_preparation.registry.ExistingRegistry.snapshot',side_effect=AssertionError('outside scope must not be read')):
            with self.assertRaises(ValueError):RecordInspector().inspect(task,{'kind':'registry','source':data['source']})

    def test_nested_evidence_roots_cannot_expand_the_task_read_scope(self):
        task=create(self.ledger,self.root,workflow=profile(('evidence_collection','required',[],'evidence.collect',None),
            ('finalization','required',['evidence_collection'],'task.finalize',None)))
        request=self.write('inputs/outside-request.json',json.dumps({'project_id':task['project_id'],
            'properties_root':str(self.root/'inputs'),'property_ids':[str(uuid4())],'experiments_roots':[str(ROOT)],
            'approved_source_roots':[str(ROOT)],'research_question':'An embedded permission cannot expand the host scope.'}))
        with patch('or_discovery.conjectures.evidence.EvidenceClosureService.collect',side_effect=AssertionError('Unapproved roots must be rejected first.')):
            result=TaskRunner(self.ledger).run(task['project_id'],task['task_run_id'],'evidence_collection',
                parameters={'request_path':str(request)},idempotency_key='outside-request')
        self.assertEqual(result['step']['error_code'],'source_outside_approved_roots')

    def test_managed_step_paths_leave_room_for_windows_native_lean(self):
        task=self.ledger.create_task(project_id=str(uuid4()),task_type='path_budget',task_title='TEST ONLY path budget',
            research_question='Keep native cwd below the Windows process path boundary.',
            workflow_profile=profile(('proof_handoff','required',[],'proof.dispatch',None),('finalization','required',[],'task.finalize',None)),
            source_roots=[str(self.root)],output_root=str(ROOT/'validation/m4-8/acceptance/run-01/tasks'),config={},fixture_only=True,idempotency_key='path')
        step=self.ledger.begin_step(task['project_id'],task['task_run_id'],'proof_handoff',parameters={'package_path':str(self.root/'unused'),'backend':'archon'},idempotency_key='path-start')['step']
        driver=Path(step['output_root'])/'module-output'/str(uuid4())/'kernel'/str(uuid4())/'Verify.lean'
        self.assertLess(len(str(driver)),260,'Native Windows subprocess cwd must fit, even when Python supports longer paths.')

    def test_preexisting_step_directory_is_preserved_without_claiming_its_files(self):
        task=create(self.ledger,self.root);identity=uuid4();root=Path(task['io_policy']['output_root'])/'steps'/identity.hex[:16]
        root.mkdir(parents=True);original=root/'preserved.txt';original.write_bytes(b'Preexisting file; not this attempt output.')
        material=self.write('inputs/material.txt','safe source')
        with patch('or_discovery.task_runs.ledger.uuid4',side_effect=[identity,uuid4(),uuid4()]):
            result=TaskRunner(self.ledger).run(task['project_id'],task['task_run_id'],'input_validation',
                parameters={'paths':[str(material)]},idempotency_key='conflict')
        self.assertEqual(result['step']['status'],'failed');self.assertEqual(result['step']['error_code'],'output_conflict')
        self.assertEqual({p.name for p in root.iterdir()},{'preserved.txt'})
        self.assertFalse(result['step']['output_refs'])

    def test_native_and_provider_parameters_cannot_become_commands(self):
        task=create(self.ledger,self.root,workflow=profile(('proof_handoff','required',[],'proof.dispatch',None),
            ('finalization','required',[],'task.finalize',None)))
        with self.assertRaises(ValueError):TaskRunner(self.ledger).run(task['project_id'],task['task_run_id'],'proof_handoff',
            parameters={'package_path':'unused','backend':'archon','native':True},idempotency_key='no-native')
        self.assertFalse(self.ledger.steps(task['project_id'],task['task_run_id']))

    def test_reference_json_cannot_override_task_execution_status(self):
        task=create(self.ledger,self.root)
        file=self.write('inputs/external-claim.json',json.dumps({'execution_status':'completed','formal_status':'kernel_verified'}))
        observation=RecordInspector().inspect(task,{'kind':'material','path':str(file)})
        self.assertIsNone(observation['facts']['formal_status']);self.assertIsNone(observation['facts']['research_status'])
        self.assertEqual(self.ledger.get(task['project_id'],task['task_run_id'])['execution_status'],'created')
