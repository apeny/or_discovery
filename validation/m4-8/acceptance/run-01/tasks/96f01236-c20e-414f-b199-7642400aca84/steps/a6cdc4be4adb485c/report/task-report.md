# OR-Discovery Task Report

```json
{
  "task_run_id": "96f01236-c20e-414f-b199-7642400aca84",
  "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
  "task_title": "T08 actual killed worker [resume-02]",
  "research_question": "Trace real source boundaries without asserting a new mathematical theorem.",
  "as_of_event_seq": 8,
  "fixture_only": false
}
```

## Three independent state axes

```json
{
  "execution_status": "failed",
  "research_status": "not_started",
  "formal_status": "not_requested",
  "formal_verification": false
}
```

Execution completion is not mathematical truth. Existing source authorities remain unchanged. Numerical observations and no-counterexample results are not proofs. Fixture kernel results never verify real research.

## Steps and attempts

| Stage | Attempt | Execution kind | Status | Started | Completed/confirmed | Duration ms |
| --- | --- | --- | --- | --- | --- | --- |
| input_validation | 1 | executed_operation | interrupted | 2026-11-29T02:51:27.521320+00:00 | None | None |
| finalization | 1 | executed_operation | completed | 2026-11-29T02:53:51.093801+00:00 | 2026-11-29T02:53:51.512087+00:00 | 150 |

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
      "step_run_id": "cd1fe1e5-46d7-45d6-a055-355b334fa82a",
      "warnings": [
        "interruption_detection_time_is_not_the_original_finish_time",
        "orphan_files_hash_registered_not_completion_evidence"
      ],
      "error_code": "process_interrupted",
      "safe_error_message": "The recorded owner is confirmed no longer running."
    }
  ]
}
```

## Human actions, failures, retries and provenance

```json
{
  "human_actions": [],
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
  "config_fingerprint": "b22edddce2b8cf1d06343eb24e19fe2abb3fef6035d087484d7d4991ade380b6",
  "environment_fingerprint": "875572be22d27369f9376f6b892e11105309693067e6e97a3e5f2df0f8ef3323",
  "pre_archive_verification": {
    "valid": true,
    "task_run_id": "96f01236-c20e-414f-b199-7642400aca84",
    "event_count": 6,
    "last_event_sha256": "8767dbdf68208cc871f74eb83d809dde5f3617cbc1990d9d6a09f85e939e3486",
    "sqlite_integrity": "ok",
    "projection_matches_replay": true,
    "source_checks": "performed",
    "formal_verification": false
  }
}
```

[Machine report](task-report.json) · [Event prefix](events.jsonl) · [Manifest](task-manifest.json)

This report is an as-of view. A final archive is valid only when the ledger contains the matching subsequent report_published event. Hashes detect integrity changes; they are not signatures.
