# 全部已知数值违反行与反例

[研究材料索引](README.md)

版本与证据范围：

```json
{
  "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
  "candidate_ref": {
    "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
    "version": 2,
    "candidate_content_hash": "690b1fec3ff7aa590b4aea75936adc924974e6f340b637a15793f3a4d52f2500"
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
      "content_sha256": "48c5d6fb190409d31adbcb9cb995c3815c8cebd2c4c9237c9e34a62c6dc58a79",
      "created_at": "2026-11-29T02:22:46.468869+00:00",
      "payload": {
        "assumptions_hash": "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945",
        "bundle_ref": {
          "content_sha256": "b943240b2dad14df303da24cf515a026780a14642e959840e6d5c369ca4c0b9b",
          "record_id": "9d271f42-799e-454c-a950-0086f429647e",
          "record_type": "evidence_bundle"
        },
        "candidate": {
          "candidate_content_hash": "690b1fec3ff7aa590b4aea75936adc924974e6f340b637a15793f3a4d52f2500",
          "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
          "version": 2
        },
        "checked_point_count": 8,
        "complete": true,
        "error": null,
        "formal_verification": false,
        "model_scope_hash": "f43ba320aefb5d966c3eef91152f517c4da7956272b44320fb3ac675b0268ed1",
        "outcome": "none_on_tested_domain",
        "parameter_domain_hash": "1aeacbeff32f63cd11909005c8af1395a5bd5753b57647a7d2edc25f0e0768b2",
        "source_artifact": {
          "file_sha256": "96743994854e0e7fec8588731d00a27a75d8f300b3ff1622ffb894016878691d",
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-4-phase-4b\\real-cases\\monotonicity\\iteration-01\\regression\\search-runs\\4201f283-18f5-470a-aa37-ca80083ebdb0.json"
        },
        "target_ast_hash": "4d8e4e5e847d1943e19db5e40fb1d57cd4389fddc9608e3b5e5e3b8a84d42918",
        "unresolved_conflicts": 0
      },
      "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
      "record_id": "4201f283-18f5-470a-aa37-ca80083ebdb0",
      "record_type": "proof_counterexample_view",
      "schema_version": 1
    }
  ]
}
```

[反例与报告原件、JSON Pointer、SHA256](source-references.json)
