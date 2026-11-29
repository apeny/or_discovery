"""Approved service boundaries. No subprocess/model/agent commands from data."""
from pathlib import Path

from .models import LedgerError,safe_json,safe_path
from .artifacts import read_json,source_file,write_new,validate_inputs,snapshot_inputs,owned_path,authorize_path
from .adapters import RecordInspector,scoped
from ..conjectures import validation as v

PARAMETERS={
 'inputs.validate':({'paths'},{'paths'}),'inputs.snapshot':({'paths'},{'paths'}),
 'records.inspect':({'reference'},{'reference'}),
 'experiment.run':({'configuration_path','project_manifest_path','solver_config'},{'configuration_path','project_manifest_path'}),
 'property.detect':({'experiment_path','property_type','detector_config'},{'experiment_path','property_type'}),
 'evidence.collect':({'request_path'},{'request_path'}),
 'patterns.mine':({'bundle_path','miner_config'},{'bundle_path'}),
 'conjecture.generate':({'bundle_path','pattern_paths','question','max_total_chars'},{'bundle_path','pattern_paths'}),
 'candidate.validate':({'candidate_path'},{'candidate_path'}),
 'critic.evaluate':({'candidate_path','bundle_path','pattern_paths'},{'candidate_path','bundle_path','pattern_paths'}),
 'counterexample.search':({'candidate_path','bundle_path','search_spec_path'},{'candidate_path','bundle_path','search_spec_path'}),
 'proof.prepare':({'source'},{'source'}),'proof.dispatch':({'package_path','backend'},{'package_path','backend'}),
 'proof.receive':({'job_path','proof_path'},{'job_path','proof_path'}),
 'proof.collect':({'job_path','environment_path'},{'job_path','environment_path'}),
 'dossier.export':({'source','graph_db','graph_references'},{'source'}),
 'dossier.verify':({'dossier_path'},{'dossier_path'}),
}


def validate_parameters(operation,parameters):
    if operation not in PARAMETERS:raise LedgerError('operation_not_executable')
    allowed,required=PARAMETERS[operation]
    if type(parameters) is not dict or set(parameters)-allowed or required-set(parameters):raise LedgerError('operation_parameters_invalid')
    safe_json(parameters)


def owned_job(task,path):
    # Existing request files are immutable inputs; receive/collect exclusively
    # append new response/attempt children through the original service.
    path=owned_path(task,path)
    if not any(Path(r['spec'].get('path','')).resolve()==path and r['kind']=='proof_job' for r in task['proof_job_refs']):
        raise LedgerError('job_not_owned_by_this_task')
    return path


def prepare_operation(task,operation,parameters):
    validate_parameters(operation,parameters);inspector=RecordInspector();observations=[];files=[];loaded={}
    def inspect(spec):
        observation=inspector.inspect(task,spec);observations.append(observation)
        files.extend(item['path'] for item in observation['source_artifacts']);return observation
    def load(name):
        data,path,_=read_json(task,parameters[name]);files.append(str(path));loaded[name]=data;return data
    if operation.startswith('inputs.'):
        for p in parameters['paths']:files.append(source_file(task,p)[0]['path'])
    elif operation=='records.inspect':inspect(parameters['reference'])
    elif operation=='experiment.run':
        load('configuration_path');inspect({'kind':'project','path':parameters['project_manifest_path']})
    elif operation=='property.detect':inspect({'kind':'experiment','path':parameters['experiment_path']})
    elif operation=='evidence.collect':
        request=load('request_path');scoped(task,request['project_id'])
        authorize_path(task,request['properties_root'])
        for root in request['experiments_roots']:authorize_path(task,root)
        from ..discovery.storage import PropertyStore
        for pid in request['property_ids']:inspect({'kind':'property_report','path':str(PropertyStore(request['properties_root']).path(pid))})
        if request.get('project_manifest_path'):inspect({'kind':'project','path':request['project_manifest_path']})
    elif operation in {'patterns.mine','conjecture.generate'}:
        inspect({'kind':'evidence_bundle','path':parameters['bundle_path']})
        for path in parameters.get('pattern_paths',[]):inspect({'kind':'pattern','path':path})
    elif operation in {'candidate.validate','critic.evaluate','counterexample.search'}:
        inspect({'kind':'candidate','path':parameters['candidate_path']})
        if 'bundle_path' in parameters:inspect({'kind':'evidence_bundle','path':parameters['bundle_path']})
        for path in parameters.get('pattern_paths',[]):inspect({'kind':'pattern','path':path})
        if 'search_spec_path' in parameters:
            spec=load('search_spec_path');scoped(task,spec['project_id'])
            for root in spec['approved_source_roots']:authorize_path(task,root)
            source_file(task,spec['authorization']['registry_path'])
    elif operation in {'proof.prepare','dossier.export'}:
        source=parameters['source']
        if source['kind']=='proof_package':inspect({'kind':'proof_package','path':source['path']})
        else:inspect({'kind':'registry','source':source})
        if parameters.get('graph_db'):
            for reference in parameters.get('graph_references',[]):inspect({'kind':'graph_node','database':parameters['graph_db'],'node_id':reference['node_id']})
    elif operation=='proof.dispatch':inspect({'kind':'proof_package','path':parameters['package_path']})
    elif operation in {'proof.receive','proof.collect'}:
        owned_job(task,parameters['job_path']);inspect({'kind':'proof_job','path':parameters['job_path']})
        if operation=='proof.receive':files.append(source_file(task,parameters['proof_path'])[0]['path'])
        else:load('environment_path')
    elif operation=='dossier.verify':inspect({'kind':'dossier','path':parameters['dossier_path']})
    return {'input_paths':sorted(set(files)),'observations':observations,'loaded':loaded}


