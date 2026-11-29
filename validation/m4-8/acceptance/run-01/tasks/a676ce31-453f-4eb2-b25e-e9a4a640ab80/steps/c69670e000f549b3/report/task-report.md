# OR-Discovery Task Report

```json
{
  "task_run_id": "a676ce31-453f-4eb2-b25e-e9a4a640ab80",
  "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
  "task_title": "TEST ONLY T06 Lean success",
  "research_question": "Trace real source boundaries without asserting a new mathematical theorem.",
  "as_of_event_seq": 14,
  "fixture_only": true
}
```

## Three independent state axes

```json
{
  "execution_status": "failed",
  "research_status": "not_started",
  "formal_status": "unsupported",
  "formal_verification": false
}
```

Execution completion is not mathematical truth. Existing source authorities remain unchanged. Numerical observations and no-counterexample results are not proofs. Fixture kernel results never verify real research.

## Steps and attempts

| Stage | Attempt | Execution kind | Status | Started | Completed/confirmed | Duration ms |
| --- | --- | --- | --- | --- | --- | --- |
| proof_handoff | 1 | executed_operation | completed | 2026-11-29T02:37:24.711809+00:00 | 2026-11-29T02:37:43.369648+00:00 | 10204 |
| proof_receive | 1 | executed_operation | completed | 2026-11-29T02:37:44.084660+00:00 | 2026-11-29T02:38:00.321282+00:00 | 9067 |
| lean_verification | 1 | executed_operation | failed | 2026-11-29T02:38:00.900733+00:00 | 2026-11-29T02:38:29.318641+00:00 | 23998 |
| finalization | 1 | executed_operation | completed | 2026-11-29T02:46:07.561764+00:00 | 2026-11-29T02:46:21.904161+00:00 | 14037 |

Unknown timestamps/durations are null. Recovered completion time is confirmation time; original runtime may be unknown. observed_existing_record means a saved result was read, not that the historical mathematical computation ran again.

## Inputs and outputs

See [artifacts.json](artifacts.json) for full paths, hashes, sizes, producing steps and source references.

## Source observations and unresolved questions

