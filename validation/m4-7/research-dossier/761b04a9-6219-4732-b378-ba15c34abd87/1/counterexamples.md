# 全部已知数值违反行与反例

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

保留完整 difference_values 中全部 violated 行，不受报告前 20 项预览限制。历史冲突未被删除；行是否反驳当前缩域版本，应以原作用域和现有搜索记录为准，不自动推断。

```json
{
  "candidate_contradicting_evidence": [
    "e:1b6774e4aeb52facc2a0e8e2d759d809c6ebbb2ef243fbe72e4bf54c11c9ed95",
    "e:f3ce435b6143cf5f8ea1e5d66067df92492a578bbcb9c95294cd4487612e417c"
  ],
  "all_violated_rows": [
    {
      "property_id": "9e4f4757-0f22-4186-8107-8bfbba92c425",
      "row_index": 2,
      "json_pointer": "/difference_values/2",
      "ref_ids": [
        "e:1b6774e4aeb52facc2a0e8e2d759d809c6ebbb2ef243fbe72e4bf54c11c9ed95"
      ],
      "report_ref_ids": [
        "e:f3ce435b6143cf5f8ea1e5d66067df92492a578bbcb9c95294cd4487612e417c",
        "e:1b6774e4aeb52facc2a0e8e2d759d809c6ebbb2ef243fbe72e4bf54c11c9ed95"
      ],
      "row": {
        "experiment_id": "978988aa-71c5-4aa8-8609-bb0c50f4c992",
        "period": 2,
        "states": [
          [
            0,
            1
          ],
          [
            0,
            2
          ]
        ],
        "values": [
          0.8500000000000001,
          1.1
        ],
        "coefficients": [
          -1,
          1
        ],
        "difference": 0.25,
        "step": 1,
        "inequality": "difference <= tolerance",
        "status": "violated",
        "violation_margin": 0.249999999
      }
    }
  ],
  "counterexample_search_records": [
    {
      "content_sha256": "b5a5f756f5fff287b443c48b2c64ad23c50f222928cf7fc5645ac6bb42c3bef5",
      "created_at": "2026-11-28T14:30:21.257172+00:00",
      "payload": {
        "assumptions_hash": "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945",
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
        "checked_point_count": 7,
        "complete": false,
        "error": null,
        "formal_verification": false,
        "model_scope_hash": "f43ba320aefb5d966c3eef91152f517c4da7956272b44320fb3ac675b0268ed1",
        "outcome": "numerical_conflict_found",
        "parameter_domain_hash": "1aeacbeff32f63cd11909005c8af1395a5bd5753b57647a7d2edc25f0e0768b2",
        "source_artifact": {
          "file_sha256": "94cc752fb5df41885676287e753365a7478321996be4da5d4e47d96f566718cd",
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-4-phase-4a\\final-acceptance\\real-cases\\monotonicity\\search-runs\\49768a16-e86b-4dbc-ae5f-1bccb9f45678.json"
        },
        "target_ast_hash": "58c64ceeb6ca45187f42bcc474bbbd2782c8026644c2200ad3777484fd1d98e6",
        "unresolved_conflicts": 1
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "49768a16-e86b-4dbc-ae5f-1bccb9f45678",
      "record_type": "proof_counterexample_view",
      "schema_version": 1
    }
  ]
}
```

[反例与报告原件、JSON Pointer、SHA256](source-references.json)
