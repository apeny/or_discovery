# 数值实验、完整函数与性质报告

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

**evidence_level=experimentally_observed；formal_verification=false。** 有限样本、容差和平局不是数学证明。

本页是索引；完整 V_t(x)、全部策略、配置、需求分布与全部差分行保存于 sources/ 原始字节文件，不仅是初始目标值或预览。

```json
{
  "experiments": [
    {
      "experiment_id": "93f43387-37c6-4c05-bca6-2a3d1107160e",
      "model_hash": "4e80747d023e3ad38d7448e5533b90a38f483c623b51b27a4eccacf2fb8de8db",
      "horizon": 3,
      "value_row_count": 20,
      "policy_row_count": 10,
      "numerical_tolerance": 1e-09,
      "sources": [
        {
          "ref_id": "e:c46ffac80c290fe1d5561a5a940fa37e546bef4d8eb8ec357513cc44036ef0da",
          "locator": {
            "description": "Complete optimization_experiment v1 JSON",
            "json_pointer": "",
            "line_end": null,
            "line_start": null,
            "page_end": null,
            "page_start": null
          },
          "file_sha256": "c3f551c0f584c60878405323fa7c64af6829cd06f70b38843c6fc2a1dc9ac306",
          "archived_source": "sources/c3f551c0f584c60878405323fa7c64af6829cd06f70b38843c6fc2a1dc9ac306.json"
        }
      ]
    }
  ],
  "reports": [
    {
      "property_id": "9cd1d300-e092-4d3a-abdb-59839cbcb839",
      "property_type": "submodularity",
      "status": "violated",
      "coverage": {
        "requested_periods": [
          0,
          1,
          2
        ],
        "available_state_count": 10,
        "checked_stencils": 1,
        "missing_stencils": 4,
        "missing_stencil_examples": [
          {
            "period": 1,
            "anchor": [
              0,
              0
            ],
            "absent": [
              [
                1,
                1
              ]
            ]
          },
          {
            "period": 2,
            "anchor": [
              0,
              1
            ],
            "absent": [
              [
                1,
                2
              ]
            ]
          },
          {
            "period": 2,
            "anchor": [
              1,
              0
            ],
            "absent": [
              [
                2,
                1
              ]
            ]
          },
          {
            "period": 2,
            "anchor": [
              1,
              1
            ],
            "absent": [
              [
                2,
                1
              ],
              [
                1,
                2
              ],
              [
                2,
                2
              ]
            ]
          }
        ],
        "decision_checked_stencils": 1,
        "terminal_checked_stencils": 0,
        "terminal_policy": "terminal values are extracted in full but excluded from default discovery; select the terminal period explicitly to test them",
        "periods_without_checks": [
          0,
          1
        ],
        "domain": "observed points participating in the listed comparisons; incomplete bounding boxes are not complete domains"
      },
      "difference_row_count": 1,
      "sources": [
        {
          "ref_id": "e:05059c7b50803e3ba0108f27b6256ecc3eb91a337f921d48955afcef9b326dff",
          "locator": {
            "description": "Complete numerical_property_report v1 JSON",
            "json_pointer": "",
            "line_end": null,
            "line_start": null,
            "page_end": null,
            "page_start": null
          },
          "file_sha256": "39799eb01e0842053bfe5a0c9e8be805f8504d12349797a89023ae5071ee32cc",
          "archived_source": "sources/39799eb01e0842053bfe5a0c9e8be805f8504d12349797a89023ae5071ee32cc.json"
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
