# 推导与审查

[研究材料索引](README.md)

版本与证据范围：

```json
{
  "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
  "candidate_ref": {
    "conjecture_id": "2cc93923-92d4-401b-9d6e-7c2195ab54cf",
    "version": 1,
    "candidate_content_hash": "8267bca5c64a9eb10f1b427a21a150f224282e7e66365ae9e91c093ecf92da78"
  },
  "mode": "research_only",
  "fixture_only": false,
  "formal_verification": false
}
```

**unresolved：现有记录没有经过确认的解析推导。** 不从数值差分、Mock 文本或 Critic 通过编造证明。

以下是现有 Critic、人工记录和门禁诊断，审核并不等于证明：

```json
{
  "critic_reports": [
    {
      "content_sha256": "b09be1cd2ee261c9e72daba283012fe2f0113cdb0b37e7a3a58d22c395b1012f",
      "created_at": "2026-11-28T01:09:18.256883+00:00",
      "payload": {
        "advisory_generation_run_ref": null,
        "bundle_ref": {
          "content_sha256": "a3786b8b09b951801086f600a67176bf951ad2b39b6373ae977e3c807fc0ebfb",
          "record_id": "05bbf34f-75fe-4f4a-886a-8e70263849a5",
          "record_type": "evidence_bundle"
        },
        "candidate": {
          "candidate_content_hash": "8267bca5c64a9eb10f1b427a21a150f224282e7e66365ae9e91c093ecf92da78",
          "conjecture_id": "2cc93923-92d4-401b-9d6e-7c2195ab54cf",
          "version": 1
        },
        "checks": {
          "assumption_completeness": {
            "finding_ids": [],
            "reason": "The supported deterministic check passed on the explicitly supplied frozen data.",
            "status": "pass"
          },
          "counterexample_conflict": {
            "finding_ids": [
              "f:dd843ce094d0899c423c0bd8"
            ],
            "reason": "A saved same-scope witness numerically violates a universally quantified candidate comparison; this is not a formal disproof.",
            "status": "fail"
          },
          "coverage_and_precision": {
            "finding_ids": [
              "f:ac7f1955344b223d5bc1b1e6"
            ],
            "reason": "Coverage is restricted to listed saved points; no interpolation, truth probability or proof is inferred.",
            "status": "pass"
          },
          "evidence_consistency": {
            "finding_ids": [],
            "reason": "The supported deterministic check passed on the explicitly supplied frozen data.",
            "status": "pass"
          },
          "mathematical_expression": {
            "finding_ids": [
              "f:affb26ec0390ee5253a02f8a"
            ],
            "reason": "Uncontrolled prose cannot be certified equivalent to the AST by deterministic rules.",
            "status": "inconclusive"
          },
          "model_compatibility": {
            "finding_ids": [],
            "reason": "The supported deterministic check passed on the explicitly supplied frozen data.",
            "status": "pass"
          },
          "provenance_and_freshness": {
            "finding_ids": [],
            "reason": "The supported deterministic check passed on the explicitly supplied frozen data.",
            "status": "pass"
          },
          "quantifiers": {
            "finding_ids": [],
            "reason": "The supported deterministic check passed on the explicitly supplied frozen data.",
            "status": "pass"
          },
          "structure": {
            "finding_ids": [],
            "reason": "The supported deterministic check passed on the explicitly supplied frozen data.",
            "status": "pass"
          }
        },
        "counterexample_result_ref": null,
        "critic_report_id": "ab9935f6-a900-4996-8e5a-c7595ea6f2b1",
        "critic_source_hash": "32f4d1c48ac1ef77de8aaf39c27713d9546f2e5f53fbbc85b4b7c9dd5d6c4d32",
        "critic_version": "1.0.0",
        "evidence_level": "experimentally_observed",
        "findings": [
          {
            "ast_path": null,
            "code": "natural_language_semantics_undecided",
            "evidence_ref_ids": [],
            "finding_id": "f:affb26ec0390ee5253a02f8a",
            "message": "Uncontrolled prose cannot be certified equivalent to the AST by deterministic rules.",
            "recommendation": "Review the exact stated finite scope and cited source; use a new version for any content change.",
            "severity": "warning"
          },
          {
            "ast_path": null,
            "code": "finite_numerical_evidence_only",
            "evidence_ref_ids": [],
            "finding_id": "f:ac7f1955344b223d5bc1b1e6",
            "message": "Coverage is restricted to listed saved points; no interpolation, truth probability or proof is inferred.",
            "recommendation": "Review the exact stated finite scope and cited source; use a new version for any content change.",
            "severity": "info"
          },
          {
            "ast_path": null,
            "code": "known_numerical_counterexample_conflict",
            "evidence_ref_ids": [
              "e:fcabfb0c3c30e22a5802e698cd3a828e0a3be975dcd2be96a60a33615b52fa5b"
            ],
            "finding_id": "f:dd843ce094d0899c423c0bd8",
            "message": "A saved same-scope witness numerically violates a universally quantified candidate comparison; this is not a formal disproof.",
            "recommendation": "Review the exact stated finite scope and cited source; use a new version for any content change.",
            "severity": "blocking"
          }
        ],
        "formal_verification": false,
        "method": "deterministic_rules",
        "recommendation": "Retain all evidence. Resolve failed/undecided checks in a new version; acceptance only permits bounded future testing.",
        "verdict": "reject"
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "ab9935f6-a900-4996-8e5a-c7595ea6f2b1",
      "record_type": "conjecture_critic_report",
      "schema_version": 1
    }
  ],
  "human_reviews": [],
  "state_events": [
    {
      "content_sha256": "c2d7a819acdb66adfb5eaad54eb861dc877bb923893a2d58234d041c174eccb0",
      "created_at": "2026-11-27T13:51:49.955494+00:00",
      "payload": {
        "actor": {
          "identifier": "phase-2-workflow-v1",
          "kind": "system"
        },
        "candidate_content_hash": "8267bca5c64a9eb10f1b427a21a150f224282e7e66365ae9e91c093ecf92da78",
        "conjecture_id": "2cc93923-92d4-401b-9d6e-7c2195ab54cf",
        "event_id": "40fc9f4a-346b-4587-93dd-bb0768f2b03b",
        "expected_previous_sequence": 0,
        "from": null,
        "guard_record_refs": [
          {
            "content_sha256": "051c0193f23d0b0e3a5363e4179d9ebb64d8e095f3c99b2059f73b8eeff02592",
            "record_id": "635f8e9a-0c60-488b-89b5-7176733fd6f0",
            "record_type": "conjecture_generation_run"
          }
        ],
        "idempotency_key": "2cc93923-92d4-401b-9d6e-7c2195ab54cf:1:draft",
        "previous_event_sha256": null,
        "reason": "Complete unproved proposal; deterministic Phase 2 type/source/assumption gate only.",
        "sequence": 1,
        "to": "draft",
        "version": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "40fc9f4a-346b-4587-93dd-bb0768f2b03b",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "c0f1be308da5030659f48d64d3b1320b167d120dfc222f1108158b821400abeb",
      "created_at": "2026-11-27T13:51:49.956491+00:00",
      "payload": {
        "actor": {
          "identifier": "phase-2-workflow-v1",
          "kind": "system"
        },
        "candidate_content_hash": "8267bca5c64a9eb10f1b427a21a150f224282e7e66365ae9e91c093ecf92da78",
        "conjecture_id": "2cc93923-92d4-401b-9d6e-7c2195ab54cf",
        "event_id": "e33b456d-5b60-468a-bad8-a044e6ed1df5",
        "expected_previous_sequence": 1,
        "from": "draft",
        "guard_record_refs": [
          {
            "content_sha256": "051c0193f23d0b0e3a5363e4179d9ebb64d8e095f3c99b2059f73b8eeff02592",
            "record_id": "635f8e9a-0c60-488b-89b5-7176733fd6f0",
            "record_type": "conjecture_generation_run"
          }
        ],
        "idempotency_key": "2cc93923-92d4-401b-9d6e-7c2195ab54cf:1:generated",
        "previous_event_sha256": "c2d7a819acdb66adfb5eaad54eb861dc877bb923893a2d58234d041c174eccb0",
        "reason": "Complete unproved proposal; deterministic Phase 2 type/source/assumption gate only.",
        "sequence": 2,
        "to": "generated",
        "version": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "e33b456d-5b60-468a-bad8-a044e6ed1df5",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "d53d97e77e33b51445c3aa81cd57963987955ab80157794dd978603b01dc7506",
      "created_at": "2026-11-27T13:51:49.956491+00:00",
      "payload": {
        "actor": {
          "identifier": "phase-2-workflow-v1",
          "kind": "system"
        },
        "candidate_content_hash": "8267bca5c64a9eb10f1b427a21a150f224282e7e66365ae9e91c093ecf92da78",
        "conjecture_id": "2cc93923-92d4-401b-9d6e-7c2195ab54cf",
        "event_id": "03dc0365-a1bf-412e-8c58-28483e106587",
        "expected_previous_sequence": 2,
        "from": "generated",
        "guard_record_refs": [
          {
            "content_sha256": "051c0193f23d0b0e3a5363e4179d9ebb64d8e095f3c99b2059f73b8eeff02592",
            "record_id": "635f8e9a-0c60-488b-89b5-7176733fd6f0",
            "record_type": "conjecture_generation_run"
          }
        ],
        "idempotency_key": "2cc93923-92d4-401b-9d6e-7c2195ab54cf:1:schema_validated",
        "previous_event_sha256": "c0f1be308da5030659f48d64d3b1320b167d120dfc222f1108158b821400abeb",
        "reason": "Complete unproved proposal; deterministic Phase 2 type/source/assumption gate only.",
        "sequence": 3,
        "to": "schema_validated",
        "version": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "03dc0365-a1bf-412e-8c58-28483e106587",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "4988cb4da85b7b319d1d65a5db4c83890f47e8673313ebe15518677224368c65",
      "created_at": "2026-11-28T01:09:18.269849+00:00",
      "payload": {
        "actor": {
          "identifier": "conjecture-critic-v1",
          "kind": "system"
        },
        "candidate_content_hash": "8267bca5c64a9eb10f1b427a21a150f224282e7e66365ae9e91c093ecf92da78",
        "conjecture_id": "2cc93923-92d4-401b-9d6e-7c2195ab54cf",
        "event_id": "42e90ca7-38c6-4971-9d07-69e29772166c",
        "expected_previous_sequence": 3,
        "from": "schema_validated",
        "guard_record_refs": [
          {
            "content_sha256": "b09be1cd2ee261c9e72daba283012fe2f0113cdb0b37e7a3a58d22c395b1012f",
            "record_id": "ab9935f6-a900-4996-8e5a-c7595ea6f2b1",
            "record_type": "conjecture_critic_report"
          }
        ],
        "idempotency_key": "submodularity-critic",
        "previous_event_sha256": "d53d97e77e33b51445c3aa81cd57963987955ab80157794dd978603b01dc7506",
        "reason": "Phase 3 audit/decision; no theorem, proof or evidence modification.",
        "sequence": 4,
        "to": "critic_reviewed",
        "version": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "42e90ca7-38c6-4971-9d07-69e29772166c",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    }
  ],
  "readiness": {
    "content_sha256": "986145de01add948a58301d1ae92277d1d1dc6e61baa8e4655df152c123f6c22",
    "created_at": "2026-11-28T14:31:04.104190+00:00",
    "payload": {
      "candidate": {
        "candidate_content_hash": "8267bca5c64a9eb10f1b427a21a150f224282e7e66365ae9e91c093ecf92da78",
        "conjecture_id": "2cc93923-92d4-401b-9d6e-7c2195ab54cf",
        "version": 1
      },
      "findings": [
        {
          "category": "permission",
          "code": "state_not_approved_for_proof_handoff",
          "severity": "blocking"
        },
        {
          "category": "permission",
          "code": "critic_blocking_or_unresolved",
          "severity": "blocking"
        },
        {
          "category": "permission",
          "code": "counterexample_not_clear",
          "severity": "blocking"
        },
        {
          "category": "permission",
          "code": "counterexample_effective_coverage_not_confirmed",
          "severity": "blocking"
        },
        {
          "category": "permission",
          "code": "unresolved_numerical_conflict",
          "severity": "blocking"
        },
        {
          "category": "permission",
          "code": "proof_handoff_acceptance_missing",
          "severity": "blocking"
        },
        {
          "category": "formalization",
          "code": "observational_ast_requires_exact_mathematical_definitions",
          "severity": "blocking"
        }
      ],
      "fixture_only": false,
      "formal_verification": false,
      "observation_taint": true,
      "source_context": {
        "kind": "existing_registry",
        "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-4-phase-4b\\registry",
        "search_run": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-4-phase-4a\\final-acceptance\\real-cases\\submodularity\\search-runs\\98a233d2-72c7-4e5f-bd7f-abd05b06c653.json"
      },
      "source_context_hash": "299cc40e153709600b3a5b4dd88862666cbca038a9ca20a01a86b2551051da6e",
      "status": "blocked"
    },
    "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
    "record_id": "9ea88d34-527f-425c-a6d7-35aebf83ce7d",
    "record_type": "proof_readiness_report",
    "schema_version": 1
  }
}
```

这些记录不会因 Dossier 导出而被修改或追加批准。
