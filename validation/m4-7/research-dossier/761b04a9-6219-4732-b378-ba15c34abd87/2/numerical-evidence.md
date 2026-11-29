# 数值实验、完整函数与性质报告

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

**evidence_level=experimentally_observed；formal_verification=false。** 有限样本、容差和平局不是数学证明。

本页是索引；完整 V_t(x)、全部策略、配置、需求分布与全部差分行保存于 sources/ 原始字节文件，不仅是初始目标值或预览。

```json
{
  "experiments": [
    {
      "experiment_id": "978988aa-71c5-4aa8-8609-bb0c50f4c992",
      "model_hash": "9cc6b51cb72d1f4c542a871a93510409824634b2ca93af70fd5342daee86c363",
      "horizon": 3,
      "value_row_count": 10,
      "policy_row_count": 6,
      "numerical_tolerance": 1e-09,
      "sources": [
        {
          "ref_id": "e:e19ce6e70277e2fa2b3690660022cc1cbf3daef865a0a4c57a5c2bb394dcc99d",
          "locator": {
            "description": "Complete optimization_experiment v1 JSON",
            "json_pointer": "",
            "line_end": null,
            "line_start": null,
            "page_end": null,
            "page_start": null
          },
          "file_sha256": "9c912b9113b2437cb6046bdb9604cd7bc960b45024e4fea6ebfaa142187c53e3",
          "archived_source": "sources/9c912b9113b2437cb6046bdb9604cd7bc960b45024e4fea6ebfaa142187c53e3.json"
        }
      ]
    }
  ],
  "reports": [
    {
      "property_id": "9e4f4757-0f22-4186-8107-8bfbba92c425",
      "property_type": "monotonicity",
      "status": "violated",
      "coverage": {
        "requested_periods": [
          0,
          1,
          2
        ],
        "available_state_count": 6,
        "checked_stencils": 3,
        "missing_stencils": 0,
        "missing_stencil_examples": [],
        "decision_checked_stencils": 3,
        "terminal_checked_stencils": 0,
        "terminal_policy": "terminal values are extracted in full but excluded from default discovery; select the terminal period explicitly to test them",
        "periods_without_checks": [
          0
        ],
        "domain": "observed points participating in the listed comparisons; incomplete bounding boxes are not complete domains"
      },
      "difference_row_count": 3,
      "sources": [
        {
          "ref_id": "e:f3ce435b6143cf5f8ea1e5d66067df92492a578bbcb9c95294cd4487612e417c",
          "locator": {
            "description": "Complete numerical_property_report v1 JSON",
            "json_pointer": "",
            "line_end": null,
            "line_start": null,
            "page_end": null,
            "page_start": null
          },
          "file_sha256": "0a5a2e9d7bf9467f6a6bef0c8bd7d96e2d0149fd31082748709704957fede1fc",
          "archived_source": "sources/0a5a2e9d7bf9467f6a6bef0c8bd7d96e2d0149fd31082748709704957fede1fc.json"
        }
      ]
    }
  ],
  "supporting_evidence": []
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
