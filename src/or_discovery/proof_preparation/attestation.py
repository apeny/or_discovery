"""Read-only validation of immutable attestation artifacts and associated logs."""
from pathlib import Path

from ..conjectures import validation as v
from .models import read,FormalVerificationAttestation,PreparationError


def show_attestation(path):
    path=Path(path).absolute(); data=read(path); FormalVerificationAttestation.from_dict(data)
    attempt_dir=path.parent.parent; attempt=read(attempt_dir/'attempt.json')
    if attempt['attestation_path']!=str(path) or attempt['attestation_hash']!=data['content_hash'] or attempt['status']!='proof_kernel_verified':
        raise PreparationError('attestation_attempt_binding_invalid')
    if v.file_sha256(attempt_dir/'lean-verification.log')!=data['verification_log_hash'] or v.file_sha256(attempt_dir/'received-proof.lean')!=data['proof_source_hash'] or v.file_sha256(attempt_dir/'Verify.lean')!=data['verification_driver_hash']:
        raise PreparationError('attestation_artifact_changed','stale')
    if data['axiom_dependencies']['custom'] or set(data['axiom_dependencies']['standard'])-{'propext','Classical.choice','Quot.sound'}:
        raise PreparationError('attestation_axiom_policy_invalid')
    return data
