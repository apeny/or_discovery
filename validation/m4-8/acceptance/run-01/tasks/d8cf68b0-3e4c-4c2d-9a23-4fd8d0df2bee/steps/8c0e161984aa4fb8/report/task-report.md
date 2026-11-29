# OR-Discovery Task Report

```json
{
  "task_run_id": "d8cf68b0-3e4c-4c2d-9a23-4fd8d0df2bee",
  "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
  "task_title": "T14 reject fixture authority [resume-02]",
  "research_question": "Trace real source boundaries without asserting a new mathematical theorem.",
  "as_of_event_seq": 6,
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
| lean_verification | 1 | observed_existing_record | failed | 2026-11-29T02:51:24.364410+00:00 | 2026-11-29T02:51:24.740433+00:00 | 132 |
| finalization | 1 | executed_operation | completed | 2026-11-29T02:51:24.963456+00:00 | 2026-11-29T02:51:25.254705+00:00 | 158 |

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
      "step_run_id": "4a6aa107-3201-49b3-a677-d6562e21a565",
      "warnings": [],
      "error_code": "fixture_reference_in_real_task",
      "safe_error_message": "Task step did not complete; inspect the safe error code and recorded inputs."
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
  "config_fingerprint": "2eec7b42b27c14a7d892bbd25b2f4b4d87b4858f143806e97deb38e31974f85e",
  "environment_fingerprint": "875572be22d27369f9376f6b892e11105309693067e6e97a3e5f2df0f8ef3323",
  "pre_archive_verification": {
    "valid": true,
    "task_run_id": "d8cf68b0-3e4c-4c2d-9a23-4fd8d0df2bee",
    "event_count": 4,
    "last_event_sha256": "ccee25828a834eb282326f83d1542edf81901cbc70c896cb698883419482900a",
    "sqlite_integrity": "ok",
    "projection_matches_replay": true,
    "source_checks": "performed",
    "formal_verification": false
  }
}
```

[Machine report](task-report.json) · [Event prefix](events.jsonl) · [Manifest](task-manifest.json)

This report is an as-of view. A final archive is valid only when the ledger contains the matching subsequent report_published event. Hashes detect integrity changes; they are not signatures.
