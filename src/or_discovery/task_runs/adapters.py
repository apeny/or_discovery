"""Closed, read-only authority references and wrappers around frozen services."""
import hashlib
from pathlib import Path

from .models import LedgerError,canonical_hash,safe_json,safe_path,detached
from .artifacts import read_json,read_bytes,source_file,screen,authorize_path
from ..conjectures import validation as v

FACT_KEYS={'research_status','formal_status','candidate_ref','job_id','dossier_hash','issues',
           'trusted_attestation_scope','source_status','evidence_level','proof_status'}
OBS_KEYS={'schema_version','record_type','kind','project_id','identity','spec','digest','fixture_only','facts','source_artifacts'}


def facts(**values):
    result={key:None for key in FACT_KEYS};result['issues']=[];result.update(values);return result


def scoped(task,project,fixture=False):
    if project!=task['project_id']:raise LedgerError('cross_project_reference_rejected')
    if fixture and not task['fixture_only']:raise LedgerError('fixture_reference_in_real_task')


def candidate_ref(candidate):
    p=candidate['payload'];return {key:p[key] for key in ('conjecture_id','version','candidate_content_hash')}


def _tree_sources(task,root):
    root=authorize_path(task,root);files=[]
    for index,path in enumerate(sorted(root.rglob('*'))):
        if index>10000:raise LedgerError('reference_file_limit')
        if path.is_file():files.append(source_file(task,path)[0])
    return files


