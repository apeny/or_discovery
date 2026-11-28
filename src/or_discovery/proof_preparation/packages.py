"""Exclusive, fully hashed proof packages tied to live handoff authorization."""
import hashlib
from pathlib import Path

from ..conjectures import validation as v
from ..conjectures.paths import SourcePolicy
from ..storage import write_json_new
from .models import read,PreparationError,validate_obligation,version_ref
from .readiness import ProofReadinessValidator,authorization_fingerprint
from .registry import SnapshotRegistry,ExistingRegistry
from .lean_backend import LeanBackend


def authorization_snapshot(obligation):
    ctx=obligation['authorization']['source_context']
    if not ctx: raise PreparationError('authorization_context_missing','blocked')
    if ctx['kind']=='test_snapshot': registry=SnapshotRegistry(ctx['path'],allow_test_fixture=True)
    elif ctx['kind']=='existing_registry': registry=ExistingRegistry(ctx['path'],search_run=ctx['search_run'])
    else: raise PreparationError('unsupported_registry_authority')
    ref=obligation['candidate_ref']; project=obligation['project_id']
    ready=ProofReadinessValidator(registry).inspect(project,ref['conjecture_id'],ref['version'])
    if ready['payload']['status']!='ready_for_preparation': raise PreparationError('proof_handoff_not_current',ready['payload']['status'])
    snapshot=registry.snapshot(project,ref['conjecture_id'],ref['version'])
    if authorization_fingerprint(snapshot)!=obligation['authorization']['source_context_hash']: raise PreparationError('authorization_material_changed','stale')
    p=snapshot['candidate']['payload']
    for key in ('formal_ast','variables','quantifiers','conclusion','model_scope','parameter_domain'):
        if p[key]!=obligation[key]: raise PreparationError('obligation_differs_from_approved_candidate','blocked')
    if snapshot['evidence']['assumptions']!=obligation['assumptions']: raise PreparationError('approved_assumptions_changed','blocked')
    # Rebuild, rather than trusting a caller-rehashed IR that might omit a
    # dependency, numerical limitation, provenance reference or unresolved item.
    from .obligations import ProofObligationBuilder
    expected=ProofObligationBuilder().build(snapshot['candidate'],snapshot,ready)
    for key in ('project_id','candidate_ref','candidate_content_hash','function_bindings','definition_bindings','theorem_dependencies',
        'evidence_refs','numerical_limitations','unresolved_obligations','semantic_fidelity','observation_taint','type_map','fixture_only'):
        if obligation[key]!=expected[key]: raise PreparationError('obligation_semantics_or_provenance_changed','blocked')
    return snapshot


def export_package(obligation,output_root):
    validate_obligation(obligation); authorization_snapshot(obligation); translation=LeanBackend().translate(obligation)
    root=Path(output_root).absolute()/obligation['obligation_id']
    inputs=[ref['path'] for ref in obligation['authorization']['evidence_source_manifest']]
    context=obligation['authorization']['source_context']
    if context['kind']=='test_snapshot': inputs.append(context['path'])
    policy=SourcePolicy(inputs,inputs,str(root)); root=policy.output(root); root.mkdir(parents=True,exist_ok=False)
    hashes={}; binding=obligation['content_hash']
    def save(name,data):
        path=policy.output(root/name)
        if isinstance(data,str):
            with path.open('x',encoding='utf-8',newline='\n') as stream: stream.write(data)
        else: write_json_new(path,data)
        hashes[name]=v.file_sha256(path)
    save('obligation.json',obligation)
    save('assumptions.json',{'proof_obligation_hash':binding,'assumptions':obligation['assumptions']})
    save('symbol-bindings.json',{'proof_obligation_hash':binding,'functions':obligation['function_bindings'],'definitions':obligation['definition_bindings'],'type_map':obligation['type_map']})
    save('source-references.json',{'proof_obligation_hash':binding,'evidence_refs':obligation['evidence_refs'],'authorization':obligation['authorization']})
    source='-- proof_obligation_sha256: '+binding+'\n'+translation['source']
    save('theorem-statement.lean',source)
    task={'schema_version':1,'record_type':'lean_proof_task','proof_obligation_hash':binding,
        'candidate_ref':obligation['candidate_ref'],'goal':translation['statement_name'],'theorem_name':translation['theorem_name'],
        'fixture_only':obligation['fixture_only'],'status':'unproved','formal_verification':False,
        'returned_file_contract':'One theorem with exactly the supplied goal type; restricted tactic body only. No imports, commands, declarations, sorry, native_decide or external execution.',
        'advice':'For a finite equality fixture: intro x hx; rfl. For a closed decidable formula: unfold the supplied conjecture_statement; decide.'}
    save('proof-task.json',task)
    manifest={'schema_version':1,'record_type':'proof_package','obligation_id':obligation['obligation_id'],'project_id':obligation['project_id'],
        'candidate_ref':obligation['candidate_ref'],'candidate_content_hash':obligation['candidate_content_hash'],
        'proof_obligation_hash':binding,'ast_hash':v.canonical_hash(obligation['formal_ast']),
        'assumptions_hash':v.canonical_hash(obligation['assumptions']),'model_scope_hash':v.canonical_hash(obligation['model_scope']),
        'parameter_domain_hash':v.canonical_hash(obligation['parameter_domain']),'statement_name':translation['statement_name'],
        'theorem_name':translation['theorem_name'],'lean_source_hash':hashes['theorem-statement.lean'],
        'imports':translation['imports'],'backend_version':translation['backend_version'],'fixture_only':obligation['fixture_only'],
        'elaboration_status':'not_run','formal_verification':False}
    save('manifest.json',manifest)
    save('README.md',f"# Unproved proof task\n\nObligation SHA256: {binding}\n\nCandidate: {obligation['candidate_ref']}\n\nFixture only: {obligation['fixture_only']}\n\nThe statement defines a proposition; it provides no proof or axiom. External agent success is not kernel verification.\n")
    package_hash=v.canonical_hash(hashes)
    write_json_new(policy.output(root/'hashes.json'),{'schema_version':1,'proof_obligation_hash':binding,'file_hashes':hashes,'proof_package_hash':package_hash})
    return {'path':str(root),'proof_package_hash':package_hash,'manifest':manifest,'obligation':obligation,'translation':translation}


