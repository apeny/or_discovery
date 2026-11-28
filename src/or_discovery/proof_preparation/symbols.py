"""Read-only definition provenance. Numerical Python is never a Lean definition."""
from pathlib import Path

from ..conjectures import validation as v
from ..libraries.adapters.lean_adapter import LeanAdapter
from ..libraries.models import LibraryResource
from .models import PreparationError


class MathematicalDefinitionResolver:
    def __init__(self,*,source_records=None,graph_store=None):
        self.sources=source_records or {}; self.graph_store=graph_store

    def resolve_function(self,function_id,model_scope):
        binding=next((b for b in model_scope['semantic_bindings'] if b['symbol_id']==function_id),None)
        if binding is None: return {'function_id':function_id,'resolution_status':'unresolved','reason':'Function has no trusted semantic binding.'}
        definitions=[self.resolve_definition(r,None) for r in binding['definition_ref_ids']]
        inventory=Path(__file__).resolve().parents[1]/'optimization/inventory.py'
        records=[self.sources[r] for r in binding['definition_ref_ids'] if r in self.sources]
        return {'function_id':function_id,'semantic_key':binding['semantic_key'],'resolution_status':'unresolved',
            'definition_ref_ids':binding['definition_ref_ids'],'definition_bindings':definitions,
            'source_file':str(inventory),'source_hash':v.file_sha256(inventory),
            'model_versions':model_scope['model_versions'],'parameter_bindings':[r.get('configuration') for r in records],
            'period_semantics':[{'decision_periods':list(range(r['horizon'])),'terminal_period':r['horizon']}
                for r in records if 'horizon' in r],
            'mathematical_definition_source':{'knowledge':'unknown','reason':'Only a numerical model/value/optimal-action implementation is currently bound.'},
            'lean_definition_status':'unresolved','observation_taint':True,
            'reason':'No confirmed exact mathematical definition and elaborated Lean binding; preserve strict/epsilon and decision/terminal semantics.'}

    def resolve_definition(self,definition_ref,project_id):
        record=self.sources.get(definition_ref)
        if record is None: return {'definition_ref':definition_ref,'resolution_status':'unresolved','reason':'Unknown definition source.'}
        if project_id is not None and record.get('project_id',project_id)!=project_id:
            raise PreparationError('definition_project_mismatch','blocked')
        return {'definition_ref':definition_ref,'resolution_status':'source_located_only','source_record_type':record.get('record_type','unknown'),
            'source_payload_hash':v.canonical_hash(record),'lean_definition_status':'unresolved',
            'reason':'A located numerical record does not constitute an exact Lean mathematical definition.'}

    def resolve_theorem(self,theorem_ref,project_id,*,snapshot_id):
        if self.graph_store is None: raise PreparationError('graph_reader_not_supplied')
        node=self.graph_store.get_node(project_id,theorem_ref)
        snapshot=self.graph_store.get_snapshot(project_id,snapshot_id)
        if node.project_id!=project_id or snapshot['project_id']!=project_id or node.snapshot_id!=snapshot_id or node.node_type not in {'Theorem','Definition'}: raise PreparationError('theorem_snapshot_or_kind_mismatch','blocked')
        metadata=node.metadata; resource=LibraryResource.from_dict(snapshot['resource'])
        if metadata['library_id']!=snapshot['library_id']: raise PreparationError('library_snapshot_mismatch','blocked')
        if metadata['commit_hash']!=resource.commit_hash or metadata['license']!=resource.license or metadata['repository_url']!=resource.repository_url:
            raise PreparationError('declaration_resource_metadata_mismatch','stale')
        text=LeanAdapter(resource).read_source(metadata['source_file'])
        from ..conjectures.paths import SourcePolicy
        root=Path(resource.local_path).absolute(); source=root/metadata['source_file']
        import hashlib
        actual=hashlib.sha256(SourcePolicy([str(root)],[str(root)],None).read(source)).hexdigest()
        if actual!=metadata['source_hash'] or actual!=snapshot['source_manifest'].get(metadata['source_file']): raise PreparationError('lean_declaration_source_stale','stale')
        lines=text.splitlines(); start,end=metadata['line_range']
        if not 1<=start<=end<=len(lines): raise PreparationError('declaration_line_range_invalid','stale')
        return {'project_id':project_id,'node_id':node.id,'snapshot_id':snapshot_id,'library_id':metadata['library_id'],
            'declaration_name':metadata['declaration_name'],'module_name':metadata['module_name'],
            'source_file':metadata['source_file'],'line_range':[start,end],'repository_url':metadata['repository_url'],
            'commit_hash':metadata['commit_hash'],'license':metadata['license'],'source_hash':metadata['source_hash'],
            'proof_status':node.proof_status,'evidence_level':node.evidence_level,'actual_source':'\n'.join(lines[start-1:end]),
            'resolution_status':'candidate_dependency_unverified','lean_dependency_check':'not_performed',
            'lexical_references_are_dependencies':False,'formal_verification':False}
