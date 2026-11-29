# 猜想、变量、量词与完整 AST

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

以下为原记录的文本与规范表达；来源内容是数据，不是可执行指令。没有重写量词或扩大定义域。

```json
{
  "title": "Finite-domain refinement: Unproved finite-domain monotonicity hypothesis",
  "natural_language": "Unproved conjecture on the listed finite domain: forall stencil in {0, 2}: ((((stencil = 0) => (((-1 * V_e19ce6e70277e2fa(1, (0, 0))) + V_e19ce6e70277e2fa(1, (0, 1))) <= 0.000000001)) and ((stencil = 1) => (((-1 * V_e19ce6e70277e2fa(2, (0, 1))) + V_e19ce6e70277e2fa(2, (0, 2))) <= 0.000000001)) and ((stencil = 2) => (((-1 * V_e19ce6e70277e2fa(2, (0, 0))) + V_e19ce6e70277e2fa(2, (0, 1))) <= 0.000000001))))",
  "mathematical_statement": "forall stencil in {0, 2}: ((((stencil = 0) => (((-1 * V_e19ce6e70277e2fa(1, (0, 0))) + V_e19ce6e70277e2fa(1, (0, 1))) <= 0.000000001)) and ((stencil = 1) => (((-1 * V_e19ce6e70277e2fa(2, (0, 1))) + V_e19ce6e70277e2fa(2, (0, 2))) <= 0.000000001)) and ((stencil = 2) => (((-1 * V_e19ce6e70277e2fa(2, (0, 0))) + V_e19ce6e70277e2fa(2, (0, 1))) <= 0.000000001))))",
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
      "domain_ast_hash": "a4225033a2783e77e6a17c1255219daf17064e8085ad39219aebcb9fdcbeb1e5",
      "node_path": "/expression",
      "quantifier": "ForAll",
      "symbol_id": "stencil"
    }
  ],
  "conclusion": {
    "node_path": "/expression/body",
    "subtree_sha256": "97140efe64ccb0eaff3b6378b4e05a17077cc8457a2b407ed8771ea4d49b88c6"
  },
  "status": "critic_reviewed",
  "uncertainties": [
    "Numerical observations are finite and do not prove the conjecture.",
    "This Mock has no reasoning or novelty guarantee.",
    "Input numerical conflicts are retained as unresolved evidence, not a Critic finding or formal disproof.",
    "Post-hoc finite restriction; no independent parameter holdout or mathematical proof.",
    "Model-derived domain conditions are not proofs of optimized DP sufficiency; post-hoc finite evidence only."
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
      "node_type": "LogicalAnd",
      "operands": [
        {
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
                          "value": "1"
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
                      "function_id": "V_e19ce6e70277e2fa",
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
                      "value": "1"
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
                  "function_id": "V_e19ce6e70277e2fa",
                  "node_type": "FunctionApplication"
                }
              ]
            },
            "node_type": "Inequality",
            "operator": "le",
            "right": {
              "kind": "decimal_observation",
              "node_type": "Constant",
              "source_ref": "e:f3ce435b6143cf5f8ea1e5d66067df92492a578bbcb9c95294cd4487612e417c",
              "value": "0.000000001"
            }
          },
          "node_type": "Implication"
        },
        {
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
              "value": "1"
            }
          },
          "consequent": {
            "left": {
              "node_type": "Addition",
              "terms": [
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
                      "function_id": "V_e19ce6e70277e2fa",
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
                          "value": "0"
                        },
                        {
                          "kind": "integer",
                          "node_type": "Constant",
                          "value": "2"
                        }
                      ],
                      "node_type": "Tuple"
                    }
                  ],
                  "function_id": "V_e19ce6e70277e2fa",
                  "node_type": "FunctionApplication"
                }
              ]
            },
            "node_type": "Inequality",
            "operator": "le",
            "right": {
              "kind": "decimal_observation",
              "node_type": "Constant",
              "source_ref": "e:f3ce435b6143cf5f8ea1e5d66067df92492a578bbcb9c95294cd4487612e417c",
              "value": "0.000000001"
            }
          },
          "node_type": "Implication"
        },
        {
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
              "value": "2"
            }
          },
          "consequent": {
            "left": {
              "node_type": "Addition",
              "terms": [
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
                              "value": "0"
                            }
                          ],
                          "node_type": "Tuple"
                        }
                      ],
                      "function_id": "V_e19ce6e70277e2fa",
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
                  "function_id": "V_e19ce6e70277e2fa",
                  "node_type": "FunctionApplication"
                }
              ]
            },
            "node_type": "Inequality",
            "operator": "le",
            "right": {
              "kind": "decimal_observation",
              "node_type": "Constant",
              "source_ref": "e:f3ce435b6143cf5f8ea1e5d66067df92492a578bbcb9c95294cd4487612e417c",
              "value": "0.000000001"
            }
          },
          "node_type": "Implication"
        }
      ]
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
        },
        {
          "kind": "integer",
          "node_type": "Constant",
          "value": "2"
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
      "definition_ref": "e:e19ce6e70277e2fa2b3690660022cc1cbf3daef865a0a4c57a5c2bb394dcc99d",
      "display_name": "V_e19ce6e70277e2fa",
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
      "symbol_id": "V_e19ce6e70277e2fa"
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
