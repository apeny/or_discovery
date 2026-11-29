# OR-Discovery Task Report

```json
{
  "task_run_id": "ad74dbe9-8788-46fb-b3e9-72e930e4b42a",
  "project_id": "62af4aff-c348-401b-8464-3591e2df4849",
  "task_title": "CLI acceptance",
  "research_question": "Inspect explicit source files.",
  "as_of_event_seq": 10,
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
| input_validation | 1 | executed_operation | completed | 2026-11-29T02:15:46.806028+00:00 | 2026-11-29T02:15:47.877505+00:00 | 407 |
| source_snapshot | 1 | not_executed | skipped | None | 2026-11-29T02:15:48.854922+00:00 | 0 |
| finalization | 1 | executed_operation | completed | 2026-11-29T02:15:49.340621+00:00 | 2026-11-29T02:15:50.040976+00:00 | 563 |

Unknown timestamps/durations are null. Recovered completion time is confirmation time; original runtime may be unknown. observed_existing_record means a saved result was read, not that the historical mathematical computation ran again.

## Inputs and outputs

See [artifacts.json](artifacts.json) for full paths, hashes, sizes, producing steps and source references.

## Source observations and unresolved questions

```json
{
  "source_observations": [],
  "unresolved_issues": [],
  "step_warnings": []
}
```

## Human actions, failures, retries and provenance

```json
{
  "human_actions": [
    {
      "actor": {
        "authentication": "local_assertion",
        "identifier": "CLI local operator",
        "kind": "human"
      },
      "event_id": "77c37371-a50a-4f42-919c-0ef2bc176845",
      "event_sha256": "b24232420e409e63a57d44cbe0b07d339ee87a63576afb0e4995cfc6075bb37f",
      "event_type": "human_action",
      "occurred_at": "2026-11-29T02:15:48.480892+00:00",
      "payload": {
        "action": "confirm_input",
        "notes": "Local identity declaration only; not mathematical approval.",
        "object_hash": "1186094ead577229a648a7e1392063c2b376bdbd0a24c9e9c669235777008bca",
        "object_ref": "8c3da7bb-6a94-45d6-b95e-45a70e5fdfea",
        "result": "Input checked; no mathematical approval."
      },
      "previous_event_sha256": "c5dbee3f7a385c379b6cb841ad9dd438c7d0b28528017f7e984543fcd49e45bb",
      "record_type": "task_event",
      "schema_version": 1,
      "sequence": 5,
      "step_run_id": null,
      "task_run_id": "ad74dbe9-8788-46fb-b3e9-72e930e4b42a"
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
      "events.py": "6e057bad33f982b6ebf74c36bb374d56cdef64efb39ad4c041a4327bf117ed7b",
      "health.py": "f491f7f04b9e99c5aa363b8c578da548776e7889403bedff87384bc12c095966",
      "ledger.py": "a96027dea2994b3ea7161b8ce1b682a4ae551a3abdd382222ec84c75c9e67740",
      "models.py": "9dec31f1347f88b3d7a304fb8394c5ae6a6d0185bb16878aed8eecb0162e0b3d",
      "operations.py": "2503e31078f00736af0798f26029130bcc11ea60b0791d06ba729c9e54569610",
      "recovery.py": "951430f7b27debc82768521504ad5c5e1a16e39552bb6f48af67533953725a31",
      "report.py": "b5bde850de5196ff31b8fbb3c6090394e3aa04e32372a5e5d22e15e8398308cd",
      "steps.py": "2bd1f383dbe558cbaeace5a100cd426a4be05c729aec4784a3577af32f216a09"
    },
    "source_hash": "82fd71dc53b0499b64f909992036e1975646accea8686f209653bfe52076a255",
    "source_scope": "task_runs package bytes; revision alone does not describe uncommitted implementation"
  },
  "config_fingerprint": "2b8ba7fae5aa543d1c6a2d0ef35fa94a25c89192a89f86a28589736aa422caaf",
  "environment_fingerprint": "875572be22d27369f9376f6b892e11105309693067e6e97a3e5f2df0f8ef3323",
  "pre_archive_verification": {
    "valid": true,
    "task_run_id": "ad74dbe9-8788-46fb-b3e9-72e930e4b42a",
    "event_count": 10,
    "last_event_sha256": "d3b1505457535527be04b9a86535fabc57119d904723406d4306529905f17954",
    "sqlite_integrity": "ok",
    "projection_matches_replay": true,
    "source_checks": "performed",
    "formal_verification": false
  }
}
```

[Machine report](task-report.json) · [Event prefix](events.jsonl) · [Manifest](task-manifest.json)

This report is an as-of view. A final archive is valid only when the ledger contains the matching subsequent report_published event. Hashes detect integrity changes; they are not signatures.