class RecordInspector:
    @staticmethod
    def _package_scope(task,path):
        path=authorize_path(task,path)
        obligation=read_json(task,path/'obligation.json')[0]
        context=obligation['authorization']['source_context'];authorize_path(task,context['path'])
        if context.get('search_run'):authorize_path(task,context['search_run'])
        for item in obligation['authorization']['evidence_source_manifest']:authorize_path(task,item['path'])
        for binding in obligation['function_bindings']:
            if binding.get('source_file'):authorize_path(task,binding['source_file'])

    def inspect(self,task,spec):
        safe_json(spec);kind=spec.get('kind');sources=[];fixture=False;identity=None;information=facts()
        if kind=='registry':
            v._obj(spec,{'kind','source'},'registry reference')
            from ..proof_preparation.registry import ExistingRegistry,SnapshotRegistry
            from ..proof_preparation.models import validate_candidate
            from ..proof_preparation.readiness import authorization_fingerprint
            from ..research_dossier.sources import source_request
            source=source_request(spec['source']);project=source['project_id'];scoped(task,project,source['kind']=='test_snapshot')
            root=authorize_path(task,source['path'])
            if source['kind']=='test_snapshot':
                snapshot=read_json(task,root)[0]
                for item in snapshot['payload']['evidence']['source_manifest']:authorize_path(task,item['path'])
            elif root.is_dir():
                base=read_json(task,root/'projects'/project/'conjectures'/source['conjecture_id']/'base.json')[0]
                authorize_path(task,base['payload']['source_registry_path'])
            if source['search_run']:
                run=read_json(task,source['search_run'])[0]
                bundle=read_json(task,run['source_hashes']['bundle']['location'])[0]
                for ref in bundle['payload']['refs']:
                    authorize_path(task,ref['artifact']['path']);authorize_path(task,ref['artifact']['snapshot_path'])
                for artifact in run['payload']['artifact_manifest']:authorize_path(task,artifact['path'])
            registry=SnapshotRegistry(source['path'],allow_test_fixture=task['fixture_only']) if source['kind']=='test_snapshot' else ExistingRegistry(source['path'],search_run=source['search_run'])
            context=registry.snapshot(project,source['conjecture_id'],source['version'])
            validate_candidate(context['candidate']);fixture=context['fixture_only'];scoped(task,project,fixture)
            state=context['candidate']['payload']['status'];critic=context['critic_reports'][-1] if context['critic_reports'] else None
            blocked=critic is not None and (critic['payload']['verdict']!='pass_with_limits' or any(f['severity'] in {'blocking','error'} for f in critic['payload']['findings']))
            label='critic_blocked' if blocked else {'draft':'conjecture_generated','generated':'conjecture_generated',
                'schema_validated':'schema_validated','critic_reviewed':'critic_reviewed','human_reviewed':'waiting_for_human_review',
                'approved_for_proof_handoff':'proof_handoff_allowed','counterexample_tested':'finite_counterexample_tested'}.get(state,'insufficient_evidence')
            if fixture and label=='proof_handoff_allowed':label='insufficient_evidence'
            identity={'candidate_ref':candidate_ref(context['candidate']),'event_tip_sha256':context['events'][-1]['content_sha256'] if context['events'] else None,
                'authorization_snapshot_sha256':authorization_fingerprint(context)}
            information=facts(research_status=label,candidate_ref=identity['candidate_ref'],source_status=state,
                evidence_level='experimentally_observed',issues=['critic_blocker_present'] if blocked else [])
            manifests=list(context['evidence']['source_manifest'])
            if source['kind']=='test_snapshot':manifests.append({'path':source['path']})
            sources=[source_file(task,item['path'])[0] for item in manifests]
        elif kind=='generation_registry':
            v._obj(spec,{'kind','path','conjecture_id'},'generation registry reference')
            from ..conjectures.registry import ConjectureRegistry
            source_file(task,spec['path']);registry=ConjectureRegistry(spec['path'],create=False)
            candidate=registry.get_candidate(task['project_id'],spec['conjecture_id']);events=registry.events(task['project_id'],spec['conjecture_id'])
            run=registry.get_run(task['project_id'],candidate['payload']['generation_run_id'])
            identity={'candidate_ref':candidate_ref(candidate),'event_tip_sha256':events[-1]['content_sha256'],
                'generation_run_id':run['generation_run_id'],'run_record_hashes':[r['content_sha256'] for r in run['records']]}
            information=facts(candidate_ref=identity['candidate_ref'],research_status='schema_validated' if candidate['payload']['status']=='schema_validated' else 'conjecture_generated',
                source_status=candidate['payload']['status'],evidence_level='experimentally_observed',issues=['mock_generation_is_not_proof'])
            fixture=task['fixture_only'];sources=[source_file(task,spec['path'])[0]]
        elif kind=='dossier':
            v._obj(spec,{'kind','path'},'dossier reference')
            from ..research_dossier.service import ResearchDossierService
            manifest,_,_=read_json(task,Path(spec['path'])/'manifest.json')
            fixture=manifest['fixture_only'];scoped(task,manifest['project_id'],fixture)
            archive=read_json(task,Path(spec['path'])/'snapshots/archive.json')[0]
            for item in archive:authorize_path(task,item['path'])
            verified=ResearchDossierService().verify(spec['path'],allow_test_fixture=task['fixture_only'])
            if verified['source_check']!='current' or verified['formal_verification'] is not False:raise LedgerError('dossier_current_verification_required')
            identity={'candidate_ref':manifest['candidate_ref'],'dossier_hash':verified['dossier_hash']}
            issues=[i['code'] for i in manifest['unresolved']]
            information=facts(research_status='readiness_blocked' if manifest['readiness_status']!='ready_for_preparation' else None,
                candidate_ref=manifest['candidate_ref'],dossier_hash=verified['dossier_hash'],source_status=verified['status'],
                evidence_level='experimentally_observed',issues=issues)
            sources=_tree_sources(task,spec['path'])
        elif kind=='proof_package':
            v._obj(spec,{'kind','path'},'package reference')
            from ..proof_preparation.packages import load_package
            manifest,_,_=read_json(task,Path(spec['path'])/'manifest.json')
            fixture=manifest['fixture_only'];scoped(task,manifest['project_id'],fixture)
            self._package_scope(task,spec['path'])
            package=load_package(spec['path']);identity={'proof_package_hash':package['proof_package_hash'],'candidate_ref':package['manifest']['candidate_ref']}
            information=facts(formal_status='package_ready' if not fixture else None,candidate_ref=identity['candidate_ref'],
                source_status='unproved_package',issues=['isolated_test_fixture_not_research_authority'] if fixture else [])
            sources=_tree_sources(task,spec['path'])
        elif kind in {'proof_job','proof_receipt','proof_collection'}:
            v._obj(spec,{'kind','path'},'proof record reference')
            from ..proof_execution.transport import load_job,read_response
            from ..proof_execution.config import ExecutionSettings
            from ..proof_execution.service import check_attestation
            path=safe_path(spec['path'])
            authorize_path(task,path)
            if kind=='proof_receipt' and (path.name!='response.json' or path.parent.name!='response'):raise LedgerError('receipt_location_invalid')
            job=path if kind=='proof_job' else path.parent.parent if kind=='proof_receipt' else path.parents[2]
            if kind=='proof_collection' and (path.name!='collection.json' or path.parent.parent.name!='collections'):
                raise LedgerError('collection_location_invalid')
            request,_,_=read_json(task,job/'request.json');fixture=request['fixture_only'];scoped(task,request['project_id'],fixture)
            self._package_scope(task,request['package_path'])
            location,request,package=load_job(job,allow_test_fixture=task['fixture_only'])
            identity={'job_id':request['job_id'],'request_hash':request['content_hash'],'candidate_ref':request['candidate_ref']}
            information=facts(job_id=request['job_id'],candidate_ref=request['candidate_ref'],
                formal_status='waiting_for_human',source_status='waiting_for_proof')
            sources=[source_file(task,job/'request.json')[0]]
            if kind!='proof_job':
                response=read_response(location,request,package,ExecutionSettings())
                if response is None:raise LedgerError('proof_response_missing')
                identity['response_hash']=response[0]['content_hash'];information.update(formal_status='proof_received',source_status='proof_candidate_received')
                sources.extend(source_file(task,job/'response'/name)[0] for name in ('candidate.lean','response.json','READY'))
            if kind=='proof_collection':
                collection,_,_=read_json(task,path)
                if type(collection.get('schema_version')) is not int or collection.get('schema_version')!=1 or collection.get('record_type')!='proof_execution_collection':raise LedgerError('collection_schema_invalid')
                if canonical_hash({k:x for k,x in collection.items() if k!='content_hash'})!=collection['content_hash']:raise LedgerError('collection_hash_invalid')
                if Path(collection['record_path']).resolve()!=path or collection['job_id']!=request['job_id'] or collection['request_hash']!=request['content_hash'] or collection['proof_package_hash']!=package['proof_package_hash'] or collection['fixture_only']!=fixture:
                    raise LedgerError('collection_binding_invalid')
                if collection['native_agent_executed'] is not False or type(collection['model_api_calls']) is not int or collection['model_api_calls']!=0 or type(collection['fixture_only']) is not bool:
                    raise LedgerError('unexpected_external_execution_claim')
                identity['collection_hash']=collection['content_hash'];information['source_status']=collection['status']
                sources.append(source_file(task,path)[0])
                if collection['attempt_path']:
                    if not authorize_path(task,collection['attempt_path']).is_relative_to(job/'kernel'):raise LedgerError('attempt_binding_invalid')
                    attempt,_,_=read_json(task,Path(collection['attempt_path'])/'attempt.json')
                    if not Path(collection['attempt_path']).resolve().is_relative_to(job/'kernel') or attempt['status']!=collection['status']:raise LedgerError('attempt_binding_invalid')
                    sources.extend(_tree_sources(task,collection['attempt_path']))
                else:attempt=None
                if collection['status']=='proof_kernel_verified':
                    if attempt is None or response is None:raise LedgerError('trusted_attempt_required')
                    if Path(attempt['attestation_path']).parent.parent.resolve()!=Path(collection['attempt_path']).resolve():raise LedgerError('attestation_location_invalid')
                    attestation=check_attestation(attempt,request,package,response[0])
                    if collection['attestation_path']!=attempt['attestation_path'] or collection['attestation_hash']!=attestation['content_hash'] or collection['proof_sha256']!=attestation['proof_source_hash']:
                        raise LedgerError('collection_attestation_binding_invalid')
                    information.update(formal_status='proof_received' if fixture else 'kernel_verified',trusted_attestation_scope=attestation['verification_scope'],
                        issues=['isolated_fixture_kernel_verified_not_research_proof'] if fixture else [])
                elif collection['status']=='proof_compile_failed':
                    if attempt is None or collection['attestation_path'] is not None or attempt['attestation_path'] is not None or collection['kernel_checked']:
                        raise LedgerError('failed_attempt_has_success_claim')
                    information.update(formal_status='proof_failed',issues=['lean_kernel_or_compilation_failed'])
                elif collection['status']=='waiting_for_proof':information['formal_status']='waiting_for_human'
                else:information.update(formal_status='unsupported',issues=['proof_verification_incomplete_or_blocked'])
        elif kind=='graph_node':
            v._obj(spec,{'kind','database','node_id'},'graph reference')
            from ..knowledge_graph.store import GraphStore
            source_file(task,spec['database']);node=GraphStore(spec['database']).get_node(task['project_id'],spec['node_id']).to_dict()
            identity={'node_id':node['id'],'node_payload_sha256':canonical_hash(node)}
            information=facts(source_status='read_only_graph_node',evidence_level=node['evidence_level'],proof_status=node['proof_status'])
            sources=[source_file(task,spec['database'])[0]]
        elif kind=='library':
            v._obj(spec,{'kind','directory','name'},'library reference')
            from ..libraries.registry import LibraryRegistry,_key
            file=Path(spec['directory'])/(_key(spec['name'])+'.json');sources=[source_file(task,file)[0]]
            resource=LibraryRegistry(spec['directory']).get(spec['name']).to_dict()
            identity={'name':resource['name'],'resource_sha256':canonical_hash(resource)}
            information=facts(source_status=resource['review_status'],issues=['global_resource_reference_not_project_mathematical_authority'])
        else:
            v._obj(spec,{'kind','path'},'file record reference')
            meta,data=source_file(task,spec['path']);sources=[meta]
            if kind=='material':identity={'file_sha256':meta['sha256']};information=facts(source_status='input_material_only')
            else:
                if not isinstance(data,dict) or type(data.get('schema_version')) is not int or data.get('schema_version')!=1:raise LedgerError('source_schema_unsupported')
                project=data.get('project_id',data.get('metadata',{}).get('project_id'))
                if kind=='project':
                    from ..storage import read_project
                    project_record=read_project(spec['path']);project=project_record.id;identity={'project_id':project}
                elif kind=='experiment':
                    from ..experiments.models import ExperimentRecord
                    record=ExperimentRecord.from_dict(data);identity={'experiment_id':record.experiment_id,'model_hash':record.model_hash,'result_hash':record.result_hash}
                    information=facts(research_status='numerical_analysis_completed',source_status='saved_numerical_experiment',evidence_level=record.evidence_level,issues=['finite_numerical_evidence_not_proof'])
                elif kind=='property_report':
                    from ..discovery.storage import PropertyStore
                    from ..experiments.models import ExperimentRecord
                    record=PropertyStore.read(spec['path']);identity={'property_id':record.property_id,'model_hash':record.model_hash}
                    for source in record.tested_experiments:
                        reference=source['source'];extra,experiment=source_file(task,reference['record_path'])
                        ExperimentRecord.from_dict(experiment);scoped(task,experiment['project_id'])
                        if extra['sha256']!=reference['record_sha256'] or experiment['experiment_id']!=source['experiment_id'] or experiment['model_hash']!=source['model_hash']:
                            raise LedgerError('report_experiment_binding_invalid')
                        sources.append(extra)
                    information=facts(research_status='numerical_conflict' if record.status=='violated' else 'insufficient_evidence' if record.status=='inconclusive' else 'numerical_analysis_completed',
                        source_status=record.status,evidence_level=record.evidence_level,issues=['finite_numerical_evidence_not_proof'])
                elif kind=='evidence_bundle':
                    from ..conjectures.evidence import EvidenceClosureService
                    checked=EvidenceClosureService().revalidate(spec['path'],approved_source_roots=task['io_policy']['source_roots'])
                    if not checked['valid'] or checked['freshness']!='current':raise LedgerError('evidence_closure_invalid')
                    identity={'bundle_id':data['record_id'],'content_sha256':data['content_sha256']}
                    information=facts(research_status='evidence_collected',source_status='current',evidence_level='experimentally_observed')
                elif kind=='pattern':
                    from ..conjectures.patterns import PatternCandidate
                    PatternCandidate.from_dict(data);identity={'pattern_id':data['record_id'],'pattern_fingerprint':data['payload']['pattern_fingerprint']}
                    information=facts(source_status=data['payload']['evidence_status'],evidence_level='experimentally_observed')
                elif kind=='candidate':
                    from ..proof_preparation.models import validate_candidate
                    validate_candidate(data);identity={'candidate_ref':candidate_ref(data)}
                    information=facts(candidate_ref=identity['candidate_ref'],source_status=data['payload']['status'],issues=['standalone_candidate_not_registry_state_authority'])
                elif kind=='generation_run':
                    from ..conjectures.generation_models import GenerationRun
                    GenerationRun.from_dict(data);identity={'generation_run_id':data['payload']['generation_run_id'],'record_id':data['record_id'],'content_sha256':data['content_sha256']}
                    information=facts(source_status=data['payload']['status'])
                elif kind in {'critic_report','human_review','state_transition'}:
                    if kind=='critic_report':
                        from ..conjectures.refinement.models import validate_versioned_critic
                        validate_versioned_critic(data)
                    elif kind=='human_review':
                        from ..conjectures.review_models import HumanReviewRecord
                        HumanReviewRecord.from_dict(data)
                    else:v.validate_envelope(data,record_type='conjecture_state_transition')
                    identity={'record_id':data['record_id'],'content_sha256':data['content_sha256']}
                    information=facts(source_status='observed_record_only',issues=['original_registry_remains_authoritative'])
                elif kind=='counterexample_run':
                    from ..conjectures.refinement.analysis import verify_search
                    for item in data['payload']['artifact_manifest']:authorize_path(task,item['path'])
                    if not verify_search(spec['path'])['valid']:raise LedgerError('counterexample_record_invalid')
                    identity={'record_id':data['record_id'],'result_hash':data['result_hash'],'candidate_ref':data['candidate_ref']}
                    information=facts(candidate_ref=data['candidate_ref'],research_status='numerical_conflict' if data['search_status']=='witness_validated' else 'finite_counterexample_tested' if data['search_status']=='no_counterexample_in_tested_domain' else 'insufficient_evidence',
                        source_status=data['search_status'],evidence_level='experimentally_observed',issues=['bounded_search_is_not_proof'])
                    sources.extend(source_file(task,item['path'])[0] for item in data['payload']['artifact_manifest'])
                elif kind=='research_record':
                    from ..records import read_record
                    record=read_record(spec['path']);project=record.project.id;identity={'research_record_sha256':meta['sha256']}
                elif kind=='agent_turn':
                    from ..agent_models import ResearchTurn
                    record=ResearchTurn.from_dict(data);project=record.project_id;identity={'turn_id':record.id,'session_id':record.session_id}
                elif kind=='readiness':
                    v.validate_envelope(data,record_type='proof_readiness_report')
                    identity={'record_id':data['record_id'],'content_sha256':data['content_sha256']}
                    information=facts(research_status='readiness_blocked' if data['payload']['status']!='ready_for_preparation' else None,
                        source_status=data['payload']['status'],issues=['readiness_is_not_approval_or_proof'])
                else:raise LedgerError('unsupported_record_kind')
                scoped(task,project)
                fixture=bool(data.get('fixture_only') or data.get('payload',{}).get('fixture_only'))
                scoped(task,project,fixture)
        unique={item['path']:item for item in sources}
        source_list=[unique[key] for key in sorted(unique)]
        binding={'kind':kind,'project_id':task['project_id'],'identity':identity,'source_files':source_list}
        observation={'schema_version':1,'record_type':'task_source_observation','kind':kind,'project_id':task['project_id'],
            'identity':identity,'spec':detached(spec),'digest':canonical_hash(binding),'fixture_only':fixture,
            'facts':information,'source_artifacts':source_list}
        safe_json(observation);return observation

    def verify(self,task,observation):
        v._obj(observation,OBS_KEYS,'source observation')
        if self.inspect(task,observation['spec'])!=observation:raise LedgerError('authority_reference_changed')
        return {'valid':True,'digest':observation['digest']}
