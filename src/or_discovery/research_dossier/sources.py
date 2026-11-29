"""Read-only reuse of M4.5 authorization, source records and definition lookup."""
import copy
import hashlib
from pathlib import Path

from ..conjectures import validation as v
from ..conjectures.ast import validate_ast
from ..conjectures.generation_models import secret_present
from ..conjectures.paths import SourcePolicy
from ..discovery.reports import PropertyReport
from ..experiments.models import ExperimentRecord
from ..knowledge_graph.store import GraphStore
from ..proof_preparation.models import validate_candidate,version_ref,read
from ..proof_preparation.packages import load_package,authorization_snapshot
from ..proof_preparation.registry import ExistingRegistry,SnapshotRegistry
from ..proof_preparation.readiness import ProofReadinessValidator,authorization_fingerprint,symbol_catalog
from ..proof_preparation.obligations import ProofObligationBuilder
from ..proof_preparation.symbols import MathematicalDefinitionResolver
from ..proof_execution.transport import PACKAGE_FILES
from ..errors import ORDiscoveryError

MAX_BYTES=128*1024*1024


def source_request(source):
    kind=source.get('kind')
    if kind=='proof_package': v._obj(source,{'kind','path'},'dossier source')
    else:
        v._obj(source,{'kind','path','project_id','conjecture_id','version','search_run'},'dossier source')
        v._enum(kind,{'registry','test_snapshot'},'source kind'); v._uuid(source['project_id'],'project')
        v._uuid(source['conjecture_id'],'conjecture'); v._integer(source['version'],'version',1,128)
        if kind=='test_snapshot' and source['search_run'] is not None: raise ValueError('test_snapshot_has_its_own_recorded_search_view')
    result=copy.deepcopy(source)
    # Validate original path syntax before absolute/resolve could hide traversal.
    SourcePolicy([source['path']],[source['path']],None)
    result['path']=str(Path(source['path']).absolute())
    if kind!='proof_package' and result['search_run'] is not None:
        SourcePolicy([result['search_run']],[result['search_run']],None)
        result['search_run']=str(Path(result['search_run']).absolute())
    return result


def validate_context(context):
    candidate=context['candidate']; validate_candidate(candidate); project=candidate['project_id']
    evidence=context['evidence']; catalog=symbol_catalog(candidate)
    validate_ast(candidate['payload']['formal_ast'],sources=evidence['source_records'],catalog=catalog)
    if evidence['bundle_ref']!=candidate['payload']['bundle_ref']: raise ValueError('dossier_bundle_mismatch')
    for key in ('model_scope','parameter_domain'):
        if evidence[key+'_hash']!=v.canonical_hash(candidate['payload'][key]): raise ValueError('dossier_model_or_domain_mismatch')
    for record in [*context['critic_reports'],*context['human_reviews'],*context['counterexample_results'],*context['events'],*evidence['assumptions']]:
        v.validate_envelope(record)
        if record['project_id']!=project: raise ValueError('dossier_cross_project_record')
    for ref in evidence['source_refs']:
        v.validate_evidence_ref(ref)
        if ref['project_id']!=project: raise ValueError('dossier_cross_project_evidence')
        record=evidence['source_records'].get(ref['ref_id'])
        if record is None or v.canonical_hash(v.resolve_pointer(record,ref['locator']['json_pointer']))!=ref['selected_payload_sha256']:
            raise ValueError('dossier_evidence_locator_or_payload_mismatch')
        if record.get('record_type')=='optimization_experiment':
            ExperimentRecord.from_dict(record)
            if record['project_id']!=project: raise ValueError('dossier_cross_project_experiment')
        elif record.get('record_type')=='numerical_property_report':
            PropertyReport.from_dict(record)
            if record['metadata']['project_id']!=project: raise ValueError('dossier_cross_project_report')
        else: raise ValueError('dossier_evidence_record_unsupported')
    if secret_present(context): raise ValueError('credential_like_dossier_source')
    return candidate


def numerical_material(context):
    """No preview cap: retain every violated row, with all source ref lineage."""
    experiments={}; reports={}; refs_by_report={}; refs_by_experiment={}
    for ref in context['evidence']['source_refs']:
        record=context['evidence']['source_records'][ref['ref_id']]
        if ref['kind']=='experiment':
            experiments[record['experiment_id']]=record
            refs_by_experiment.setdefault(record['experiment_id'],[]).append(ref['ref_id'])
        else:
            reports[record['property_id']]=record
            refs_by_report.setdefault(record['property_id'],[]).append(ref['ref_id'])
    conflicts=[]
    for pid,record in sorted(reports.items()):
        for index,row in enumerate(record['difference_values']):
            if row['status']=='violated':
                direct=[ref['ref_id'] for ref in context['evidence']['source_refs'] if ref['kind']=='counterexample'
                    and ref['binding']['property_id']==pid and ref['binding']['row_index']==index]
                conflicts.append({'property_id':pid,'row_index':index,'json_pointer':'/difference_values/'+str(index),
                    'ref_ids':direct,'report_ref_ids':refs_by_report[pid],'row':row})
    return {'experiments':experiments,'reports':reports,'counterexamples':conflicts,
        'experiment_ref_ids':refs_by_experiment,'report_ref_ids':refs_by_report}