def load_package(path,*,check_authorization=True):
    root=Path(path).absolute(); policy=SourcePolicy([str(root)],[str(root)],None)
    hashes=v.strict_json_loads(policy.read(root/'hashes.json'))
    expected={'manifest.json','obligation.json','assumptions.json','symbol-bindings.json','source-references.json','theorem-statement.lean','proof-task.json','README.md'}
    if set(hashes['file_hashes'])!=expected or hashes['proof_package_hash']!=v.canonical_hash(hashes['file_hashes']): raise PreparationError('proof_package_manifest_invalid','stale')
    for name,digest in hashes['file_hashes'].items():
        if hashlib.sha256(policy.read(root/name)).hexdigest()!=digest: raise PreparationError('proof_package_file_changed','stale')
    obligation=v.strict_json_loads(policy.read(root/'obligation.json')); validate_obligation(obligation)
    manifest=v.strict_json_loads(policy.read(root/'manifest.json')); task=v.strict_json_loads(policy.read(root/'proof-task.json'))
    if hashes['proof_obligation_hash']!=obligation['content_hash'] or manifest['proof_obligation_hash']!=obligation['content_hash'] or task['proof_obligation_hash']!=obligation['content_hash']: raise PreparationError('proof_obligation_binding_invalid','stale')
    translation=LeanBackend().translate(obligation)
    source=policy.read(root/'theorem-statement.lean').decode('utf-8')
    if source!='-- proof_obligation_sha256: '+obligation['content_hash']+'\n'+translation['source']: raise PreparationError('lean_statement_differs_from_approved_ast','stale')
    binding=obligation['content_hash']
    if task['goal']!=translation['statement_name'] or manifest['statement_name']!=translation['statement_name'] or task['candidate_ref']!=obligation['candidate_ref']:
        raise PreparationError('task_goal_differs_from_approved_ast','stale')
    if task['fixture_only']!=obligation['fixture_only'] or manifest['fixture_only']!=obligation['fixture_only'] or task['formal_verification'] is not False or manifest['formal_verification'] is not False:
        raise PreparationError('package_trust_flags_changed','stale')
    expected_artifacts={
        'assumptions.json':{'proof_obligation_hash':binding,'assumptions':obligation['assumptions']},
        'symbol-bindings.json':{'proof_obligation_hash':binding,'functions':obligation['function_bindings'],'definitions':obligation['definition_bindings'],'type_map':obligation['type_map']},
        'source-references.json':{'proof_obligation_hash':binding,'evidence_refs':obligation['evidence_refs'],'authorization':obligation['authorization']}}
    for name,expected in expected_artifacts.items():
        if v.strict_json_loads(policy.read(root/name))!=expected: raise PreparationError('package_artifact_semantics_changed','stale')
    for key,expected in {'project_id':obligation['project_id'],'candidate_content_hash':obligation['candidate_content_hash'],
        'ast_hash':v.canonical_hash(obligation['formal_ast']),'model_scope_hash':v.canonical_hash(obligation['model_scope']),
        'parameter_domain_hash':v.canonical_hash(obligation['parameter_domain']),'lean_source_hash':hashlib.sha256(source.encode()).hexdigest(),
        'theorem_name':translation['theorem_name'],'imports':translation['imports'],'backend_version':translation['backend_version']}.items():
        if manifest[key]!=expected: raise PreparationError('package_manifest_binding_changed','stale')
    if manifest['candidate_ref']!=obligation['candidate_ref'] or task['theorem_name']!=translation['theorem_name'] or manifest['assumptions_hash']!=v.canonical_hash(obligation['assumptions']): raise PreparationError('package_candidate_assumptions_or_goal_changed','stale')
    if check_authorization: authorization_snapshot(obligation)
    return {'path':str(root),'proof_package_hash':hashes['proof_package_hash'],'manifest':manifest,'obligation':obligation,'translation':translation,'source':source,'task':task}
