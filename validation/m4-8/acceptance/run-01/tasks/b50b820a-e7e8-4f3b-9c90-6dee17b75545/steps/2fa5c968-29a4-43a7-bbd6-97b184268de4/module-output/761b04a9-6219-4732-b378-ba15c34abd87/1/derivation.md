# 推导与审查

[研究材料索引](README.md)

版本与证据范围：

```json
{
  "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
  "candidate_ref": {
    "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
    "version": 1,
    "candidate_content_hash": "6b2d3496394c4a124f6ddcf95edd2b239a5d4be3475a8864b18e85270c9c0b5c"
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
      "content_sha256": "2cc33a9a2559138b801d3265c1d65be18a82ed25545f10d07de246f7c4dca261",
      "created_at": "2026-11-28T01:09:16.309356+00:00",
      "payload": {
        "advisory_generation_run_ref": null,
        "bundle_ref": {
          "content_sha256": "b943240b2dad14df303da24cf515a026780a14642e959840e6d5c369ca4c0b9b",
          "record_id": "9d271f42-799e-454c-a950-0086f429647e",
          "record_type": "evidence_bundle"
        },
        "candidate": {
          "candidate_content_hash": "6b2d3496394c4a124f6ddcf95edd2b239a5d4be3475a8864b18e85270c9c0b5c",
          "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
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
              "f:1509693f4a5fc11cf9ba891b"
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
        "critic_report_id": "8fa2014e-2cf3-4c17-b9ff-4e56fb177500",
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
              "e:1b6774e4aeb52facc2a0e8e2d759d809c6ebbb2ef243fbe72e4bf54c11c9ed95"
            ],
            "finding_id": "f:1509693f4a5fc11cf9ba891b",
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
      "record_id": "8fa2014e-2cf3-4c17-b9ff-4e56fb177500",
      "record_type": "conjecture_critic_report",
      "schema_version": 1
    }
  ],
  "human_reviews": [],
  "state_events": [
    {
      "content_sha256": "418500f9055b1e9c2c3f2d4b65601bfee399284a7f10bb1f402962352e3ce56d",
      "created_at": "2026-11-27T13:51:48.316892+00:00",
      "payload": {
        "actor": {
          "identifier": "phase-2-workflow-v1",
          "kind": "system"
        },
        "candidate_content_hash": "6b2d3496394c4a124f6ddcf95edd2b239a5d4be3475a8864b18e85270c9c0b5c",
        "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
        "event_id": "bfba4818-0f95-4cac-839a-ec00a78257e7",
        "expected_previous_sequence": 0,
        "from": null,
        "guard_record_refs": [
          {
            "content_sha256": "cc6bab608b4da9df421b9a02aa768903c052d286f55965ed31228ef766f9d5d3",
            "record_id": "7772b4ab-35a5-4637-a9e1-cec21bff7ca4",
            "record_type": "conjecture_generation_run"
          }
        ],
        "idempotency_key": "761b04a9-6219-4732-b378-ba15c34abd87:1:draft",
        "previous_event_sha256": null,
        "reason": "Complete unproved proposal; deterministic Phase 2 type/source/assumption gate only.",
        "sequence": 1,
        "to": "draft",
        "version": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "bfba4818-0f95-4cac-839a-ec00a78257e7",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "ee63a306a9cedde0b877a007884f6d16abe6f278d2bfe2a3d7440c96a741dfcb",
      "created_at": "2026-11-27T13:51:48.317861+00:00",
      "payload": {
        "actor": {
          "identifier": "phase-2-workflow-v1",
          "kind": "system"
        },
        "candidate_content_hash": "6b2d3496394c4a124f6ddcf95edd2b239a5d4be3475a8864b18e85270c9c0b5c",
        "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
        "event_id": "47dbc2dc-499b-45cf-8973-a3746a4ed753",
        "expected_previous_sequence": 1,
        "from": "draft",
        "guard_record_refs": [
          {
            "content_sha256": "cc6bab608b4da9df421b9a02aa768903c052d286f55965ed31228ef766f9d5d3",
            "record_id": "7772b4ab-35a5-4637-a9e1-cec21bff7ca4",
            "record_type": "conjecture_generation_run"
          }
        ],
        "idempotency_key": "761b04a9-6219-4732-b378-ba15c34abd87:1:generated",
        "previous_event_sha256": "418500f9055b1e9c2c3f2d4b65601bfee399284a7f10bb1f402962352e3ce56d",
        "reason": "Complete unproved proposal; deterministic Phase 2 type/source/assumption gate only.",
        "sequence": 2,
        "to": "generated",
        "version": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "47dbc2dc-499b-45cf-8973-a3746a4ed753",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "0509dd88e2707421c45363c69211605d894d5de58d48d43a7ba9b375dad82fd4",
      "created_at": "2026-11-27T13:51:48.317861+00:00",
      "payload": {
        "actor": {
          "identifier": "phase-2-workflow-v1",
          "kind": "system"
        },
        "candidate_content_hash": "6b2d3496394c4a124f6ddcf95edd2b239a5d4be3475a8864b18e85270c9c0b5c",
        "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
        "event_id": "c62fcd54-cb99-4af4-9fd8-c28ed12054d6",
        "expected_previous_sequence": 2,
        "from": "generated",
        "guard_record_refs": [
          {
            "content_sha256": "cc6bab608b4da9df421b9a02aa768903c052d286f55965ed31228ef766f9d5d3",
            "record_id": "7772b4ab-35a5-4637-a9e1-cec21bff7ca4",
            "record_type": "conjecture_generation_run"
          }
        ],
        "idempotency_key": "761b04a9-6219-4732-b378-ba15c34abd87:1:schema_validated",
        "previous_event_sha256": "ee63a306a9cedde0b877a007884f6d16abe6f278d2bfe2a3d7440c96a741dfcb",
        "reason": "Complete unproved proposal; deterministic Phase 2 type/source/assumption gate only.",
        "sequence": 3,
        "to": "schema_validated",
        "version": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "c62fcd54-cb99-4af4-9fd8-c28ed12054d6",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "15f46cc4fa467adb888aa304fe008f7653b9d012ebbe7e12b79a8e55464a51d9",
      "created_at": "2026-11-28T01:09:16.324343+00:00",
      "payload": {
        "actor": {
          "identifier": "conjecture-critic-v1",
          "kind": "system"
        },
        "candidate_content_hash": "6b2d3496394c4a124f6ddcf95edd2b239a5d4be3475a8864b18e85270c9c0b5c",
        "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
        "event_id": "3db2ca6b-1338-458b-ba37-19fb4d7da810",
        "expected_previous_sequence": 3,
        "from": "schema_validated",
        "guard_record_refs": [
          {
            "content_sha256": "2cc33a9a2559138b801d3265c1d65be18a82ed25545f10d07de246f7c4dca261",
            "record_id": "8fa2014e-2cf3-4c17-b9ff-4e56fb177500",
            "record_type": "conjecture_critic_report"
          }
        ],
        "idempotency_key": "monotonicity-critic",
        "previous_event_sha256": "0509dd88e2707421c45363c69211605d894d5de58d48d43a7ba9b375dad82fd4",
        "reason": "Phase 3 audit/decision; no theorem, proof or evidence modification.",
        "sequence": 4,
        "to": "critic_reviewed",
        "version": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "3db2ca6b-1338-458b-ba37-19fb4d7da810",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "c2ebfb633fa4d35e3c481e64886d506825ea2c8852d51654fe87af602bc57cfe",
      "created_at": "2026-11-28T05:11:54.473088+00:00",
      "payload": {
        "actor": {
          "identifier": "phase4b-refinement-controller",
          "kind": "system"
        },
        "candidate_content_hash": "6b2d3496394c4a124f6ddcf95edd2b239a5d4be3475a8864b18e85270c9c0b5c",
        "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
        "event_id": "519bbb43-7725-4127-ab7b-95e5c65d8bc6",
        "expected_previous_sequence": 4,
        "from": "critic_reviewed",
        "guard_record_refs": [
          {
            "content_sha256": "0b83803f02581b91231cfd96c2806451b8c131b292c059cd9a7c4c87b17adb8f",
            "record_id": "531a6feb-628f-4338-bcd7-bad0b3e0cd8e",
            "record_type": "conjecture_refinement"
          }
        ],
        "idempotency_key": "761b04a9-6219-4732-b378-ba15c34abd87:1:refined",
        "previous_event_sha256": "15f46cc4fa467adb888aa304fe008f7653b9d012ebbe7e12b79a8e55464a51d9",
        "reason": "Evidence-grounded new version; no approval or proof.",
        "sequence": 5,
        "to": "refined",
        "version": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "519bbb43-7725-4127-ab7b-95e5c65d8bc6",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "0c811e591d9dc50eeb46724c4b6fd59ee3ba0e41dab6cf6982ba66a8637aa987",
      "created_at": "2026-11-28T05:11:54.473088+00:00",
      "payload": {
        "actor": {
          "identifier": "phase4b-refinement-controller",
          "kind": "system"
        },
        "candidate_content_hash": "690b1fec3ff7aa590b4aea75936adc924974e6f340b637a15793f3a4d52f2500",
        "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
        "event_id": "74029ce4-5ed6-419b-92e7-26084a44089b",
        "expected_previous_sequence": 5,
        "from": null,
        "guard_record_refs": [
          {
            "content_sha256": "0b83803f02581b91231cfd96c2806451b8c131b292c059cd9a7c4c87b17adb8f",
            "record_id": "531a6feb-628f-4338-bcd7-bad0b3e0cd8e",
            "record_type": "conjecture_refinement"
          },
          {
            "content_sha256": "bd301301ae125758379bd8801455963b78ac88e3afbc37be1023ee4e32ba5a7f",
            "record_id": "b2e43eac-bded-47ee-8786-22f2218cacdb",
            "record_type": "conjecture_critic_report"
          }
        ],
        "idempotency_key": "761b04a9-6219-4732-b378-ba15c34abd87:2:draft",
        "previous_event_sha256": "c2ebfb633fa4d35e3c481e64886d506825ea2c8852d51654fe87af602bc57cfe",
        "reason": "Evidence-grounded new version; no approval or proof.",
        "sequence": 6,
        "to": "draft",
        "version": 2
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "74029ce4-5ed6-419b-92e7-26084a44089b",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "51122d1b1cc8a5308213f4f94a3ffbf026a449f6203d1f1be56a80e32215fe8e",
      "created_at": "2026-11-28T05:11:54.473088+00:00",
      "payload": {
        "actor": {
          "identifier": "phase4b-refinement-controller",
          "kind": "system"
        },
        "candidate_content_hash": "690b1fec3ff7aa590b4aea75936adc924974e6f340b637a15793f3a4d52f2500",
        "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
        "event_id": "252bea03-74b2-4644-84ed-8d04311cdbf6",
        "expected_previous_sequence": 6,
        "from": "draft",
        "guard_record_refs": [
          {
            "content_sha256": "0b83803f02581b91231cfd96c2806451b8c131b292c059cd9a7c4c87b17adb8f",
            "record_id": "531a6feb-628f-4338-bcd7-bad0b3e0cd8e",
            "record_type": "conjecture_refinement"
          },
          {
            "content_sha256": "bd301301ae125758379bd8801455963b78ac88e3afbc37be1023ee4e32ba5a7f",
            "record_id": "b2e43eac-bded-47ee-8786-22f2218cacdb",
            "record_type": "conjecture_critic_report"
          }
        ],
        "idempotency_key": "761b04a9-6219-4732-b378-ba15c34abd87:2:generated",
        "previous_event_sha256": "0c811e591d9dc50eeb46724c4b6fd59ee3ba0e41dab6cf6982ba66a8637aa987",
        "reason": "Evidence-grounded new version; no approval or proof.",
        "sequence": 7,
        "to": "generated",
        "version": 2
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "252bea03-74b2-4644-84ed-8d04311cdbf6",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "6bdb0721b79ba20894a527e933523b5d7e6f8b36feddcd2f3a9958926c6257dc",
      "created_at": "2026-11-28T05:11:54.473088+00:00",
      "payload": {
        "actor": {
          "identifier": "phase4b-refinement-controller",
          "kind": "system"
        },
        "candidate_content_hash": "690b1fec3ff7aa590b4aea75936adc924974e6f340b637a15793f3a4d52f2500",
        "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
        "event_id": "2ab3ba8f-47c2-4824-bebd-be5c52aaa9a0",
        "expected_previous_sequence": 7,
        "from": "generated",
        "guard_record_refs": [
          {
            "content_sha256": "0b83803f02581b91231cfd96c2806451b8c131b292c059cd9a7c4c87b17adb8f",
            "record_id": "531a6feb-628f-4338-bcd7-bad0b3e0cd8e",
            "record_type": "conjecture_refinement"
          },
          {
            "content_sha256": "bd301301ae125758379bd8801455963b78ac88e3afbc37be1023ee4e32ba5a7f",
            "record_id": "b2e43eac-bded-47ee-8786-22f2218cacdb",
            "record_type": "conjecture_critic_report"
          }
        ],
        "idempotency_key": "761b04a9-6219-4732-b378-ba15c34abd87:2:schema_validated",
        "previous_event_sha256": "51122d1b1cc8a5308213f4f94a3ffbf026a449f6203d1f1be56a80e32215fe8e",
        "reason": "Evidence-grounded new version; no approval or proof.",
        "sequence": 8,
        "to": "schema_validated",
        "version": 2
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "2ab3ba8f-47c2-4824-bebd-be5c52aaa9a0",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "fa26b1864cfd7233357acafcfe67ef71fe092824624b85a6dc733572479f7197",
      "created_at": "2026-11-28T05:11:54.473088+00:00",
      "payload": {
        "actor": {
          "identifier": "phase4b-refinement-controller",
          "kind": "system"
        },
        "candidate_content_hash": "690b1fec3ff7aa590b4aea75936adc924974e6f340b637a15793f3a4d52f2500",
        "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
        "event_id": "82411814-3219-456c-9e86-13133fff3ae7",
        "expected_previous_sequence": 8,
        "from": "schema_validated",
        "guard_record_refs": [
          {
            "content_sha256": "0b83803f02581b91231cfd96c2806451b8c131b292c059cd9a7c4c87b17adb8f",
            "record_id": "531a6feb-628f-4338-bcd7-bad0b3e0cd8e",
            "record_type": "conjecture_refinement"
          },
          {
            "content_sha256": "bd301301ae125758379bd8801455963b78ac88e3afbc37be1023ee4e32ba5a7f",
            "record_id": "b2e43eac-bded-47ee-8786-22f2218cacdb",
            "record_type": "conjecture_critic_report"
          }
        ],
        "idempotency_key": "761b04a9-6219-4732-b378-ba15c34abd87:2:critic_reviewed",
        "previous_event_sha256": "6bdb0721b79ba20894a527e933523b5d7e6f8b36feddcd2f3a9958926c6257dc",
        "reason": "Evidence-grounded new version; no approval or proof.",
        "sequence": 9,
        "to": "critic_reviewed",
        "version": 2
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "82411814-3219-456c-9e86-13133fff3ae7",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    }
  ],
  "readiness": {
    "content_sha256": "c0807f340d2bdb96a8368304c36b69bd71d0bc3db9b764b64c056ff3ef2532f9",
    "created_at": "2026-11-29T02:15:56.057117+00:00",
    "payload": {
      "candidate": {
        "candidate_content_hash": "6b2d3496394c4a124f6ddcf95edd2b239a5d4be3475a8864b18e85270c9c0b5c",
        "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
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
          "code": "candidate_not_current_head",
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
          "code": "counterexample_search_incomplete",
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
          "category": "permission",
          "code": "state_projection_or_version_mismatch",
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
        "search_run": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-4-phase-4a\\final-acceptance\\real-cases\\monotonicity\\search-runs\\49768a16-e86b-4dbc-ae5f-1bccb9f45678.json"
      },
      "source_context_hash": "cbebc023ab064aadb75a2414a779ba4c8140d02529ad340621a9e7f8d13a2a1b",
      "status": "blocked"
    },
    "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
    "record_id": "efb65441-7bdc-46ca-877c-a70c59dd3cd8",
    "record_type": "proof_readiness_report",
    "schema_version": 1
  }
}
```

这些记录不会因 Dossier 导出而被修改或追加批准。