def collect(source,*,allow_test_fixture=False,graph_db=None,graph_references=()):
    request=source_request(source); package=None
    if request['kind']=='proof_package':
        package=load_package(request['path']); context=authorization_snapshot(package['obligation'])
        if {p.name for p in Path(package['path']).iterdir()}!=PACKAGE_FILES: raise ValueError('dossier_unreviewed_package_files')
        ready=ProofReadinessValidator(None).validate(context['candidate'],context,context['evidence'])
        obligation=package['obligation']
    else:
        registry=SnapshotRegistry(request['path'],allow_test_fixture=allow_test_fixture) if request['kind']=='test_snapshot' else ExistingRegistry(request['path'],search_run=request['search_run'])
        context=registry.snapshot(request['project_id'],request['conjecture_id'],request['version'])
        ready=ProofReadinessValidator(registry).validate(context['candidate'],context,context['evidence'])
        obligation=ProofObligationBuilder().build(context['candidate'],context,ready)
    if context['fixture_only'] and allow_test_fixture is not True: raise ValueError('dossier_test_fixture_acknowledgement_required')
    validate_context(context)
    if ready['payload']['status']=='stale': raise ValueError('dossier_required_sources_stale')
    if bool(graph_db)!=bool(graph_references): raise ValueError('explicit_graph_database_and_references_required')
    if len(graph_references)>20: raise ValueError('dossier_graph_reference_limit')
    project=context['candidate']['project_id']; related=[]; extra=[]
    for ref in graph_references:
        v._obj(ref,{'snapshot_id','node_id'},'graph reference'); v._uuid(ref['snapshot_id'],'snapshot'); v._uuid(ref['node_id'],'node')
    if graph_references:
        store=GraphStore(graph_db); resolver=MathematicalDefinitionResolver(graph_store=store)
        for ref in graph_references:
            try: item=resolver.resolve_theorem(ref['node_id'],project,snapshot_id=ref['snapshot_id'])
            except ORDiscoveryError: raise ValueError('dossier_graph_reference_unavailable') from None
            snapshot=store.get_snapshot(project,ref['snapshot_id']); source_path=Path(snapshot['resource']['local_path'])/item['source_file']
            item['source_path']=str(source_path.absolute()); item['reading_context_only']=True
            related.append(item); extra.append({'path':item['source_path'],'file_sha256':item['source_hash']})
        extra.append({'path':str(store.path),'file_sha256':v.file_sha256(store.path)})
    source_manifest=copy.deepcopy(context['evidence']['source_manifest'])
    source_manifest.append({'path':context['source_context']['path'],'file_sha256':v.file_sha256(context['source_context']['path'])}) if request['kind']=='test_snapshot' or context['source_context']['kind']=='test_snapshot' else None
    for binding in obligation['function_bindings']:
        if binding.get('source_file') and binding.get('source_hash'): extra.append({'path':binding['source_file'],'file_sha256':binding['source_hash']})
    if package:
        for file in Path(package['path']).iterdir():
            if file.is_file(): extra.append({'path':str(file),'file_sha256':v.file_sha256(file)})
    source_manifest.extend(extra)
    unique={}
    for item in source_manifest:
        path=str(Path(item['path']).absolute())
        if path in unique and unique[path]!=item['file_sha256']: raise ValueError('inconsistent_source_hashes')
        unique[path]=item['file_sha256']
    policy=SourcePolicy(list(unique),list(unique),None,max_total_bytes=MAX_BYTES)
    raw={}; archive=[]
    for path,expected in sorted(unique.items()):
        data=policy.read(path); digest=hashlib.sha256(data).hexdigest()
        if digest!=expected: raise ValueError('dossier_source_hash_mismatch')
        if data.startswith(b'SQLite format 3\0'):
            archive.append({'path':path,'file_sha256':digest,'archive_path':None,
                'omission':'Shared SQLite registry: hash only; selected project records are captured in snapshots/context.json.'})
            continue
        suffix=Path(path).suffix.lower(); suffix=suffix if suffix in {'.json','.lean','.sqlite3','.md','.py'} else '.bin'
        if suffix in {'.sqlite3','.bin'}: raise ValueError('dossier_source_media_unsupported')
        if secret_present(data.decode('utf-8-sig')): raise ValueError('credential_like_dossier_source')
        name='sources/'+digest+suffix; raw[name]=data
        archive.append({'path':path,'file_sha256':digest,'archive_path':name})
    for ref in context['evidence']['source_refs']:
        original=policy.read(ref['artifact']['path']); snapshot=policy.read(ref['artifact']['snapshot_path'])
        if original!=snapshot or hashlib.sha256(original).hexdigest()!=ref['artifact']['file_sha256']:
            raise ValueError('dossier_original_snapshot_mismatch')
        if v.strict_json_loads(original)!=context['evidence']['source_records'][ref['ref_id']]: raise ValueError('dossier_source_record_mismatch')
    fingerprint=v.canonical_hash({'context':authorization_fingerprint(context),'related':related})
    return {'request':{'source':request,'graph_db':str(Path(graph_db).absolute()) if graph_db else None,'graph_references':list(graph_references)},
        'context':context,'readiness':ready,'obligation':obligation,'package':package,'related':related,
        'source_fingerprint':fingerprint,'archive':archive,'raw':raw}
