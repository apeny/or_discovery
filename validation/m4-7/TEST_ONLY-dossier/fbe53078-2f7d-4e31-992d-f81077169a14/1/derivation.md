# 推导与审查

[研究材料索引](README.md)

版本与证据范围：

```json
{
  "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
  "candidate_ref": {
    "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
    "version": 1,
    "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed"
  },
  "mode": "proof_package_bound",
  "fixture_only": true,
  "formal_verification": false
}
```

**unresolved：现有记录没有经过确认的解析推导。** 不从数值差分、Mock 文本或 Critic 通过编造证明。

以下是现有 Critic、人工记录和门禁诊断，审核并不等于证明：

```json
{
  "critic_reports": [
    {
      "content_sha256": "fb10ccf90f4a707b16644f594145c2bb9375d8bbb5136a7ceb67fecbd6f299b8",
      "created_at": "2026-11-28T09:27:47.834486+00:00",
      "payload": {
        "advisory_generation_run_ref": null,
        "bundle_ref": {
          "content_sha256": "897903f07a4aad57b9009629a562102d82ee158c7e816f1e84214ceaf46c7972",
          "record_id": "a85f8f98-ab66-4cbb-8e84-63a7425e2f57",
          "record_type": "evidence_bundle"
        },
        "candidate": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "checks": {
          "assumption_completeness": {
            "finding_ids": [],
            "reason": "TEST ONLY legal readiness fixture, not a research Critic conclusion.",
            "status": "pass"
          },
          "counterexample_conflict": {
            "finding_ids": [],
            "reason": "TEST ONLY legal readiness fixture, not a research Critic conclusion.",
            "status": "pass"
          },
          "coverage_and_precision": {
            "finding_ids": [],
            "reason": "TEST ONLY legal readiness fixture, not a research Critic conclusion.",
            "status": "pass"
          },
          "evidence_consistency": {
            "finding_ids": [],
            "reason": "TEST ONLY legal readiness fixture, not a research Critic conclusion.",
            "status": "pass"
          },
          "mathematical_expression": {
            "finding_ids": [],
            "reason": "TEST ONLY legal readiness fixture, not a research Critic conclusion.",
            "status": "pass"
          },
          "model_compatibility": {
            "finding_ids": [],
            "reason": "TEST ONLY legal readiness fixture, not a research Critic conclusion.",
            "status": "pass"
          },
          "provenance_and_freshness": {
            "finding_ids": [],
            "reason": "TEST ONLY legal readiness fixture, not a research Critic conclusion.",
            "status": "pass"
          },
          "quantifiers": {
            "finding_ids": [],
            "reason": "TEST ONLY legal readiness fixture, not a research Critic conclusion.",
            "status": "pass"
          },
          "structure": {
            "finding_ids": [],
            "reason": "TEST ONLY legal readiness fixture, not a research Critic conclusion.",
            "status": "pass"
          }
        },
        "counterexample_result_ref": {
          "content_sha256": "ca26a0718d020006a670c787d6151b6f9b3108fe00a38617578734a5747d3a8e",
          "record_id": "2f163b7c-7605-4d86-8736-21393f0480f1",
          "record_type": "proof_counterexample_view"
        },
        "critic_report_id": "3ac4cb87-1e01-49c6-915b-36aab75adc8b",
        "critic_source_hash": "a2425f18c7fb2588ef787e967f31afb76eb6587a8e11dafb409780975d782b4c",
        "critic_version": "TEST_ONLY",
        "evidence_level": "experimentally_observed",
        "findings": [],
        "formal_verification": false,
        "method": "deterministic_rules",
        "recommendation": "TEST ONLY independent bounded arithmetic goal.",
        "verdict": "pass_with_limits"
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "3ac4cb87-1e01-49c6-915b-36aab75adc8b",
      "record_type": "conjecture_critic_report",
      "schema_version": 1
    }
  ],
  "human_reviews": [
    {
      "content_sha256": "e5241ea30e984652a20dde147bcd2311ee7e29a9a2ca20c83dfce6cba7c6d064",
      "created_at": "2026-11-28T09:27:47.834486+00:00",
      "payload": {
        "acknowledgement": "numerical_evidence_is_not_proof",
        "bundle_ref": {
          "content_sha256": "897903f07a4aad57b9009629a562102d82ee158c7e816f1e84214ceaf46c7972",
          "record_id": "a85f8f98-ab66-4cbb-8e84-63a7425e2f57",
          "record_type": "evidence_bundle"
        },
        "candidate": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "comments": "TEST ONLY approval inside isolated fixture; not a real user decision.",
        "counterexample_result_ref": null,
        "critic_report_ref": {
          "content_sha256": "fb10ccf90f4a707b16644f594145c2bb9375d8bbb5136a7ceb67fecbd6f299b8",
          "record_id": "3ac4cb87-1e01-49c6-915b-36aab75adc8b",
          "record_type": "conjecture_critic_report"
        },
        "decision": "accept",
        "human_review_id": "9cb77f66-3144-42cf-be8a-46056a4befb7",
        "policy_version": "TEST_ONLY",
        "requested_changes": [],
        "requested_state_change": {
          "from": "critic_reviewed",
          "to": "human_reviewed"
        },
        "reviewed_at": "2026-11-28T09:27:47.834486+00:00",
        "reviewer": {
          "authentication": "local_assertion",
          "display_name": "TEST ONLY synthetic reviewer",
          "identity_evidence": null,
          "reviewer_id": "TEST_ONLY_NOT_USER"
        },
        "scope": "review_for_testing"
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "9cb77f66-3144-42cf-be8a-46056a4befb7",
      "record_type": "conjecture_human_review",
      "schema_version": 1
    },
    {
      "content_sha256": "66b6c8942e42edf6d08346c8105e194ca329ee0ea10ac4dce0fb316bf250c85f",
      "created_at": "2026-11-28T09:27:47.834486+00:00",
      "payload": {
        "acknowledgement": "numerical_evidence_is_not_proof",
        "bundle_ref": {
          "content_sha256": "897903f07a4aad57b9009629a562102d82ee158c7e816f1e84214ceaf46c7972",
          "record_id": "a85f8f98-ab66-4cbb-8e84-63a7425e2f57",
          "record_type": "evidence_bundle"
        },
        "candidate": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "comments": "TEST ONLY approval inside isolated fixture; not a real user decision.",
        "counterexample_result_ref": {
          "content_sha256": "ca26a0718d020006a670c787d6151b6f9b3108fe00a38617578734a5747d3a8e",
          "record_id": "2f163b7c-7605-4d86-8736-21393f0480f1",
          "record_type": "proof_counterexample_view"
        },
        "critic_report_ref": {
          "content_sha256": "fb10ccf90f4a707b16644f594145c2bb9375d8bbb5136a7ceb67fecbd6f299b8",
          "record_id": "3ac4cb87-1e01-49c6-915b-36aab75adc8b",
          "record_type": "conjecture_critic_report"
        },
        "decision": "accept",
        "human_review_id": "1e9cf265-8f67-4ba1-87a0-9728f90f6793",
        "policy_version": "TEST_ONLY",
        "requested_changes": [],
        "requested_state_change": {
          "from": "counterexample_tested",
          "to": "approved_for_proof_handoff"
        },
        "reviewed_at": "2026-11-28T09:27:47.834486+00:00",
        "reviewer": {
          "authentication": "local_assertion",
          "display_name": "TEST ONLY synthetic reviewer",
          "identity_evidence": null,
          "reviewer_id": "TEST_ONLY_NOT_USER"
        },
        "scope": "proof_handoff"
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "1e9cf265-8f67-4ba1-87a0-9728f90f6793",
      "record_type": "conjecture_human_review",
      "schema_version": 1
    }
  ],
  "state_events": [
    {
      "content_sha256": "44a5befaa36ff442db6fe0525dfcde07d5a5cf5dfdb9993a4a1176f1f64999dd",
      "created_at": "2026-11-28T09:27:47.835483+00:00",
      "payload": {
        "actor": {
          "identifier": "TEST_ONLY",
          "kind": "system"
        },
        "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
        "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
        "event_id": "3be58aa3-8cb4-41be-a13b-667f85b90e49",
        "expected_previous_sequence": 0,
        "from": null,
        "guard_record_refs": [],
        "idempotency_key": "TEST-1",
        "previous_event_sha256": null,
        "reason": "TEST ONLY isolated state chain.",
        "sequence": 1,
        "to": "draft",
        "version": 1
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "3be58aa3-8cb4-41be-a13b-667f85b90e49",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "9e6c46471c6746f8b0c046f91c13f1ada6b9f9ba5a96c76feb8fd9f0db54f19f",
      "created_at": "2026-11-28T09:27:47.835483+00:00",
      "payload": {
        "actor": {
          "identifier": "TEST_ONLY",
          "kind": "system"
        },
        "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
        "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
        "event_id": "1c2b945e-5028-4e0d-801f-f4310c561fdd",
        "expected_previous_sequence": 1,
        "from": "draft",
        "guard_record_refs": [],
        "idempotency_key": "TEST-2",
        "previous_event_sha256": "44a5befaa36ff442db6fe0525dfcde07d5a5cf5dfdb9993a4a1176f1f64999dd",
        "reason": "TEST ONLY isolated state chain.",
        "sequence": 2,
        "to": "generated",
        "version": 1
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "1c2b945e-5028-4e0d-801f-f4310c561fdd",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "344239ebc7f113721fa05091353623fb4424e7b8085003b22bada2d18a24fafd",
      "created_at": "2026-11-28T09:27:47.835483+00:00",
      "payload": {
        "actor": {
          "identifier": "TEST_ONLY",
          "kind": "system"
        },
        "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
        "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
        "event_id": "cd49e512-dc5c-4af0-8e09-2823acb51570",
        "expected_previous_sequence": 2,
        "from": "generated",
        "guard_record_refs": [],
        "idempotency_key": "TEST-3",
        "previous_event_sha256": "9e6c46471c6746f8b0c046f91c13f1ada6b9f9ba5a96c76feb8fd9f0db54f19f",
        "reason": "TEST ONLY isolated state chain.",
        "sequence": 3,
        "to": "schema_validated",
        "version": 1
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "cd49e512-dc5c-4af0-8e09-2823acb51570",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "38fa10edce849bd8a4db1248c637eb40a2d3d0aa0c9e4a534f230b29d6bd7cce",
      "created_at": "2026-11-28T09:27:47.835483+00:00",
      "payload": {
        "actor": {
          "identifier": "TEST_ONLY",
          "kind": "system"
        },
        "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
        "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
        "event_id": "2f9544eb-ba97-4d36-a9ef-a6f185a7ac71",
        "expected_previous_sequence": 3,
        "from": "schema_validated",
        "guard_record_refs": [
          {
            "content_sha256": "fb10ccf90f4a707b16644f594145c2bb9375d8bbb5136a7ceb67fecbd6f299b8",
            "record_id": "3ac4cb87-1e01-49c6-915b-36aab75adc8b",
            "record_type": "conjecture_critic_report"
          }
        ],
        "idempotency_key": "TEST-4",
        "previous_event_sha256": "344239ebc7f113721fa05091353623fb4424e7b8085003b22bada2d18a24fafd",
        "reason": "TEST ONLY isolated state chain.",
        "sequence": 4,
        "to": "critic_reviewed",
        "version": 1
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "2f9544eb-ba97-4d36-a9ef-a6f185a7ac71",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "a36a7d0974759dee29789a912c7d5f166bfc15a08d6d92859c2a58ea54b92b88",
      "created_at": "2026-11-28T09:27:47.835483+00:00",
      "payload": {
        "actor": {
          "identifier": "TEST_ONLY",
          "kind": "human"
        },
        "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
        "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
        "event_id": "39c7cfea-a4c6-42ae-94a3-ddc99f96a1f3",
        "expected_previous_sequence": 4,
        "from": "critic_reviewed",
        "guard_record_refs": [
          {
            "content_sha256": "e5241ea30e984652a20dde147bcd2311ee7e29a9a2ca20c83dfce6cba7c6d064",
            "record_id": "9cb77f66-3144-42cf-be8a-46056a4befb7",
            "record_type": "conjecture_human_review"
          }
        ],
        "idempotency_key": "TEST-5",
        "previous_event_sha256": "38fa10edce849bd8a4db1248c637eb40a2d3d0aa0c9e4a534f230b29d6bd7cce",
        "reason": "TEST ONLY isolated state chain.",
        "sequence": 5,
        "to": "human_reviewed",
        "version": 1
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "39c7cfea-a4c6-42ae-94a3-ddc99f96a1f3",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "297dd9d2c1921733e60aa2c32cc0e5439e0f08ca5f82a20ca550c3a38c7987cd",
      "created_at": "2026-11-28T09:27:47.836481+00:00",
      "payload": {
        "actor": {
          "identifier": "TEST_ONLY",
          "kind": "system"
        },
        "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
        "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
        "event_id": "c30c8231-21d8-4bad-8110-c9def7a47464",
        "expected_previous_sequence": 5,
        "from": "human_reviewed",
        "guard_record_refs": [],
        "idempotency_key": "TEST-6",
        "previous_event_sha256": "a36a7d0974759dee29789a912c7d5f166bfc15a08d6d92859c2a58ea54b92b88",
        "reason": "TEST ONLY isolated state chain.",
        "sequence": 6,
        "to": "queued_for_counterexample",
        "version": 1
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "c30c8231-21d8-4bad-8110-c9def7a47464",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "d8b81c808ed05b4e572b6ef43584311cd8e96f0ea7d9fe213e009895c29bdcae",
      "created_at": "2026-11-28T09:27:47.836481+00:00",
      "payload": {
        "actor": {
          "identifier": "TEST_ONLY",
          "kind": "system"
        },
        "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
        "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
        "event_id": "38129168-e3a1-4112-a5f2-191d675b70cd",
        "expected_previous_sequence": 6,
        "from": "queued_for_counterexample",
        "guard_record_refs": [
          {
            "content_sha256": "ca26a0718d020006a670c787d6151b6f9b3108fe00a38617578734a5747d3a8e",
            "record_id": "2f163b7c-7605-4d86-8736-21393f0480f1",
            "record_type": "proof_counterexample_view"
          }
        ],
        "idempotency_key": "TEST-7",
        "previous_event_sha256": "297dd9d2c1921733e60aa2c32cc0e5439e0f08ca5f82a20ca550c3a38c7987cd",
        "reason": "TEST ONLY isolated state chain.",
        "sequence": 7,
        "to": "counterexample_tested",
        "version": 1
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "38129168-e3a1-4112-a5f2-191d675b70cd",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    },
    {
      "content_sha256": "c73c0c47e91309a9e4f4b78e178c50bf90136997d9efd4e3186e76578598b8cb",
      "created_at": "2026-11-28T09:27:47.836481+00:00",
      "payload": {
        "actor": {
          "identifier": "TEST_ONLY",
          "kind": "human"
        },
        "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
        "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
        "event_id": "40f8aeb9-3146-47fe-97c0-af7014381089",
        "expected_previous_sequence": 7,
        "from": "counterexample_tested",
        "guard_record_refs": [
          {
            "content_sha256": "66b6c8942e42edf6d08346c8105e194ca329ee0ea10ac4dce0fb316bf250c85f",
            "record_id": "1e9cf265-8f67-4ba1-87a0-9728f90f6793",
            "record_type": "conjecture_human_review"
          }
        ],
        "idempotency_key": "TEST-8",
        "previous_event_sha256": "d8b81c808ed05b4e572b6ef43584311cd8e96f0ea7d9fe213e009895c29bdcae",
        "reason": "TEST ONLY isolated state chain.",
        "sequence": 8,
        "to": "approved_for_proof_handoff",
        "version": 1
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "40f8aeb9-3146-47fe-97c0-af7014381089",
      "record_type": "conjecture_state_transition",
      "schema_version": 1
    }
  ],
  "readiness": {
    "content_sha256": "4e062460cbca3fd7d680dcec1143d92a958f2372d35b5eba05c9b7fb8fe270c7",
    "created_at": "2026-11-28T14:31:22.985242+00:00",
    "payload": {
      "candidate": {
        "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
        "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
        "version": 1
      },
      "findings": [],
      "fixture_only": true,
      "formal_verification": false,
      "observation_taint": false,
      "source_context": {
        "file_sha256": "0430690e4e6b1ec732b0c17975a9b600e7d5953c92f902172fe84ddf770cc891",
        "kind": "test_snapshot",
        "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\TEST_ONLY\\TEST_ONLY-proof-context.json"
      },
      "source_context_hash": "0ead68188fc0d9ea076cbf3a06e44aac8f43fa1b20b7bc2979855d0d54073ec6",
      "status": "ready_for_preparation"
    },
    "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
    "record_id": "64adf37e-bc3b-426e-a4b6-582b16150e4e",
    "record_type": "proof_readiness_report",
    "schema_version": 1
  }
}
```

这些记录不会因 Dossier 导出而被修改或追加批准。
