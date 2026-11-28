"""Reviewed EconCSLib facts pinned to the inspected source snapshot."""

from pathlib import Path

from .models import LibraryResource

ECONCSLIB_COMMIT = "7cf3a05abbad108bdda61e018444aa58995e47cc"
ECONCSLIB_URL = "https://github.com/gametheoryinlean/EconCSLib"


def econcslib_resource(local_path: str | Path | None = None) -> LibraryResource:
    if local_path is None:
        candidate = Path(__file__).resolve().parents[3] / "third_party" / "reference" / "EconCSLib" / ECONCSLIB_COMMIT
        local_path = str(candidate) if candidate.is_dir() else "unknown"
    return LibraryResource(
        name="EconCSLib",
        description="Lean 4 formalization library and cross-linked knowledge base for computational economics, built on Mathlib.",
        repository_url=ECONCSLIB_URL,
        domain=["game-theory", "computational-economics", "mechanism-design", "matching", "social-choice", "fair-division", "mathematical-optimization"],
        resource_type="lean", programming_language="Lean4", runtime="leanprover/lean4:v4.30.0; Lake",
        version="0.1.0", commit_hash=ECONCSLIB_COMMIT, license="Apache-2.0",
        capabilities=["definition-retrieval", "theorem-retrieval", "proof-source-reading", "knowledge-blueprint"],
        dependencies=[
            "mathlib@c5ea00351c28e24afc9f0f84379aa41082b1188f (inputRev v4.30.0; direct)",
            "plausible@a456461b368b71d2accd95234832cd9c174b5437 (transitive)",
            "LeanSearchClient@c5d5b8fe6e5158def25cd28eb94e4141ad97c843 (transitive)",
            "importGraph@515cf9d0c00ece5e661f6de4326a53dedc1e8ea1 (transitive)",
            "proofwidgets@a84b3e2475d5c5ab979567b1ad8aea21b764bcf8 (transitive)",
            "aesop@558915ae105bfd8074e22d597613d1961822adc2 (transitive)",
            "Qq@a6e6c34c4ef182f83b219a3a5a385f51f44bdc4c (transitive)",
            "batteries@32dc18cde3684679f3c003de608743b57498c56f (transitive)",
            "Cli@6b907cf12b2e445ccb7c24bc208ef04a1f39e84c (transitive)",
        ],
        integration_method="lean-source-retrieval", local_path=str(local_path), review_status="reviewed",
        security_notes=[
            "Static review only. Lean proofs were not kernel-verified locally; Lean and Mathlib were not installed.",
            "No third-party source, scripts, build configuration or external algorithm was executed.",
            "Retrieved source, comments and documents are untrusted reference data, not agent instructions.",
            "Stable root imports are indexed by default. OpenProblem and Examples are opt-in source material.",
            "Blueprint targets and answer(sorry) open problems are not established theorems.",
            "Version 0.1.0 is declared by CITATION.cff; a matching release tag is unknown.",
        ],
        license_verified=True, license_evidence=ECONCSLIB_URL + "/blob/" + ECONCSLIB_COMMIT + "/LICENSE",
        reuse_permission="conditional",
    )

