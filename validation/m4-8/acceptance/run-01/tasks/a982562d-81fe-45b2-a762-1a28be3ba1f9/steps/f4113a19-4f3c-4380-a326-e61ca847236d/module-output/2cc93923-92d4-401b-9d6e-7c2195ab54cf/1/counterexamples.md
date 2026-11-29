# 全部已知数值违反行与反例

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

保留完整 difference_values 中全部 violated 行，不受报告前 20 项预览限制。历史冲突未被删除；行是否反驳当前缩域版本，应以原作用域和现有搜索记录为准，不自动推断。

```json
{
  "candidate_contradicting_evidence": [
    "e:05059c7b50803e3ba0108f27b6256ecc3eb91a337f921d48955afcef9b326dff",
    "e:fcabfb0c3c30e22a5802e698cd3a828e0a3be975dcd2be96a60a33615b52fa5b"
  ],
  "all_violated_rows": [
    {
      "property_id": "9cd1d300-e092-4d3a-abdb-59839cbcb839",
      "row_index": 0,
      "json_pointer": "/difference_values/0",
      "ref_ids": [
        "e:fcabfb0c3c30e22a5802e698cd3a828e0a3be975dcd2be96a60a33615b52fa5b"
      ],
      "report_ref_ids": [
        "e:05059c7b50803e3ba0108f27b6256ecc3eb91a337f921d48955afcef9b326dff",
        "e:fcabfb0c3c30e22a5802e698cd3a828e0a3be975dcd2be96a60a33615b52fa5b"
      ],
      "row": {
        "experiment_id": "93f43387-37c6-4c05-bca6-2a3d1107160e",
        "period": 2,
        "states": [
          [
            0,
            0
          ],
          [
            1,
            0
          ],
          [
            0,
            1
          ],
          [
            1,
            1
          ]
        ],
        "values": [
          3.35,
          2.1,
          2.1,
          1.85
        ],
        "coefficients": [
          1,
          -1,
          -1,
          1
        ],
        "difference": 1.0,
        "step": 1,
        "inequality": "difference <= tolerance",
        "status": "violated",
        "violation_margin": 0.999999999
      }
    }
  ],
  "counterexample_search_records": [
    {
      "content_sha256": "0d2f85a73bd4d725bd37285568294e49ab9a866913a7395abf025baa788b5e33",
      "created_at": "2026-11-29T02:29:40.103233+00:00",
      "payload": {
        "assumptions_hash": "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945",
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
        "checked_point_count": 2,
        "complete": true,
        "error": null,
        "formal_verification": false,
        "model_scope_hash": "ce531712970264a81a203568495af01344611e565a0d9af39dd87ce464a052f6",
        "outcome": "numerical_conflict_found",
        "parameter_domain_hash": "95371439d7341b662f0d6401f98bf9a127a61d4170c97d75b018140231cae719",
        "source_artifact": {
          "file_sha256": "fa5a05742df45b439f72cc390fe41182188de20bc202bdbbc7d0175ca5a0aafd",
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-4-phase-4a\\final-acceptance\\real-cases\\submodularity\\search-runs\\98a233d2-72c7-4e5f-bd7f-abd05b06c653.json"
        },
        "target_ast_hash": "88fc49389a009ccd7af50fa1d1f917be72df98f3154462ba27514f17fc039123",
        "unresolved_conflicts": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "98a233d2-72c7-4e5f-bd7f-abd05b06c653",
      "record_type": "proof_counterexample_view",
      "schema_version": 1
    }
  ]
}
```

[反例与报告原件、JSON Pointer、SHA256](source-references.json)
