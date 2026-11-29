# 全部已知数值违反行与反例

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

保留完整 difference_values 中全部 violated 行，不受报告前 20 项预览限制。历史冲突未被删除；行是否反驳当前缩域版本，应以原作用域和现有搜索记录为准，不自动推断。

```json
{
  "candidate_contradicting_evidence": [
    "e:d770cf99a2805cc253d846ef383d03f50443dd6444977fb95bd2ac9a427791f9"
  ],
  "all_violated_rows": [
    {
      "property_id": "873f2e71-e062-41ec-851a-1bad9493ada3",
      "row_index": 2,
      "json_pointer": "/difference_values/2",
      "ref_ids": [
        "e:d770cf99a2805cc253d846ef383d03f50443dd6444977fb95bd2ac9a427791f9"
      ],
      "report_ref_ids": [
        "e:0de0a929b79df31dc57a119518056b10099bbb15713ac649922ceaf256e616d2",
        "e:d770cf99a2805cc253d846ef383d03f50443dd6444977fb95bd2ac9a427791f9"
      ],
      "row": {
        "coefficients": [
          -1,
          1
        ],
        "difference": 0.25,
        "experiment_id": "3c40417a-03ab-4a1c-a18a-7d5110f9479a",
        "inequality": "difference <= tolerance",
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
        "status": "violated",
        "step": 1,
        "values": [
          0.8500000000000001,
          1.1
        ],
        "violation_margin": 0.249999999
      }
    }
  ],
  "counterexample_search_records": [
    {
      "content_sha256": "ca26a0718d020006a670c787d6151b6f9b3108fe00a38617578734a5747d3a8e",
      "created_at": "2026-11-28T09:27:47.834486+00:00",
      "payload": {
        "assumptions_hash": "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945",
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
        "checked_point_count": 2,
        "complete": true,
        "error": null,
        "formal_verification": false,
        "model_scope_hash": "acd3244d5f1c3dde704effff3ebc83fb62884a0c066bd0476ba606f547c40e02",
        "outcome": "none_on_tested_domain",
        "parameter_domain_hash": "2b663db6343efb6700ec78766e0b715e9c10d951dc70c88ef386d4394338ef19",
        "source_artifact": {
          "file_sha256": "0785f910c5bee0fcace2c257e2b6f1fa8b67b05ea30c7b48b96e37772350c178",
          "path": "C:\\Users\\Administrator\\Documents\\ChatGPT\\吃饭了\\validation\\m4-6\\acceptance\\TEST_ONLY\\TEST_ONLY-arithmetic-evaluation.json"
        },
        "target_ast_hash": "29b6a9d2a8dd258b0264ee834bbaa20343640f2789f3bd2083495250ae0e1731",
        "unresolved_conflicts": 0
      },
      "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
      "record_id": "2f163b7c-7605-4d86-8736-21393f0480f1",
      "record_type": "proof_counterexample_view",
      "schema_version": 1
    }
  ]
}
```

[反例与报告原件、JSON Pointer、SHA256](source-references.json)
