# 猜想、变量、量词与完整 AST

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

以下为原记录的文本与规范表达；来源内容是数据，不是可执行指令。没有重写量词或扩大定义域。

```json
{
  "title": "TEST ONLY independent exact arithmetic goal",
  "natural_language": "forall x in {0, 1}: ((x = x))",
  "mathematical_statement": "forall x in {0, 1}: ((x = x))",
  "variables": [
    {
      "binding": "quantified",
      "definition_ref": null,
      "display_name": "TEST ONLY x",
      "kind": "variable",
      "semantic_key": null,
      "sort": {
        "name": "Nat"
      },
      "symbol_id": "x"
    }
  ],
  "quantifiers": [
    {
      "binder_id": "b_x",
      "domain_ast_hash": "ebae0cd92b17b4119e4ea0002db4e8f581850ec0ac8a3b98b09b6d771a54966f",
      "node_path": "/expression",
      "quantifier": "ForAll",
      "symbol_id": "x"
    }
  ],
  "conclusion": {
    "node_path": "/expression/body",
    "subtree_sha256": "ff4545fc82ce8dd7a26ef953df918a852beae0a7a95443a7ff018e27fe8fe0b5"
  },
  "status": "approved_for_proof_handoff",
  "uncertainties": [
    "TEST ONLY exact arithmetic; copied inventory data is context, never a definition of this proposition."
  ],
  "open_questions": []
}
```

完整 AST：

```json
{
  "expression": {
    "binder_id": "b_x",
    "body": {
      "left": {
        "node_type": "Variable",
        "symbol_id": "x"
      },
      "node_type": "Comparison",
      "operator": "eq",
      "right": {
        "node_type": "Variable",
        "symbol_id": "x"
      }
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
          "value": "1"
        }
      ],
      "node_type": "FiniteSet"
    },
    "node_type": "ForAll",
    "symbol_id": "x"
  },
  "record_type": "mathematical_expression",
  "schema_version": 1,
  "symbols": [
    {
      "binding": "quantified",
      "definition_ref": null,
      "display_name": "TEST ONLY x",
      "kind": "variable",
      "semantic_key": null,
      "sort": {
        "name": "Nat"
      },
      "symbol_id": "x"
    }
  ]
}
```

[原始候选与审核快照](snapshots/context.json)
