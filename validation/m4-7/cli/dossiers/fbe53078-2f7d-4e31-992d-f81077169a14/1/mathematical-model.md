# 模型、时序与参数约束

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

原始 scope/domain 保留全部限制。下列数值模型描述不是已形式化的 Lean V 定义；无法绑定的函数仍为 unresolved。

```json
{
  "model_scope": {
    "assumption_ids": [],
    "configuration_refs": [
      "e:ddd5a0346c141074d1831062182d3e93f095baa41384c27d693e3bd6ef6f2921"
    ],
    "definition_ref_ids": [
      "e:ddd5a0346c141074d1831062182d3e93f095baa41384c27d693e3bd6ef6f2921"
    ],
    "model_hashes": [
      "9cc6b51cb72d1f4c542a871a93510409824634b2ca93af70fd5342daee86c363"
    ],
    "model_id": "two-product-stochastic-inventory",
    "model_versions": [
      "1.0.0"
    ],
    "precision": {
      "certified_error_bound": false,
      "comparison_tolerance": 1e-09,
      "semantics": "binary64_observation",
      "source_tolerances": [
        {
          "absolute_tolerance": 1e-09,
          "experiment_ref_id": "e:ddd5a0346c141074d1831062182d3e93f095baa41384c27d693e3bd6ef6f2921"
        }
      ]
    },
    "scope_kind": "single_model",
    "scope_status": "resolved",
    "semantic_bindings": [
      {
        "bound_value": {
          "experiment_id": "3c40417a-03ab-4a1c-a18a-7d5110f9479a",
          "model_hash": "9cc6b51cb72d1f4c542a871a93510409824634b2ca93af70fd5342daee86c363"
        },
        "definition_ref_ids": [
          "e:ddd5a0346c141074d1831062182d3e93f095baa41384c27d693e3bd6ef6f2921"
        ],
        "parameter_path": null,
        "semantic_key": "inventory.value.numeric.v1",
        "symbol_id": "V_ddd5a0346c141074"
      }
    ]
  },
  "parameter_domain": {
    "compatibility": {
      "groups": [
        {
          "experiment_ref_ids": [
            "e:ddd5a0346c141074d1831062182d3e93f095baa41384c27d693e3bd6ef6f2921"
          ],
          "fixed_condition_hash": "2ca58b3ba37cbc7e657f45d6b44651be5ee272c1e4f784977d71aa7affaa0506",
          "group_id": "b5c476e0a15318e45338edb0818474ff0b33694ac3ac9bf0d8acb967c79cdb68",
          "varying_axes": []
        }
      ],
      "reason": "Exact fixed conditions, provenance, tolerance, quantifier, periods and finite participating-state domain agree; checked stencils retain separate lineage.",
      "status": "compatible"
    },
    "domain_kind": "finite_tested_points",
    "extrapolation": {
      "proposed": false,
      "reason": null,
      "verified": false
    },
    "proposed_domain": null,
    "tested_points": [
      {
        "configuration": {
          "capacity": 1,
          "demand": [
            {
              "family": "deterministic",
              "value": 1
            },
            {
              "family": "binomial",
              "n": 2,
              "p": 0.5
            }
          ],
          "holding_cost": [
            1.0,
            1.0
          ],
          "horizon": 3,
          "initial_inventory": [
            0,
            0
          ],
          "lost_sales_cost": [
            4.0,
            2.0
          ],
          "order_cost": [
            0.1,
            0.1
          ],
          "terminal_inventory_cost": [
            0.0,
            0.0
          ]
        },
        "experiment_ref_id": "e:ddd5a0346c141074d1831062182d3e93f095baa41384c27d693e3bd6ef6f2921",
        "model_hash": "9cc6b51cb72d1f4c542a871a93510409824634b2ca93af70fd5342daee86c363"
      }
    ],
    "varying_axes": []
  },
  "models": [
    {
      "experiment_id": "3c40417a-03ab-4a1c-a18a-7d5110f9479a",
      "model_description": {
        "assumptions": {
          "discount_factor": 1.0,
          "independent_periods": true,
          "independent_products": true,
          "lead_time": 0,
          "objective": "min_expected_total_cost",
          "probability_roundoff_normalization_tolerance": 1e-12,
          "shared_order_constraint": "q1 + q2 <= capacity",
          "shortage_handling": "lost_sales",
          "stationary_demand": true,
          "storage_capacity": "unbounded; exact finite-horizon reachable states",
          "timing": "order_then_demand_then_holding_and_shortage_cost"
        },
        "decision_variables": [
          {
            "kind": "integer",
            "lower": 0,
            "name": "q1",
            "upper": 1
          },
          {
            "kind": "integer",
            "lower": 0,
            "name": "q2",
            "upper": 1
          }
        ],
        "demand_distribution": {
          "independent_periods": true,
          "independent_products": true,
          "products": [
            {
              "effective_pmf": [
                [
                  1,
                  1.0
                ]
              ],
              "specification": {
                "family": "deterministic",
                "value": 1
              }
            },
            {
              "effective_pmf": [
                [
                  0,
                  0.25
                ],
                [
                  1,
                  0.5
                ],
                [
                  2,
                  0.25
                ]
              ],
              "specification": {
                "family": "binomial",
                "n": 2,
                "p": 0.5
              }
            }
          ]
        },
        "model_id": "two-product-stochastic-inventory",
        "model_version": "1.0.0",
        "parameters": {
          "capacity": 1,
          "demand": [
            {
              "family": "deterministic",
              "value": 1
            },
            {
              "family": "binomial",
              "n": 2,
              "p": 0.5
            }
          ],
          "holding_cost": [
            1.0,
            1.0
          ],
          "horizon": 3,
          "initial_inventory": [
            0,
            0
          ],
          "lost_sales_cost": [
            4.0,
            2.0
          ],
          "order_cost": [
            0.1,
            0.1
          ],
          "terminal_inventory_cost": [
            0.0,
            0.0
          ]
        },
        "state_variables": [
          {
            "kind": "integer",
            "lower": 0,
            "name": "inventory_1",
            "upper": null
          },
          {
            "kind": "integer",
            "lower": 0,
            "name": "inventory_2",
            "upper": null
          }
        ]
      },
      "configuration": {
        "capacity": 1,
        "demand": [
          {
            "family": "deterministic",
            "value": 1
          },
          {
            "family": "binomial",
            "n": 2,
            "p": 0.5
          }
        ],
        "holding_cost": [
          1.0,
          1.0
        ],
        "horizon": 3,
        "initial_inventory": [
          0,
          0
        ],
        "lost_sales_cost": [
          4.0,
          2.0
        ],
        "order_cost": [
          0.1,
          0.1
        ],
        "terminal_inventory_cost": [
          0.0,
          0.0
        ]
      },
      "model_hash": "9cc6b51cb72d1f4c542a871a93510409824634b2ca93af70fd5342daee86c363",
      "code_provenance": {
        "code_revision": "unknown",
        "code_worktree_dirty": "unknown",
        "float_mantissa_bits": 53,
        "platform": "Windows-10-10.0.19043-SP0",
        "python_version": "3.12.9",
        "random_seed_usage": "not_used; exact finite probability enumeration",
        "source_files": {
          "agent_models.py": "c172b6f7cbe19585cbfbd991747977fb3d69da96a57fe2bea162a1e1942c637c",
          "errors.py": "91a099fc3b33ec2592cb810e18deba289bd070cae56a6894a32935901476b8a8",
          "experiments/__init__.py": "f0eb0b3f6449f08a16e60b82f4438a6963915e092a17e401bc070f25e423dead",
          "experiments/__main__.py": "935a1c1166b0c1ea35a82256345000bf2c73ded718d77773bc27a71ecce28f7d",
          "experiments/batch.py": "dc6c53aab9ec1dfb6b75411ef9539d7e3b87288851c870508e096fcba34cee62",
          "experiments/cli.py": "26e3ad0b2ea19b91ac6ed21e6da5816c3dc21d326932669f116a1ac25345b5fc",
          "experiments/engine.py": "7d8ecf52f1819a0a3ad9721a531f1e9849bef7813da51ad208768f022e1fe242",
          "experiments/grid.py": "5c83dfbff37b7474dc1eff1a943095d54f82b4d9321fde60befdf394581df4ad",
          "experiments/integration.py": "f39e6ffc5d98d640fd65a1c1f32d5c9c4854a10f14da4c9ff2ebd130102be8a7",
          "experiments/models.py": "5e65202f674c779ec26b7d7cc7e16be9a2221875f251b0430049fd3fd5467c92",
          "experiments/provenance.py": "8e08890d9269810193ff9c4c95283e6d56db921a1ed2b671628deebe1b79c9fa",
          "experiments/storage.py": "45fa11d6d5f94a2f45ce271254189d807bbe2b0fd7bea2a44c03c8307c64c1f9",
          "models.py": "d7a8a2d57b1b174fc2bf9083c162dcc1de011639a3691bcd74be0cbd796cda7a",
          "optimization/__init__.py": "7440c6a45aa0a191df1b5eea47c1d7870ac26b681831cbc9a1061828f7c3c3fe",
          "optimization/base.py": "03bf105f3db85b126cec4d22208fa3e4deb73d18413925cce5b5b530466b0e14",
          "optimization/distributions.py": "b081d673a109c37b3371da005c2255de6a85ed651f748399927c70f83df9b590",
          "optimization/dp.py": "42b763c803255f0e573ab50f83d0ce01cede145c4a55fc8d944bb1430b7e7cca",
          "optimization/inventory.py": "91f8aff42eb417a6f93033e797a589f0f76f89272adeb2781bb2b5b47e102b01",
          "storage.py": "fb6d57f746e551745cb0ec107540cf2185f59235f9b922dab7f7317755718c78"
        },
        "source_tree_hash": "7824ab7f1dedae6898589e6e547c2ecfa9537371fc037d2dd95ca8657e1d9b04"
      },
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
  ]
}
```

[函数、类型及定义绑定](symbol-bindings.json)
