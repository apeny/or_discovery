# Research Dossier / 数学研究材料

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

该材料由既有记录确定性生成，不调用 LLM、Danus/Archon API 或外部 Agent，不执行生成命令。未解析信息保留 unresolved。

```json
{
  "schema_version": 1,
  "record_type": "research_dossier_inspection",
  "project_id": "61bc105d-66aa-43f8-8d34-d3acae10da88",
  "candidate_ref": {
    "conjecture_id": "fbe53078-2f7d-4e31-992d-f81077169a14",
    "version": 1,
    "candidate_content_hash": "4023f97db170ec68b0bb0c2afcd52159ab8d52c9da70bf78a59a6c2b9b5ee3ed"
  },
  "title": "TEST ONLY independent exact arithmetic goal",
  "mode": "proof_package_bound",
  "readiness_status": "ready_for_preparation",
  "fixture_only": true,
  "human_handoff_authorized": false,
  "proof_package_present": true,
  "experiment_count": 1,
  "property_report_count": 1,
  "counterexample_count": 1,
  "difference_row_count": 3,
  "related_reading_count": 0,
  "source_count": 16,
  "unresolved": [
    {
      "code": "derivation_unresolved",
      "detail": "No confirmed analytic derivation is present; numerical checks are not a proof."
    },
    {
      "code": "related_theorems_unresolved",
      "detail": "No linked result was supplied; no theorem name or citation was invented."
    }
  ],
  "evidence_level": "experimentally_observed",
  "formal_verification": false
}
```

- [猜想与 AST](conjecture.md)
- [数学模型](mathematical-model.md)
- [假设](assumptions.md)
- [推导和审核](derivation.md)
- [数值证据](numerical-evidence.md)
- [反例](counterexamples.md)
- [相关结果](related-theorems.md)
- [人工交接](proof-task.md)
- [Lean 命题](lean-statement.lean)
- [符号绑定](symbol-bindings.json)
- [来源表](source-references.json)

原路径、SHA256 和字节归档都保留；共享 SQLite 只保留 hash 与本项目选定记录，不复制其他项目数据库内容。移动后的快照完整性检查不授予当前审批，也不保证原路径仍可读取。
