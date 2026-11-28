"""Strict, versioned M4.5 contracts; no numerical evidence upgrades."""
import copy

from ..conjectures import validation as v
from ..conjectures.generation_models import candidate_hash,projections,render_ast,secret_present
from ..conjectures.refinement.models import validate_version,version_ref
from ..conjectures.contracts import _Contract

STATUSES={'ready_for_preparation','needs_formalization','blocked','stale','unsupported'}
OBLIGATION_KEYS={'schema_version','record_type','obligation_id','project_id','created_at','candidate_ref',
    'candidate_content_hash','formal_ast','variables','quantifiers','assumptions','conclusion','model_scope','parameter_domain',
    'function_bindings','definition_bindings','theorem_dependencies','evidence_refs','numerical_limitations','unresolved_obligations',
    'semantic_fidelity','observation_taint','type_map','authorization','fixture_only','content_hash'}


class PreparationError(ValueError):
    def __init__(self,code,status='unsupported'): self.code=code; self.status=status; super().__init__(code)


def rehash(record):
    record['content_sha256']=v.canonical_hash({k:x for k,x in record.items() if k!='content_sha256'}); return record


def read(path):
    from pathlib import Path
    from ..conjectures.paths import SourcePolicy
    path=Path(path).absolute(); policy=SourcePolicy([str(path.parent)],[str(path.parent)],None)
    return v.strict_json_loads(policy.read(path))


def record_ref(record): return {k:record[k] for k in ('record_type','record_id','content_sha256')}


def validate_candidate(candidate):
    v.validate_envelope(candidate,record_type='conjecture_candidate'); p=candidate['payload']
    fields={'conjecture_id','title','natural_language','mathematical_statement','formal_ast','variables','quantifiers',
        'assumptions','assumption_bindings','conclusion','model_scope','parameter_domain','supporting_evidence',
        'contradicting_evidence','related_theorems','bundle_ref','pattern_refs','generation_run_id','origin','version',
        'parent_version','status','as_of_event_seq','candidate_content_hash','renderer_version','open_questions','uncertainties',
        'evidence_level','formal_verification'}
    v._obj(p,fields,'ConjectureCandidate'); validate_version(version_ref(candidate))
    if p['candidate_content_hash']!=candidate_hash(p): raise ValueError('candidate_content_hash_mismatch')
    v._literal(p['formal_verification'],False,'unproved candidate'); v._literal(p['evidence_level'],'experimentally_observed','evidence')
    variables,quantifiers,conclusion=projections(p['formal_ast'])
    if (p['variables'],p['quantifiers'],p['conclusion'])!=(variables,quantifiers,conclusion): raise ValueError('AST projections mismatch')
    if p['mathematical_statement']!=render_ast(p['formal_ast']): raise ValueError('AST rendering mismatch')
    if secret_present(candidate): raise ValueError('Credential-like candidate rejected')
    return candidate


def validate_obligation(record):
    v._obj(record,OBLIGATION_KEYS,'ProofObligation'); v._literal(record['schema_version'],1,'schema version')
    v._literal(record['record_type'],'proof_obligation','record type')
    v._uuid(record['obligation_id'],'obligation'); v._uuid(record['project_id'],'project'); validate_version(record['candidate_ref'])
    v._time(record['created_at'],'created at'); v._sha(record['candidate_content_hash'],'candidate hash')
    if record['candidate_content_hash']!=record['candidate_ref']['candidate_content_hash']: raise ValueError('Candidate binding differs')
    if record['content_hash']!=v.canonical_hash({k:x for k,x in record.items() if k!='content_hash'}): raise ValueError('Obligation hash mismatch')
    if (record['variables'],record['quantifiers'],record['conclusion'])!=projections(record['formal_ast']): raise ValueError('Obligation lost AST projections')
    v._enum(record['semantic_fidelity'],{'exact_supported_ast','needs_formalization','unsupported'},'fidelity')
    if type(record['observation_taint']) is not bool or type(record['fixture_only']) is not bool: raise ValueError('Explicit trust flags required')
    v._json_tree(record); return record


class ProofObligation(_Contract): _validate=staticmethod(validate_obligation)


ATTESTATION_KEYS={'schema_version','record_type','attestation_id','project_id','candidate_ref','candidate_content_hash',
    'proof_obligation_hash','proof_package_hash','lean_source_hash','proof_source_hash','theorem_name','theorem_type_hash',
    'lean_version','lake_version','lean_toolchain_hash','lake_manifest_hash','dependency_commits','dependency_source_hashes',
    'verification_command','verification_exit_code','verification_result','kernel_checked','axiom_dependencies','sorry_ax_present',
    'verification_policy_version','verification_log_hash','verified_at','verification_scope','assumptions_hash',
    'environment_fingerprint','toolchain_binary_hashes','theorem_type_hash_kind','verification_driver_hash','content_hash'}


def validate_attestation(record):
    v._obj(record,ATTESTATION_KEYS,'FormalVerificationAttestation')
    v._literal(record['schema_version'],1,'schema'); v._literal(record['record_type'],'formal_verification_attestation','type')
    for key in ('attestation_id','project_id'): v._uuid(record[key],key)
    validate_version(record['candidate_ref']); v._literal(record['kernel_checked'],True,'kernel checked')
    v._literal(record['sorry_ax_present'],False,'sorryAx'); v._literal(record['verification_exit_code'],0,'exit code')
    v._literal(record['verification_result'],'proof_kernel_verified','result')
    v._enum(record['verification_scope'],{'isolated_test_fixture','approved_research_candidate'},'verification scope')
    v._literal(record['theorem_type_hash_kind'],'lean_check_rendered_declaration_utf8_sha256','theorem type hash kind')
    v._time(record['verified_at'],'verification time')
    for key in ('candidate_content_hash','proof_obligation_hash','proof_package_hash','lean_source_hash','proof_source_hash',
        'theorem_type_hash','lean_toolchain_hash','lake_manifest_hash','verification_log_hash','verification_driver_hash','assumptions_hash','environment_fingerprint','content_hash'):
        v._sha(record[key],key)
    if record['candidate_ref']['candidate_content_hash']!=record['candidate_content_hash']: raise ValueError('Attestation target mismatch')
    if record['content_hash']!=v.canonical_hash({k:x for k,x in record.items() if k!='content_hash'}): raise ValueError('Attestation hash mismatch')
    if secret_present(record): raise ValueError('Credential-like attestation rejected')
    return record


class FormalVerificationAttestation(_Contract): _validate=staticmethod(validate_attestation)