```json
{
  "source_observations": [
    {
      "digest": "14459e0eab01be48403839c549430bacc094227466c4d3c472d0a3944d9d31db",
      "facts": {
        "candidate_ref": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "dossier_hash": null,
        "evidence_level": null,
        "formal_status": null,
        "issues": [
          "isolated_test_fixture_not_research_authority"
        ],
        "job_id": null,
        "proof_status": null,
        "research_status": null,
        "source_status": "unproved_package",
        "trusted_attestation_scope": null
      },
      "fixture_only": true,
      "identity": {
        "candidate_ref": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "proof_package_hash": "0c339f70474ccff5da28c04c9f51e25939fb998dcace95e2e3d95c5f31c9f973"
      },
      "kind": "proof_package",
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_type": "task_source_observation",
      "schema_version": 1,
      "source_artifacts": [
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\preparation\\proof-packages\\0fd01259-929d-4879-b09c-2d36e4ceff7f\\README.md",
          "sha256": "6bc88432e0268ccb4f0642560c61c32056755592c0d87bd80a9c28d118ac71aa",
          "size_bytes": 425
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\preparation\\proof-packages\\0fd01259-929d-4879-b09c-2d36e4ceff7f\\assumptions.json",
          "sha256": "8345dcf2726fa28890e4d994d89d14821a4be0a454cf462bf1ba2fcf48711023",
          "size_bytes": 119
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\preparation\\proof-packages\\0fd01259-929d-4879-b09c-2d36e4ceff7f\\hashes.json",
          "sha256": "61ef4d94c5472b0c88c092b06ac657118e754ab08069ff7cf4fb953dd2df372b",
          "size_bytes": 976
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\preparation\\proof-packages\\0fd01259-929d-4879-b09c-2d36e4ceff7f\\manifest.json",
          "sha256": "718e811ab3dc5f617d8efe8e7cff83f6b8706e9d47825335638de63187b0f28c",
          "size_bytes": 1356
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\preparation\\proof-packages\\0fd01259-929d-4879-b09c-2d36e4ceff7f\\obligation.json",
          "sha256": "66a15dadacb71abb776806aefcce500064aec1df9028e2613176cc36aaac8fe5",
          "size_bytes": 16491
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\preparation\\proof-packages\\0fd01259-929d-4879-b09c-2d36e4ceff7f\\proof-task.json",
          "sha256": "a0bd7f8fa58fd72e2887164d66c787ff9308118e35186457b571cbe5916e30f9",
          "size_bytes": 942
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\preparation\\proof-packages\\0fd01259-929d-4879-b09c-2d36e4ceff7f\\source-references.json",
          "sha256": "da9e55a8fb36b5160e457e875f56e58365791189299b279b455a4e2beba544dd",
          "size_bytes": 9133
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\preparation\\proof-packages\\0fd01259-929d-4879-b09c-2d36e4ceff7f\\symbol-bindings.json",
          "sha256": "ee31c936ef504109d991f52c2124acb60e12a02c26013edba80c0585e3ba0132",
          "size_bytes": 1521
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\preparation\\proof-packages\\0fd01259-929d-4879-b09c-2d36e4ceff7f\\theorem-statement.lean",
          "sha256": "68c0997f25d2375c9c12855c8f952f55f2acff40cf948733d1ebd8f5b6f77d16",
          "size_bytes": 320
        }
      ],
      "spec": {
        "kind": "proof_package",
        "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\preparation\\proof-packages\\0fd01259-929d-4879-b09c-2d36e4ceff7f"
      }
    },
    {
      "digest": "f36b6ca50c90d31dc48eb3c56569d1e799e2568e463562fee8dc9fa852044819",
      "facts": {
        "candidate_ref": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "dossier_hash": null,
        "evidence_level": null,
        "formal_status": "waiting_for_human",
        "issues": [],
        "job_id": "591446ca-30ed-4496-82dc-836f7517fd41",
        "proof_status": null,
        "research_status": null,
        "source_status": "waiting_for_proof",
        "trusted_attestation_scope": null
      },
      "fixture_only": true,
      "identity": {
        "candidate_ref": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "job_id": "591446ca-30ed-4496-82dc-836f7517fd41",
        "request_hash": "da653206fa557fb8b54cdd627061e5f4f1669c125d20613ee7b18d001469557c"
      },
      "kind": "proof_job",
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_type": "task_source_observation",
      "schema_version": 1,
      "source_artifacts": [
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\request.json",
          "sha256": "511cb4fc930a198ecb4fff2a1cd3dc1bb688e2b080036d1fdbdd071e3f359a3f",
          "size_bytes": 3045
        }
      ],
      "spec": {
        "kind": "proof_job",
        "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41"
      }
    },
    {
      "digest": "8a09902e49f664ccf6675d8839b8db121ab3af54f220d2f43b3ceab180164f63",
      "facts": {
        "candidate_ref": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "dossier_hash": null,
        "evidence_level": null,
        "formal_status": "proof_received",
        "issues": [],
        "job_id": "591446ca-30ed-4496-82dc-836f7517fd41",
        "proof_status": null,
        "research_status": null,
        "source_status": "proof_candidate_received",
        "trusted_attestation_scope": null
      },
      "fixture_only": true,
      "identity": {
        "candidate_ref": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "job_id": "591446ca-30ed-4496-82dc-836f7517fd41",
        "request_hash": "da653206fa557fb8b54cdd627061e5f4f1669c125d20613ee7b18d001469557c",
        "response_hash": "0d51e1bbcb975d2648a0d674d2c4b8930c1c8aa22846048d7d6c77bbe2007ca5"
      },
      "kind": "proof_receipt",
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_type": "task_source_observation",
      "schema_version": 1,
      "source_artifacts": [
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\request.json",
          "sha256": "511cb4fc930a198ecb4fff2a1cd3dc1bb688e2b080036d1fdbdd071e3f359a3f",
          "size_bytes": 3045
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\response\\READY",
          "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
          "size_bytes": 0
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\response\\candidate.lean",
          "sha256": "fe1177114f7ca621dde1480cef60b726bb35fb646c82f18262fdbc3b86552b4c",
          "size_bytes": 170
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\response\\response.json",
          "sha256": "a6abcae8d0ff25370531112be2441a833da8e1884b148c0b473e4500a8bb4ce7",
          "size_bytes": 677
        }
      ],
      "spec": {
        "kind": "proof_receipt",
        "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\response\\response.json"
      }
    },
    {
      "digest": "045fdd65d192e85bdbd9bf013456e173579615b73eb99327e47e2a4c531e8347",
      "facts": {
        "candidate_ref": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "dossier_hash": null,
        "evidence_level": null,
        "formal_status": "unsupported",
        "issues": [
          "proof_verification_incomplete_or_blocked"
        ],
        "job_id": "591446ca-30ed-4496-82dc-836f7517fd41",
        "proof_status": null,
        "research_status": null,
        "source_status": "attestation_invalid",
        "trusted_attestation_scope": null
      },
      "fixture_only": true,
      "identity": {
        "candidate_ref": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "collection_hash": "b92c19d10d014bddf53dff25bb9df13f000b3e3c77c691bea0661cc77520f550",
        "job_id": "591446ca-30ed-4496-82dc-836f7517fd41",
        "request_hash": "da653206fa557fb8b54cdd627061e5f4f1669c125d20613ee7b18d001469557c",
        "response_hash": "0d51e1bbcb975d2648a0d674d2c4b8930c1c8aa22846048d7d6c77bbe2007ca5"
      },
      "kind": "proof_collection",
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_type": "task_source_observation",
      "schema_version": 1,
      "source_artifacts": [
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\collections\\0d47d5f8-0293-4d8b-b2e2-6c5883144947\\collection.json",
          "sha256": "264ac3f6f1d8034cd45d8f653e0a473057b06a97015cf8eae47397b631d7979d",
          "size_bytes": 1619
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\kernel\\2ba3afb9-4925-4b79-9945-52f8164f1200\\attempt.json",
          "sha256": "fb719cd7d6388c41e480ee4ec6653389a82e402a7efdac5013a1609a7be9641e",
          "size_bytes": 1423
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\kernel\\2ba3afb9-4925-4b79-9945-52f8164f1200\\lean-version.log",
          "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
          "size_bytes": 0
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\kernel\\2ba3afb9-4925-4b79-9945-52f8164f1200\\received-proof.lean",
          "sha256": "fe1177114f7ca621dde1480cef60b726bb35fb646c82f18262fdbc3b86552b4c",
          "size_bytes": 170
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\request.json",
          "sha256": "511cb4fc930a198ecb4fff2a1cd3dc1bb688e2b080036d1fdbdd071e3f359a3f",
          "size_bytes": 3045
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\response\\READY",
          "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
          "size_bytes": 0
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\response\\candidate.lean",
          "sha256": "fe1177114f7ca621dde1480cef60b726bb35fb646c82f18262fdbc3b86552b4c",
          "size_bytes": 170
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\response\\response.json",
          "sha256": "a6abcae8d0ff25370531112be2441a833da8e1884b148c0b473e4500a8bb4ce7",
          "size_bytes": 677
        }
      ],
      "spec": {
        "kind": "proof_collection",
        "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\a676ce31-453f-4eb2-b25e-e9a4a640ab80\\steps\\366ac1dc-9793-4ef7-a16f-03a2c123c066\\module-output\\591446ca-30ed-4496-82dc-836f7517fd41\\collections\\0d47d5f8-0293-4d8b-b2e2-6c5883144947\\collection.json"
      }
    }
  ],
  "unresolved_issues": [
    {
      "issue": "isolated_test_fixture_not_research_authority",
      "source_digest": "14459e0eab01be48403839c549430bacc094227466c4d3c472d0a3944d9d31db"
    },
    {
      "issue": "proof_verification_incomplete_or_blocked",
      "source_digest": "045fdd65d192e85bdbd9bf013456e173579615b73eb99327e47e2a4c531e8347"
    }
  ],
  "step_warnings": [
    {
      "step_run_id": "366ac1dc-9793-4ef7-a16f-03a2c123c066",
      "warnings": [
        "local_file_handoff_not_native_agent_execution"
      ],
      "error_code": null,
      "safe_error_message": null
    },
    {
      "step_run_id": "5c70ccdb-a4e1-49fc-a441-2a01a40ec029",
      "warnings": [],
      "error_code": "module_operation_failed",
      "safe_error_message": "Task step did not complete; inspect the safe error code and recorded inputs."
    }
  ]
}
```

