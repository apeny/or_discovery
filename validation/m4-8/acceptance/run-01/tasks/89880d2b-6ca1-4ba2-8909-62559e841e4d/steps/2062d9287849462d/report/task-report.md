# OR-Discovery Task Report

```json
{
  "task_run_id": "89880d2b-6ca1-4ba2-8909-62559e841e4d",
  "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
  "task_title": "T09 three attempts [resume-03]",
  "research_question": "Trace real source boundaries without asserting a new mathematical theorem.",
  "as_of_event_seq": 12,
  "fixture_only": false
}
```

## Three independent state axes

```json
{
  "execution_status": "completed_with_warnings",
  "research_status": "not_started",
  "formal_status": "not_requested",
  "formal_verification": false
}
```

Execution completion is not mathematical truth. Existing source authorities remain unchanged. Numerical observations and no-counterexample results are not proofs. Fixture kernel results never verify real research.

## Steps and attempts

| Stage | Attempt | Execution kind | Status | Started | Completed/confirmed | Duration ms |
| --- | --- | --- | --- | --- | --- | --- |
| input_validation | 1 | executed_operation | failed | 2026-11-29T02:54:01.962060+00:00 | 2026-11-29T02:54:02.327733+00:00 | 106 |
| input_validation | 2 | executed_operation | failed | 2026-11-29T02:54:02.651991+00:00 | 2026-11-29T02:54:03.005843+00:00 | 91 |
| input_validation | 3 | executed_operation | completed | 2026-11-29T02:54:03.558212+00:00 | 2026-11-29T02:54:04.919504+00:00 | 576 |
| finalization | 1 | executed_operation | completed | 2026-11-29T02:54:05.419821+00:00 | 2026-11-29T02:54:06.444909+00:00 | 850 |

Unknown timestamps/durations are null. Recovered completion time is confirmation time; original runtime may be unknown. observed_existing_record means a saved result was read, not that the historical mathematical computation ran again.

## Inputs and outputs

See [artifacts.json](artifacts.json) for full paths, hashes, sizes, producing steps and source references.

## Source observations and unresolved questions

```json
{
  "source_observations": [],
  "unresolved_issues": [],
  "step_warnings": [
    {
      "step_run_id": "80a79b01-b199-4b49-93fa-7cf44ffe2813",
      "warnings": [],
      "error_code": "input_missing",
      "safe_error_message": "Task step did not complete; inspect the safe error code and recorded inputs."
    },
    {
      "step_run_id": "708c41e0-da6b-47bd-8484-64eef7808782",
      "warnings": [],
      "error_code": "input_missing",
      "safe_error_message": "Task step did not complete; inspect the safe error code and recorded inputs."
    },
    {
      "step_run_id": "1d79ac78-2869-48f6-aef2-e4208e086720",
      "warnings": [
        "input_hashes_changed_from_parent"
      ],
      "error_code": null,
      "safe_error_message": null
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
        "identifier": "M4.8 acceptance operator",
        "kind": "human"
      },
      "event_id": "6d14d16d-bca9-4ab3-b62e-4f482761a988",
      "event_sha256": "73723c47a452faef12337d4edda6fdf3e4fb6e8a2ce71c890b680faadeaf5232",
      "event_type": "human_action",
      "occurred_at": "2026-11-29T02:54:03.245019+00:00",
      "payload": {
        "action": "acknowledge_retry",
        "notes": "Changed input was explicitly acknowledged.",
        "object_hash": "507bd8b4717cca6d17daf2d15817200b69f5c5c3a9be60585ae5a043df68bfb9",
        "object_ref": "708c41e0-da6b-47bd-8484-64eef7808782",
        "result": "Inspected two failures and newly supplied material."
      },
      "previous_event_sha256": "ff8a7bb8e3b5cbeea57a87777df3aa73562a38b6c6bca9add644fd252a0200d0",
      "record_type": "task_event",
      "schema_version": 1,
      "sequence": 6,
      "step_run_id": "708c41e0-da6b-47bd-8484-64eef7808782",
      "task_run_id": "89880d2b-6ca1-4ba2-8909-62559e841e4d"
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
  "config_fingerprint": "9464897082bda8b95d5fad4aaacc810d24f1a39fbf6b9feb2381629ef7a3446c",
  "environment_fingerprint": "875572be22d27369f9376f6b892e11105309693067e6e97a3e5f2df0f8ef3323",
  "pre_archive_verification": {
    "valid": true,
    "task_run_id": "89880d2b-6ca1-4ba2-8909-62559e841e4d",
    "event_count": 10,
    "last_event_sha256": "0f3828b08bffc47022a4ee612121fbb4aca81a96333635dea3c37db4556fb61b",
    "sqlite_integrity": "ok",
    "projection_matches_replay": true,
    "source_checks": "performed",
    "formal_verification": false
  }
}
```

[Machine report](task-report.json) · [Event prefix](events.jsonl) · [Manifest](task-manifest.json)

This report is an as-of view. A final archive is valid only when the ledger contains the matching subsequent report_published event. Hashes detect integrity changes; they are not signatures.
