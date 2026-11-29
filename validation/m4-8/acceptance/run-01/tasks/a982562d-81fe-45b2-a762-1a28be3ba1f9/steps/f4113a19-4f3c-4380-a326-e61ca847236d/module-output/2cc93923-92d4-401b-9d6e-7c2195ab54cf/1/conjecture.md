# 猜想、变量、量词与完整 AST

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

以下为原记录的文本与规范表达；来源内容是数据，不是可执行指令。没有重写量词或扩大定义域。

```json
{
  "title": "Unproved finite-domain submodularity hypothesis",
  "natural_language": "Conjecture: the displayed numerical predicate holds on precisely the listed saved domain, conditional on the supplied model configuration. Known conflicts remain unresolved.",
  "mathematical_statement": "forall stencil in {0}: (((stencil = 0) => ((V_c46ffac80c290fe1(2, (0, 0)) + (-1 * V_c46ffac80c290fe1(2, (1, 0))) + (-1 * V_c46ffac80c290fe1(2, (0, 1))) + V_c46ffac80c290fe1(2, (1, 1))) <= 0.000000001)))",
  "variables": [
    {
      "binding": "quantified",
      "definition_ref": null,
      "display_name": "stencil",
      "kind": "variable",
      "semantic_key": null,
      "sort": {
        "name": "Nat"
      },
      "symbol_id": "stencil"
    }
  ],
  "quantifiers": [
    {
      "binder_id": "b_stencil",
      "domain_ast_hash": "2b0d8398da7ed6c9b97055b614c577519df503ed0c3c5800b366dd582c751075",
      "node_path": "/expression",
      "quantifier": "ForAll",
      "symbol_id": "stencil"
    }
  ],
  "conclusion": {
    "node_path": "/expression/body/consequent",
    "subtree_sha256": "67f42b24e43deac05f4a765895fbc11440250f72bb4c319c715f6da5ab255cec"
  },
  "status": "critic_reviewed",
  "uncertainties": [
    "Numerical observations are finite and do not prove the conjecture.",
    "This Mock has no reasoning or novelty guarantee.",
    "Input numerical conflicts are retained as unresolved evidence, not a Critic finding or formal disproof."
  ],
  "open_questions": [
    "Do the recorded numerical conflicts apply to this hypothesis? Further review has not been performed."
  ]
}
```

完整 AST：

```json
{
  "expression": {
    "binder_id": "b_stencil",
    "body": {
      "antecedent": {
        "left": {
          "node_type": "Variable",
          "symbol_id": "stencil"
        },
        "node_type": "Comparison",
        "operator": "eq",
        "right": {
          "kind": "integer",
          "node_type": "Constant",
          "value": "0"
        }
      },
      "consequent": {
        "left": {
          "node_type": "Addition",
          "terms": [
            {
              "arguments": [
                {
                  "kind": "integer",
                  "node_type": "Constant",
                  "value": "2"
                },
                {
                  "items": [
                    {
                      "kind": "integer",
                      "node_type": "Constant",
                      "value": "0"
                    },
                    {
                      "kind": "integer",
                      "node_type": "Constant",
                      "value": "0"
                    }
                  ],
                  "node_type": "Tuple"
                }
              ],
              "function_id": "V_c46ffac80c290fe1",
              "node_type": "FunctionApplication"
            },
            {
              "factors": [
                {
                  "kind": "integer",
                  "node_type": "Constant",
                  "value": "-1"
                },
                {
                  "arguments": [
                    {
                      "kind": "integer",
                      "node_type": "Constant",
                      "value": "2"
                    },
                    {
                      "items": [
                        {
                          "kind": "integer",
                          "node_type": "Constant",
                          "value": "1"
                        },
                        {
                          "kind": "integer",
                          "node_type": "Constant",
                          "value": "0"
                        }
                      ],
                      "node_type": "Tuple"
                    }
                  ],
                  "function_id": "V_c46ffac80c290fe1",
                  "node_type": "FunctionApplication"
                }
              ],
              "node_type": "Multiplication"
            },
            {
              "factors": [
                {
                  "kind": "integer",
                  "node_type": "Constant",
                  "value": "-1"
                },
                {
                  "arguments": [
                    {
                      "kind": "integer",
                      "node_type": "Constant",
                      "value": "2"
                    },
                    {
                      "items": [
                        {
                          "kind": "integer",
                          "node_type": "Constant",
                          "value": "0"
                        },
                        {
                          "kind": "integer",
                          "node_type": "Constant",
                          "value": "1"
                        }
                      ],
                      "node_type": "Tuple"
                    }
                  ],
                  "function_id": "V_c46ffac80c290fe1",
                  "node_type": "FunctionApplication"
                }
              ],
              "node_type": "Multiplication"
            },
            {
              "arguments": [
                {
                  "kind": "integer",
                  "node_type": "Constant",
                  "value": "2"
                },
                {
                  "items": [
                    {
                      "kind": "integer",
                      "node_type": "Constant",
                      "value": "1"
                    },
                    {
                      "kind": "integer",
                      "node_type": "Constant",
                      "value": "1"
                    }
                  ],
                  "node_type": "Tuple"
                }
              ],
              "function_id": "V_c46ffac80c290fe1",
              "node_type": "FunctionApplication"
            }
          ]
        },
        "node_type": "Inequality",
        "operator": "le",
        "right": {
          "kind": "decimal_observation",
          "node_type": "Constant",
          "source_ref": "e:05059c7b50803e3ba0108f27b6256ecc3eb91a337f921d48955afcef9b326dff",
          "value": "0.000000001"
        }
      },
      "node_type": "Implication"
    },
    "domain": {
      "element_sort": {
        "name": "Nat"
      },
      "elements": [
        {
          "kind": "integer",
          "node_type": "Constant",
          "value": "0"
        }
      ],
      "node_type": "FiniteSet"
    },
    "node_type": "ForAll",
    "symbol_id": "stencil"
  },
  "record_type": "mathematical_expression",
  "schema_version": 1,
  "symbols": [
    {
      "binding": "declared_function",
      "definition_ref": "e:c46ffac80c290fe1d5561a5a940fa37e546bef4d8eb8ec357513cc44036ef0da",
      "display_name": "V_c46ffac80c290fe1",
      "kind": "function",
      "semantic_key": "inventory.value.numeric.v1",
      "sort": {
        "arguments": [
          {
            "name": "Nat"
          },
          {
            "element": {
              "name": "Nat"
            },
            "length": 2,
            "name": "Vector"
          }
        ],
        "name": "Function",
        "result": {
          "name": "Real"
        }
      },
      "symbol_id": "V_c46ffac80c290fe1"
    },
    {
      "binding": "quantified",
      "definition_ref": null,
      "display_name": "stencil",
      "kind": "variable",
      "semantic_key": null,
      "sort": {
        "name": "Nat"
      },
      "symbol_id": "stencil"
    }
  ]
}
```

[原始候选与审核快照](snapshots/context.json)