## Human actions, failures, retries and provenance

```json
{
  "human_actions": [
    {
      "actor": {
        "authentication": "local_assertion",
        "identifier": "M4.8 fixture operator (local assertion)",
        "kind": "human"
      },
      "event_id": "26485476-f70c-405c-808e-0443139b39de",
      "event_sha256": "a37163f93c1c2ab556cff1190f90c240b729cbb092fb5b40fed2cfc1b16106a9",
      "event_type": "human_action",
      "occurred_at": "2026-11-29T02:37:43.709009+00:00",
      "payload": {
        "action": "submitted_to_external_tool",
        "notes": "TEST ONLY acceptance. Local identity is not authenticated.",
        "object_hash": "f36b6ca50c90d31dc48eb3c56569d1e799e2568e463562fee8dc9fa852044819",
        "object_ref": "f36b6ca50c90d31dc48eb3c56569d1e799e2568e463562fee8dc9fa852044819",
        "result": "Local handoff accepted for manual proof return; no external Agent was launched."
      },
      "previous_event_sha256": "48c63c1ee30aa46076772d0a5c76d8d38b904cd15181c6e3354f49527c1807e8",
      "record_type": "task_event",
      "schema_version": 1,
      "sequence": 5,
      "step_run_id": null,
      "task_run_id": "a676ce31-453f-4eb2-b25e-e9a4a640ab80"
    }
  ],
  "code_provenance": {
    "code_revision": "97ec1e46247a35d6d700b6a1c6d7c8fd35749886",
    "environment_fingerprint": "875572be22d27369f9376f6b892e11105309693067e6e97a3e5f2df0f8ef3323",
    "source_files": {
      "__init__.py": "56d03b921163fee3479386389b72e280db378a472441282ccd746ba7c58c7fc8",
      "__main__.py": "935a1c1166b0c1ea35a82256345000bf2c73ded718d77773bc27a71ecce28f7d",
      "adapters.py": "08001e23ad6b3a21d3d345160961d3c0c6d5b6324caaee35d77e708c5ee67ac4",
      "artifacts.py": "89b71bbcd09c3dd4fc05460af1a42b157e49d5f3edc40b3c173ea1c50ab56b07",
      "cli.py": "a83a8adb0eb543f767c1379c55db179793682e5a8b69a16f5f739bcd19910098",
      "events.py": "bf58ab8eea41ed285eb5e652b53ebda5d8b483d84a48cb65434a5153d0b9b3bc",
      "health.py": "f491f7f04b9e99c5aa363b8c578da548776e7889403bedff87384bc12c095966",
      "ledger.py": "eef415c56be13aa438717b108e5745e35925ba0e6c5d7f0df6c08eddf6f68233",
      "models.py": "9dec31f1347f88b3d7a304fb8394c5ae6a6d0185bb16878aed8eecb0162e0b3d",
      "operations.py": "2503e31078f00736af0798f26029130bcc11ea60b0791d06ba729c9e54569610",
      "recovery.py": "951430f7b27debc82768521504ad5c5e1a16e39552bb6f48af67533953725a31",
      "report.py": "9c22f4ac37933b46df903e0062bf78477de9d42648e6591c3e8ebf727a930022",
      "steps.py": "2bd1f383dbe558cbaeace5a100cd426a4be05c729aec4784a3577af32f216a09"
    },
    "source_hash": "c54ad83b22a8f676fc3b6be7dcb0ab4f30f184f7807ca5a38c94703cf7444852",
    "source_scope": "task_runs package bytes; revision alone does not describe uncommitted implementation"
  },
  "config_fingerprint": "c14ecfad04cc7c5267e0a9ebf4c705fa1c0a30e70424ce9826110a74221f7c48",
  "environment_fingerprint": "875572be22d27369f9376f6b892e11105309693067e6e97a3e5f2df0f8ef3323",
  "pre_archive_verification": {
    "valid": true,
    "task_run_id": "a676ce31-453f-4eb2-b25e-e9a4a640ab80",
    "event_count": 12,
    "last_event_sha256": "c9a6d3051fac39607bddd767cede63633b96508f7f70eaf45c3fb370e37126ee",
    "sqlite_integrity": "ok",
    "projection_matches_replay": true,
    "source_checks": "performed",
    "formal_verification": false
  }
}
```

[Machine report](task-report.json) · [Event prefix](events.jsonl) · [Manifest](task-manifest.json)

This report is an as-of view. A final archive is valid only when the ledger contains the matching subsequent report_published event. Hashes detect integrity changes; they are not signatures.
