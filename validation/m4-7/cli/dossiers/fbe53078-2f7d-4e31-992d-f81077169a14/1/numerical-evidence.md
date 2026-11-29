# 数值实验、完整函数与性质报告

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

**evidence_level=experimentally_observed；formal_verification=false。** 有限样本、容差和平局不是数学证明。

本页是索引；完整 V_t(x)、全部策略、配置、需求分布与全部差分行保存于 sources/ 原始字节文件，不仅是初始目标值或预览。

```json
{
  "experiments": [
    {
      "experiment_id": "3c40417a-03ab-4a1c-a18a-7d5110f9479a",
      "model_hash": "9cc6b51cb72d1f4c542a871a93510409824634b2ca93af70fd5342daee86c363",
      "horizon": 3,
      "value_row_count": 10,
      "policy_row_count": 6,
      "numerical_tolerance": 1e-09,
      "sources": [
        {
          "ref_id": "e:ddd5a0346c141074d1831062182d3e93f095baa41384c27d693e3bd6ef6f2921",
          "locator": {
            "description": "Complete optimization_experiment v1 JSON",
            "json_pointer": "",
            "line_end": null,
            "line_start": null,
            "page_end": null,
            "page_start": null
          },
          "file_sha256": "85b14e009566f6c4849a9c921ac55cf60bed9186024b41b54f2690d7cb8d02bb",
          "archived_source": "sources/85b14e009566f6c4849a9c921ac55cf60bed9186024b41b54f2690d7cb8d02bb.json"
        }
      ]
    }
  ],
  "reports": [
    {
      "property_id": "873f2e71-e062-41ec-851a-1bad9493ada3",
      "property_type": "monotonicity",
      "status": "violated",
      "coverage": {
        "available_state_count": 6,
        "checked_stencils": 3,
        "decision_checked_stencils": 3,
        "domain": "observed points participating in the listed comparisons; incomplete bounding boxes are not complete domains",
        "missing_stencil_examples": [],
        "missing_stencils": 0,
        "periods_without_checks": [
          0
        ],
        "requested_periods": [
          0,
          1,
          2
        ],
        "terminal_checked_stencils": 0,
        "terminal_policy": "terminal values are extracted in full but excluded from default discovery; select the terminal period explicitly to test them"
      },
      "difference_row_count": 3,
      "sources": [
        {
          "ref_id": "e:0de0a929b79df31dc57a119518056b10099bbb15713ac649922ceaf256e616d2",
          "locator": {
            "description": "Complete numerical_property_report v1 JSON",
            "json_pointer": "",
            "line_end": null,
            "line_start": null,
            "page_end": null,
            "page_start": null
          },
          "file_sha256": "90ccc361896aa4a900a0af466941266cedf391a41077205e109ebd83cb2eb987",
          "archived_source": "sources/90ccc361896aa4a900a0af466941266cedf391a41077205e109ebd83cb2eb987.json"
        }
      ]
    }
  ],
  "supporting_evidence": [
    "e:ddd5a0346c141074d1831062182d3e93f095baa41384c27d693e3bd6ef6f2921"
  ]
}
```

数值限制：

```json
[
  "Numeric evidence is context only; no floating observations were replaced by exact rationals.",
  "No-order, full optimal set, epsilon and terminal/decision semantics remain those of the source AST; unresolved functions block export."
]
```

[完整来源表](source-references.json)
