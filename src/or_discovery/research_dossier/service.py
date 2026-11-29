"""Immutable dossiers, complete evidence copies and human handoff instructions.

All proof acceptance remains in the frozen M4.5/M4.6 services. This module
neither creates approval records nor invokes proof tools, models or agents.
"""
import copy
import hashlib
from pathlib import Path,PurePosixPath

from ..agent_models import now
from ..conjectures import validation as v
from ..conjectures.paths import SourcePolicy
from ..proof_preparation.models import validate_obligation,version_ref
from ..proof_preparation.packages import load_package
from ..proof_preparation.readiness import authorization_fingerprint
from .sources import collect,validate_context,source_request,MAX_BYTES
from .render import render,summary,json_bytes,VERSION

SNAPSHOTS={'context','readiness','obligation','request','related','archive','package'}


def fingerprint(context,related): return v.canonical_hash({'context':authorization_fingerprint(context),'related':related})


def package_metadata(package):
    return None if package is None else {key:package[key] for key in ('path','proof_package_hash','manifest','task','source')}


def manifest(data):
    return {**summary(data),'schema_version':1,'record_type':'research_dossier','renderer_version':VERSION,
        'source_fingerprint':data['source_fingerprint'],'request':data['request'],
        'proof_package_hash':data['package']['proof_package_hash'] if data['package'] else None,
        'proof_obligation_hash':data['obligation']['content_hash']}


def payload_files(data):
    files=render(data)
    for name in SNAPSHOTS:
        value=package_metadata(data['package']) if name=='package' else data[name]
        files['snapshots/'+name+'.json']=json_bytes(value)
    files.update(data['raw'])
    if data['package']:
        base=Path(data['package']['path'])
        for item in data['archive']:
            if Path(item['path']).parent==base:
                files['proof-package/'+Path(item['path']).name]=data['raw'][item['archive_path']]
    files['manifest.json']=json_bytes(manifest(data))
    if sum(map(len,files.values()))>MAX_BYTES: raise ValueError('dossier_output_size_limit')
    return files


