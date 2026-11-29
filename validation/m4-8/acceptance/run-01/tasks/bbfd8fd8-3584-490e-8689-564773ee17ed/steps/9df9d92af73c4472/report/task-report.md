# OR-Discovery Task Report

```json
{
  "task_run_id": "bbfd8fd8-3584-490e-8689-564773ee17ed",
  "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
  "task_title": "TEST ONLY T07 Lean failure [resume-02]",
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
  "formal_status": "proof_failed",
  "formal_verification": false
}
```

Execution completion is not mathematical truth. Existing source authorities remain unchanged. Numerical observations and no-counterexample results are not proofs. Fixture kernel results never verify real research.

## Steps and attempts

| Stage | Attempt | Execution kind | Status | Started | Completed/confirmed | Duration ms |
| --- | --- | --- | --- | --- | --- | --- |
| proof_handoff | 1 | executed_operation | completed | 2026-11-29T02:49:23.153550+00:00 | 2026-11-29T02:49:41.859781+00:00 | 10338 |
| proof_receive | 1 | executed_operation | completed | 2026-11-29T02:49:42.583677+00:00 | 2026-11-29T02:49:58.826494+00:00 | 9132 |
| lean_verification | 1 | executed_operation | failed | 2026-11-29T02:49:59.428937+00:00 | 2026-11-29T02:50:29.354908+00:00 | 25014 |
| finalization | 1 | executed_operation | completed | 2026-11-29T02:50:30.646406+00:00 | 2026-11-29T02:50:47.730021+00:00 | 16776 |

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
      "digest": "65df8411b68ba336db811ef18ef4e543c08292c52fae1b7da414cc82d2713cf4",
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
        "job_id": "3c20c455-7eec-4ee9-acb1-0ef705a403be",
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
        "job_id": "3c20c455-7eec-4ee9-acb1-0ef705a403be",
        "request_hash": "0bf3c5077f033a07b9423f8fec0de707bfd7193191810598251513ed62d09e57"
      },
      "kind": "proof_job",
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_type": "task_source_observation",
      "schema_version": 1,
      "source_artifacts": [
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\request.json",
          "sha256": "1af679c111fdfdc8eac28180849a764105f0b54a844c8c85eaa7475cc48cb3e1",
          "size_bytes": 3045
        }
      ],
      "spec": {
        "kind": "proof_job",
        "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be"
      }
    },
    {
      "digest": "dae3cebf5b81b4a9ee47a9216813d4332a03a2c9024ce315007f10e80036153b",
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
        "job_id": "3c20c455-7eec-4ee9-acb1-0ef705a403be",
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
        "job_id": "3c20c455-7eec-4ee9-acb1-0ef705a403be",
        "request_hash": "0bf3c5077f033a07b9423f8fec0de707bfd7193191810598251513ed62d09e57",
        "response_hash": "8d61b6a5b3b364b365a96da483b38ad83ff923954085f1044b3917addc8f6229"
      },
      "kind": "proof_receipt",
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_type": "task_source_observation",
      "schema_version": 1,
      "source_artifacts": [
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\request.json",
          "sha256": "1af679c111fdfdc8eac28180849a764105f0b54a844c8c85eaa7475cc48cb3e1",
          "size_bytes": 3045
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\response\\READY",
          "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
          "size_bytes": 0
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\response\\candidate.lean",
          "sha256": "a58f59236f82624c992d2b00a65a87146900f1db325ee6c043d37a55c13b7b9c",
          "size_bytes": 162
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\response\\response.json",
          "sha256": "14507200db5094cf6d9177b23b3da6fbe16bb2b849498e40907fca5c94165f70",
          "size_bytes": 677
        }
      ],
      "spec": {
        "kind": "proof_receipt",
        "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\response\\response.json"
      }
    },
    {
      "digest": "efc7b39848067ebdb646ca56a5b3695c2934eaf53bb2348c65783d946c28aba5",
      "facts": {
        "candidate_ref": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "dossier_hash": null,
        "evidence_level": null,
        "formal_status": "proof_failed",
        "issues": [
          "lean_kernel_or_compilation_failed"
        ],
        "job_id": "3c20c455-7eec-4ee9-acb1-0ef705a403be",
        "proof_status": null,
        "research_status": null,
        "source_status": "proof_compile_failed",
        "trusted_attestation_scope": null
      },
      "fixture_only": true,
      "identity": {
        "candidate_ref": {
          "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed",
          "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
          "version": 1
        },
        "collection_hash": "2a502db814635664cdc14d8fed50e0817cf30dc068c443b7406db29d73884758",
        "job_id": "3c20c455-7eec-4ee9-acb1-0ef705a403be",
        "request_hash": "0bf3c5077f033a07b9423f8fec0de707bfd7193191810598251513ed62d09e57",
        "response_hash": "8d61b6a5b3b364b365a96da483b38ad83ff923954085f1044b3917addc8f6229"
      },
      "kind": "proof_collection",
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_type": "task_source_observation",
      "schema_version": 1,
      "source_artifacts": [
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\collections\\d1eddb73-b396-4599-99dd-d07ee311ff28\\collection.json",
          "sha256": "fe009f76287b4217ab0f51e01ea3c4011dac31ba49aa43e9a543e81f9c9fabde",
          "size_bytes": 1587
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\kernel\\d97442f1-7b13-47f3-94db-6dae2e085f00\\Verify.lean",
          "sha256": "58138b906ee02f066939472f93767f0fb679b68e7879118b40cf2d5aac410eb1",
          "size_bytes": 781
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\kernel\\d97442f1-7b13-47f3-94db-6dae2e085f00\\attempt.json",
          "sha256": "6d9e7b53a876c167eb8aea7c1cfda049764c235f63c5f205f1c73097b35d37aa",
          "size_bytes": 1819
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\kernel\\d97442f1-7b13-47f3-94db-6dae2e085f00\\lake-version.log",
          "sha256": "165f92ed239a8c7db772bf5ee9d58c59357b489951582a12c86dc9d8e06b23a2",
          "size_bytes": 53
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\kernel\\d97442f1-7b13-47f3-94db-6dae2e085f00\\lean-verification.log",
          "sha256": "72281be50dfda7e3b243c5dc2779761ccb864dfd1ba82e5579ce52a9b667f632",
          "size_bytes": 1769
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\kernel\\d97442f1-7b13-47f3-94db-6dae2e085f00\\lean-version.log",
          "sha256": "cf9749f49a3b102ce1920c0af00c7bfac45ed75e63b4e66b487611ee5d9a7b3a",
          "size_bytes": 104
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\kernel\\d97442f1-7b13-47f3-94db-6dae2e085f00\\received-proof.lean",
          "sha256": "a58f59236f82624c992d2b00a65a87146900f1db325ee6c043d37a55c13b7b9c",
          "size_bytes": 162
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\request.json",
          "sha256": "1af679c111fdfdc8eac28180849a764105f0b54a844c8c85eaa7475cc48cb3e1",
          "size_bytes": 3045
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\response\\READY",
          "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
          "size_bytes": 0
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\response\\candidate.lean",
          "sha256": "a58f59236f82624c992d2b00a65a87146900f1db325ee6c043d37a55c13b7b9c",
          "size_bytes": 162
        },
        {
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\response\\response.json",
          "sha256": "14507200db5094cf6d9177b23b3da6fbe16bb2b849498e40907fca5c94165f70",
          "size_bytes": 677
        }
      ],
      "spec": {
        "kind": "proof_collection",
        "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-8\\acceptance\\run-01\\tasks\\bbfd8fd8-3584-490e-8689-564773ee17ed\\steps\\3f12cae71e4d40d5\\module-output\\3c20c455-7eec-4ee9-acb1-0ef705a403be\\collections\\d1eddb73-b396-4599-99dd-d07ee311ff28\\collection.json"
      }
    }
  ],
  "unresolved_issues": [
    {
      "issue": "isolated_test_fixture_not_research_authority",
      "source_digest": "14459e0eab01be48403839c549430bacc094227466c4d3c472d0a3944d9d31db"
    },
    {
      "issue": "lean_kernel_or_compilation_failed",
      "source_digest": "efc7b39848067ebdb646ca56a5b3695c2934eaf53bb2348c65783d946c28aba5"
    }
  ],
  "step_warnings": [
    {
      "step_run_id": "3f12cae7-1e4d-40d5-868e-d0d840fcc82b",
      "warnings": [
        "local_file_handoff_not_native_agent_execution"
      ],
      "error_code": null,
      "safe_error_message": null
    },
    {
      "step_run_id": "a9aca753-29fc-49f8-95ca-6f8ee333dd55",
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
      "event_id": "6e5176ea-f04a-49fa-a328-55639df514aa",
      "event_sha256": "53c5e64fdaae96e3c17cb3039de6e926ea93524607cf58324fc182409af0f48d",
      "event_type": "human_action",
      "occurred_at": "2026-11-29T02:49:42.207496+00:00",
      "payload": {
        "action": "submitted_to_external_tool",
        "notes": "TEST ONLY acceptance. Local identity is not authenticated.",
        "object_hash": "65df8411b68ba336db811ef18ef4e543c08292c52fae1b7da414cc82d2713cf4",
        "object_ref": "65df8411b68ba336db811ef18ef4e543c08292c52fae1b7da414cc82d2713cf4",
        "result": "Local handoff accepted for manual proof return; no external Agent was launched."
      },
      "previous_event_sha256": "2ee0775acc225566f59ba105ee628205a9026c4675a9fd8460d0df49124a00cb",
      "record_type": "task_event",
      "schema_version": 1,
      "sequence": 5,
      "step_run_id": "3f12cae7-1e4d-40d5-868e-d0d840fcc82b",
      "task_run_id": "bbfd8fd8-3584-490e-8689-564773ee17ed"
    }
  ],
  "code_provenance": {
    "code_revision": "97ec1e46247a35d6d700b6a1c6d7c8fd35749886",
    "environment_fingerprint": "875572be22d27369f9376f6b892e11105309693067e6e97a3e5f2df0f8ef3323",
    "source_files": {
      "__init__.py": "56d03b921163fee3479386389b72e280db378a472441282ccd746ba7c58c7fc8",
      "__main__.py": "935a1c1166b0c1ea35a82256345000bf2c73ded718d77773bc27a71ecce28f7d",
      "adapters.py": "122dd06fa17c4f8859c793c0c6b7b5318c74f8bd4c61e21a86cead9316dd72df",
      "artifacts.py": "89b71bbcd09c3dd4fc05460af1a42b157e49d5f3edc40b3c173ea1c50ab56b07",
      "cli.py": "a83a8adb0eb543f767c1379c55db179793682e5a8b69a16f5f739bcd19910098",
      "events.py": "bf58ab8eea41ed285eb5e652b53ebda5d8b483d84a48cb65434a5153d0b9b3bc",
      "health.py": "f491f7f04b9e99c5aa363b8c578da548776e7889403bedff87384bc12c095966",
      "ledger.py": "d2fe8cca8a628bfb94635db43c6dfe47ce93ffb5853883788262d2a4e0a5b732",
      "models.py": "7b8ea2b83a798a76454ad32a48179dd4e9e48ce5995abb0b3b249ceb16715efe",
      "operations.py": "1918f38273952741953d6495231180dcb37b5364fbc1332388399abb2354dec5",
      "recovery.py": "951430f7b27debc82768521504ad5c5e1a16e39552bb6f48af67533953725a31",
      "report.py": "9c22f4ac37933b46df903e0062bf78477de9d42648e6591c3e8ebf727a930022",
      "steps.py": "d99033b1927a0f7c802a0269fcc76344969564862e2aa08e17aebd8076cf1006"
    },
    "source_hash": "445b1551a387610a7ac14fc3b211f55a7af8f60a95af4d47780dc6c1ce814caa",
    "source_scope": "task_runs package bytes; revision alone does not describe uncommitted implementation"
  },
  "config_fingerprint": "b08b02e64996c50371dd9311873a27141a0f83b322b57daeb093a38635cc4e85",
  "environment_fingerprint": "875572be22d27369f9376f6b892e11105309693067e6e97a3e5f2df0f8ef3323",
  "pre_archive_verification": {
    "valid": true,
    "task_run_id": "bbfd8fd8-3584-490e-8689-564773ee17ed",
    "event_count": 12,
    "last_event_sha256": "9d402334516f19c3aa2ae6531c887de822de138ee23fc82b5ea1e9dc9151c8eb",
    "sqlite_integrity": "ok",
    "projection_matches_replay": true,
    "source_checks": "performed",
    "formal_verification": false
  }
}
```

[Machine report](task-report.json) · [Event prefix](events.jsonl) · [Manifest](task-manifest.json)

This report is an as-of view. A final archive is valid only when the ledger contains the matching subsequent report_published event. Hashes detect integrity changes; they are not signatures.