def execute_operation(task,step,prepared):
    operation=step['operation'];parameters=step['parameters'];out=Path(step['output_root'])/'module-output'
    inspector=RecordInspector();observations=[];warnings=[];extras=[];status='completed'
    def inspect(spec):
        observation=inspector.inspect(task,spec);observations.append(observation);return observation
    if operation=='inputs.validate':result=validate_inputs(task,parameters)
    elif operation=='inputs.snapshot':result=snapshot_inputs(task,parameters,out)
    elif operation=='records.inspect':
        observations=list(prepared['observations']);result={'observations':observations,'interpretation':'Observed existing record; original execution was not repeated.'}
    elif operation=='experiment.run':
        from ..experiments.engine import ExperimentEngine
        from ..experiments.storage import ExperimentStore
        from ..optimization.dp import SolverConfig
        from ..storage import read_project
        engine=ExperimentEngine(ExperimentStore(out));record=engine.run(prepared['loaded']['configuration_path'],
            solver_config=SolverConfig.from_dict(parameters['solver_config']) if parameters.get('solver_config') else None,
            project=read_project(parameters['project_manifest_path']))
        path=engine.store.path(record.experiment_id);inspect({'kind':'experiment','path':str(path)})
        result={'experiment_id':record.experiment_id,'path':str(path),'model_hash':record.model_hash,'formal_verification':False}
    elif operation=='property.detect':
        from ..discovery.data import PropertyDataExtractor
        from ..discovery.detectors import MonotonicityDetector,DiscreteConvexityDetector,SubmodularityDetector,SupermodularityDetector
        from ..discovery.storage import PropertyStore
        detectors={'monotonicity':MonotonicityDetector,'discrete_convexity':DiscreteConvexityDetector,'submodularity':SubmodularityDetector,'supermodularity':SupermodularityDetector}
        if parameters['property_type'] not in detectors:raise LedgerError('detector_wrapper_unsupported')
        data=PropertyDataExtractor().from_file(parameters['experiment_path'])
        record=detectors[parameters['property_type']](**parameters.get('detector_config',{})).detect(data)
        store=PropertyStore(out);store.save(record);path=store.path(record.property_id)
        inspect({'kind':'property_report','path':str(path)})
        result={'property_id':record.property_id,'path':str(path),'status':record.status,'formal_verification':False}
    elif operation=='evidence.collect':
        from ..conjectures.evidence import EvidenceClosureService
        request=dict(prepared['loaded']['request_path']);request['output_root']=str(out)
        request['approved_source_roots']=task['io_policy']['source_roots']
        request['properties_root']=str(authorize_path(task,request['properties_root']))
        request['experiments_roots']=[str(authorize_path(task,root)) for root in request['experiments_roots']]
        if request.get('project_manifest_path'):request['project_manifest_path']=str(authorize_path(task,request['project_manifest_path']))
        result=EvidenceClosureService().collect(request)
        if result['bundle_path']:inspect({'kind':'evidence_bundle','path':result['bundle_path']})
        else:status='failed'
        result={k:value for k,value in result.items() if k!='bundle'}
    elif operation=='patterns.mine':
        from ..conjectures.patterns import MathematicalPatternMiner
        config=dict(parameters.get('miner_config',{}));config['approved_source_roots']=task['io_policy']['source_roots']
        result=MathematicalPatternMiner().save(parameters['bundle_path'],out,config)
        for pattern in result['patterns']:inspect({'kind':'pattern','path':pattern['path']})
        if result['status']=='partial':warnings.append('pattern_mining_partial_or_unsupported')
    elif operation=='conjecture.generate':
        from ..conjectures.registry import ConjectureRegistry
        from ..conjectures.workflow import ConjectureWorkflow
        registry=ConjectureRegistry(out/'generation.sqlite3')
        result=ConjectureWorkflow(registry).generate(bundle_path=parameters['bundle_path'],pattern_paths=parameters['pattern_paths'],
            research_question=parameters.get('question',task['research_question']),output_root=out/'generation-output',
            max_total_chars=parameters.get('max_total_chars',200000),provider='mock')
        for candidate in result['candidates']:
            inspect({'kind':'generation_registry','path':str(registry.path),'conjecture_id':candidate['payload']['conjecture_id']})
        result={'generation_run_ref':result['generation_run_ref'],'candidate_count':len(result['candidates']),
            'registry_path':str(registry.path),'issues':result['issues']}
        if result['candidate_count']==0:status='failed'
    elif operation=='candidate.validate':
        from ..proof_preparation.models import validate_candidate
        candidate=read_json(task,parameters['candidate_path'])[0];validate_candidate(candidate);scoped(task,candidate['project_id'])
        result={'status':'structurally_valid','candidate_content_hash':candidate['payload']['candidate_content_hash'],'formal_verification':False}
        observations=list(prepared['observations'])
    elif operation=='critic.evaluate':
        from ..conjectures.critic import ConjectureCritic,CriticContext
        candidate=read_json(task,parameters['candidate_path'])[0]
        patterns=[read_json(task,path)[0] for path in parameters['pattern_paths']]
        context=CriticContext.load(parameters['bundle_path'],patterns,approved_source_roots=task['io_policy']['source_roots'])
        if candidate['payload']['assumptions']:raise LedgerError('explicit_assumption_resolver_required')
        result=ConjectureCritic().evaluate(candidate,context)
        path=write_new(task,out/'critic.json',result['report']);inspect({'kind':'critic_report','path':str(path)})
        if result['report']['payload']['verdict']!='pass_with_limits':warnings.append('critic_blocker_or_unresolved_findings')
        result={'report_path':str(path),'verdict':result['report']['payload']['verdict'],'quality':result['quality']}
    elif operation=='counterexample.search':
        from ..conjectures.counterexample_search.search import CounterexampleSearchService
        candidate=read_json(task,parameters['candidate_path'])[0]
        if candidate['payload']['version']!=1:raise LedgerError('new_version_search_wrapper_unsupported_use_existing_record')
        result=CounterexampleSearchService().search(candidate=parameters['candidate_path'],evidence_bundle=parameters['bundle_path'],
            search_spec=parameters['search_spec_path'],output_root=out)
        inspect({'kind':'counterexample_run','path':result['run_path']})
        result={'run_path':result['run_path'],'search_status':result['run']['search_status']}
        if result['search_status'] in {'failed','stale','unsupported'}:status='failed'
    elif operation=='proof.prepare':
        from ..proof_preparation.registry import ExistingRegistry,SnapshotRegistry
        from ..proof_preparation.service import ProofPreparationService
        source=parameters['source']
        if source['kind']=='proof_package':raise LedgerError('preparation_requires_registry_source')
        registry=SnapshotRegistry(source['path'],allow_test_fixture=task['fixture_only']) if source['kind']=='test_snapshot' else ExistingRegistry(source['path'],search_run=source['search_run'])
        result=ProofPreparationService(registry).prepare(task['project_id'],source['conjecture_id'],source['version'],out)
        inspect({'kind':'readiness','path':result['readiness_path']})
        if result['package_path']:inspect({'kind':'proof_package','path':result['package_path']})
        else:status='blocked';warnings.append('original_proof_readiness_blocks_handoff')
    elif operation in {'proof.dispatch','proof.receive','proof.collect'}:
        from ..proof_execution.service import ProofExecutionService
        service=ProofExecutionService()
        if operation=='proof.dispatch':
            import os
            from uuid import UUID
            if os.name=='nt' and len(str(out/str(UUID(int=0))/'kernel'/str(UUID(int=0))/'Verify.lean'))>=260:
                raise LedgerError('native_output_path_too_long_choose_shorter_root')
            result=service.dispatch(parameters['package_path'],parameters['backend'],out,allow_test_fixture=task['fixture_only'])
            inspect({'kind':'proof_job','path':result['job_path']});warnings.append('local_file_handoff_not_native_agent_execution')
        elif operation=='proof.receive':
            job=owned_job(task,parameters['job_path'])
            result=service.receive(job,parameters['proof_path'],allow_test_fixture=task['fixture_only'])
            inspect({'kind':'proof_receipt','path':str(job/'response/response.json')});extras.append(str(job/'response'))
        else:
            job=owned_job(task,parameters['job_path'])
            result=service.collect(job,parameters['environment_path'],allow_test_fixture=task['fixture_only'])
            if result['status']=='waiting_for_proof':status='waiting_for_human'
            else:
                inspect({'kind':'proof_collection','path':result['record_path']})
                if result['status']!='proof_kernel_verified':status='failed'
            extras.extend(p for p in (result.get('attempt_path'),str(Path(result['record_path']).parent)) if p)
    elif operation=='dossier.export':
        from ..research_dossier.service import ResearchDossierService
        result=ResearchDossierService().export(parameters['source'],out,allow_test_fixture=task['fixture_only'],
            graph_db=parameters.get('graph_db'),graph_references=parameters.get('graph_references',()))
        inspect({'kind':'dossier','path':result['path']})
    elif operation=='dossier.verify':
        from ..research_dossier.service import ResearchDossierService
        result=ResearchDossierService().verify(parameters['dossier_path'],allow_test_fixture=task['fixture_only'])
        observations=list(prepared['observations'])
    else:raise LedgerError('operation_not_executable')
    for observation in observations:
        for warning in observation['facts']['issues']:
            if warning not in warnings:warnings.append(warning)
    return {'result':result,'status':status,'observations':observations,'warnings':warnings,'extra_roots':extras}