class ResearchDossierService:
    def inspect(self,source,*,allow_test_fixture=False,graph_db=None,graph_references=()):
        data=collect(source,allow_test_fixture=allow_test_fixture,graph_db=graph_db,graph_references=graph_references)
        return summary(data)

    def export(self,source,output_root,*,allow_test_fixture=False,graph_db=None,graph_references=()):
        data=collect(source,allow_test_fixture=allow_test_fixture,graph_db=graph_db,graph_references=graph_references)
        state=summary(data); ref=state['candidate_ref']
        inputs=[item['path'] for item in data['archive']]
        inputs.append(data['request']['source']['path'])
        target=Path(output_root).absolute()/ref['conjecture_id']/str(ref['version'])
        policy=SourcePolicy(inputs,inputs,str(target),max_total_bytes=MAX_BYTES)
        target=policy.output(target); files=payload_files(data)
        target.mkdir(parents=True,exist_ok=False)
        for name,raw in files.items():
            path=policy.output(target/name); path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as stream: stream.write(raw)
        # A source or approval edit during rendering/copying must not publish a
        # complete dossier. An incomplete new directory is retained for audit.
        current=collect(source,allow_test_fixture=allow_test_fixture,graph_db=graph_db,graph_references=graph_references)
        if current['source_fingerprint']!=data['source_fingerprint'] or current['archive']!=data['archive']:
            raise ValueError('dossier_source_changed_during_export')
        hashes={name:hashlib.sha256(raw).hexdigest() for name,raw in files.items()}
        record={'schema_version':1,'record_type':'research_dossier_hashes','file_hashes':hashes,
            'manifest_sha256':hashes['manifest.json'],'dossier_hash':v.canonical_hash(hashes)}
        with policy.output(target/'hashes.json').open('xb') as stream: stream.write(json_bytes(record))
        return {'path':str(target),'dossier_hash':record['dossier_hash'],**state}

    def verify(self,path,*,allow_test_fixture=False,check_current_sources=True):
        root=Path(path).absolute(); policy=SourcePolicy([str(root)],[str(root)],None,max_total_bytes=MAX_BYTES)
        def record(name): return v.strict_json_loads(policy.read(root/name))
        hashes=record('hashes.json')
        v._obj(hashes,{'schema_version','record_type','file_hashes','manifest_sha256','dossier_hash'},'dossier hashes')
        v._literal(hashes['schema_version'],1,'schema'); v._literal(hashes['record_type'],'research_dossier_hashes','type')
        if not isinstance(hashes['file_hashes'],dict) or not 1<=len(hashes['file_hashes'])<=20000: raise ValueError('dossier_file_limit')
        if hashes['dossier_hash']!=v.canonical_hash(hashes['file_hashes']): raise ValueError('dossier_hash_invalid')
        raw={}
        for name,digest in hashes['file_hashes'].items():
            pure=PurePosixPath(name)
            if pure.is_absolute() or '..' in pure.parts or '\\' in name or ':' in name or name=='hashes.json': raise ValueError('dossier_file_path_invalid')
            raw[name]=policy.read(root/name)
            if hashlib.sha256(raw[name]).hexdigest()!=digest: raise ValueError('dossier_file_changed')
        actual=set()
        for i,file in enumerate(root.rglob('*')):
            if i>20000 or file.is_symlink(): raise ValueError('dossier_unexpected_file_or_link')
            if file.is_file(): actual.add(file.relative_to(root).as_posix())
        if actual!=set(raw)|{'hashes.json'}: raise ValueError('dossier_unexpected_files')
        if hashes['manifest_sha256']!=hashes['file_hashes']['manifest.json']: raise ValueError('dossier_manifest_hash_invalid')
        stored=record('manifest.json'); data={key:record('snapshots/'+key+'.json') for key in SNAPSHOTS}
        context=data['context']; validate_context(context); validate_obligation(data['obligation'])
        if context['fixture_only'] and allow_test_fixture is not True: raise ValueError('dossier_test_fixture_acknowledgement_required')
        source_request(data['request']['source'])
        if version_ref(context['candidate'])!=data['obligation']['candidate_ref']: raise ValueError('dossier_candidate_binding_invalid')
        if root.name!=str(context['candidate']['payload']['version']) or root.parent.name!=context['candidate']['payload']['conjecture_id']:
            raise ValueError('dossier_directory_version_mismatch')
        data['source_fingerprint']=fingerprint(context,data['related'])
        data['raw']={}
        archive_lookup={}
        for item in data['archive']:
            if item['path'] in archive_lookup and archive_lookup[item['path']]!=item: raise ValueError('dossier_ambiguous_source_path')
            archive_lookup[item['path']]=item
            if item['archive_path'] is None:
                if not item.get('omission'): raise ValueError('dossier_unexplained_source_omission')
                continue
            value=raw[item['archive_path']]
            if hashlib.sha256(value).hexdigest()!=item['file_sha256']: raise ValueError('dossier_archived_source_hash_invalid')
            data['raw'][item['archive_path']]=value
        for ref in context['evidence']['source_refs']:
            artifact=ref['artifact']
            for key,digest_key in [('path','file_sha256'),('snapshot_path','snapshot_file_sha256')]:
                archived=archive_lookup[artifact[key]]
                if archived['file_sha256']!=artifact[digest_key] or archived['archive_path'] is None: raise ValueError('dossier_evidence_not_archived')
                payload=v.strict_json_loads(data['raw'][archived['archive_path']])
                if payload!=context['evidence']['source_records'][ref['ref_id']]: raise ValueError('dossier_archived_record_differs')
        if data['package']:
            embedded=load_package(root/'proof-package',check_authorization=False)
            if embedded['proof_package_hash']!=data['package']['proof_package_hash'] or embedded['obligation']!=data['obligation']:
                raise ValueError('dossier_embedded_package_changed')
            for key in ('manifest','task','source'):
                if data['package'][key]!=embedded[key]: raise ValueError('dossier_package_view_changed')
        if manifest(data)!=stored: raise ValueError('dossier_semantic_manifest_mismatch')
        expected=payload_files(data)
        if set(expected)!=set(raw) or any(expected[k]!=raw[k] for k in expected): raise ValueError('dossier_rendered_or_snapshot_content_changed')
        if check_current_sources:
            request=data['request']; current=collect(request['source'],allow_test_fixture=allow_test_fixture,
                graph_db=request['graph_db'],graph_references=request['graph_references'])
            if current['source_fingerprint']!=data['source_fingerprint'] or current['archive']!=data['archive'] or current['readiness']['payload']!=data['readiness']['payload']:
                raise ValueError('dossier_original_sources_or_authorization_changed')
        return {'schema_version':1,'record_type':'research_dossier_verification','status':'current' if check_current_sources else 'snapshot_integrity_checked',
            'candidate_ref':stored['candidate_ref'],'dossier_hash':hashes['dossier_hash'],'path':str(root),
            'source_check':'current' if check_current_sources else 'not_checked','formal_verification':False,
            'proof_package_present':bool(data['package']),'fixture_only':context['fixture_only'],'mode':stored['mode'],
            'readiness_status':stored['readiness_status'],'handoff_authorization_checked':bool(check_current_sources),
            'human_handoff_authorized':stored['human_handoff_authorized'] and bool(check_current_sources)}
