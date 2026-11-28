"""Audited upstream interfaces and a local file bridge, never a native runner."""
from copy import deepcopy

from ..proof_preparation.models import PreparationError

PROFILES = {
    "danus": {
        "repository_url": "https://github.com/frenzymath/Danus",
        "commit": "6d92e8d415933ca2ef52fd1a4da73fdfcd418f1c",
        "branch": "codex",
        "input_file": "TASK.md",
        "native_interface": "danus assign <project>/<worker> --file <task-file>; danus start <project>/<worker>",
        "source_file": "danus/orchestration/cli.py",
        "native_limitations": "Not installed. CLI imports fcntl; assign replaces TASK.md; start launches Codex workers. No native Lean ProofPackage/result protocol confirmed.",
    },
    "archon": {
        "repository_url": "https://github.com/frenzymath/Archon",
        "commit": "3fe2618870808d8c20912ab8b5aff80af275a1de",
        "branch": "main",
        "input_file": "statement.md",
        "native_interface": "archon prove <statement-text> [new-empty-project-path] --max-iterations N --max-parallel N --serial",
        "source_file": "src/archon/commands/prove.py",
        "native_limitations": "Not installed. prove writes statement.md and calls init before loop, including with --dry-run. Model-backed proving is outside the no-paid-API execution policy.",
    },
}


def capabilities(backend):
    if backend not in PROFILES:
        raise PreparationError("unknown_proof_backend")
    profile = deepcopy(PROFILES[backend])
    profile.update(schema_version=1, backend=backend, transport="local_file_spool_v1",
                   automatic_file_handoff=True, automatic_proof_collection=True,
                   native_execution_supported=False, native_execution_enabled=False,
                   agent_executed=False, model_api_calls=0)
    profile["source_url"] = (profile["repository_url"] + "/blob/" + profile["commit"]
                             + "/" + profile["source_file"])
    return profile


def reject_native_execution(backend):
    capabilities(backend)
    raise PreparationError("native_agent_execution_not_available_without_model_calls")
