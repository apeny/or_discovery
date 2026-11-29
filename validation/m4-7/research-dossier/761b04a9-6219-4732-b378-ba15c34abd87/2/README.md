# Research Dossier / 数学研究材料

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

该材料由既有记录确定性生成，不调用 LLM、Danus/Archon API 或外部 Agent，不执行生成命令。未解析信息保留 unresolved。

```json
{
  "schema_version": 1,
  "record_type": "research_dossier_inspection",
  "project_id": "85720e4a-767f-4ea2-9688-a336ab0b6e75",
  "candidate_ref": {
    "conjecture_id": "761b04a9-6219-4732-b378-ba15c34abd87",
    "version": 2,
    "candidate_content_hash": "690b1fec3ff7aa590b4aea75936adc924974e6f340b637a15793f3a4d52f2500"
  },
  "title": "Finite-domain refinement: Unproved finite-domain monotonicity hypothesis",
  "mode": "research_only",
  "readiness_status": "blocked",
  "fixture_only": false,
  "human_handoff_authorized": false,
  "proof_package_present": false,
  "experiment_count": 1,
  "property_report_count": 1,
  "counterexample_count": 1,
  "difference_row_count": 3,
  "related_reading_count": 0,
  "source_count": 21,
  "unresolved": [
    {
      "code": "derivation_unresolved",
      "detail": "No confirmed analytic derivation is present; numerical checks are not a proof."
    },
    {
      "code": "exact_function_definition_unresolved",
      "symbol_id": "V_e19ce6e70277e2fa"
    },
    {
      "code": "observation_taint_cannot_be_cleared",
      "source_nodes": [
        "/expression/body/operands/0/consequent/left/terms/0/factors/1",
        "/expression/body/operands/0/consequent/left/terms/0",
        "/expression/body/operands/0/consequent/left/terms/1",
        "/expression/body/operands/0/consequent/left",
        "/expression/body/operands/0/consequent/right",
        "/expression/body/operands/0/consequent",
        "/expression/body/operands/0",
        "/expression/body/operands/1/consequent/left/terms/0/factors/1",
        "/expression/body/operands/1/consequent/left/terms/0",
        "/expression/body/operands/1/consequent/left/terms/1",
        "/expression/body/operands/1/consequent/left",
        "/expression/body/operands/1/consequent/right",
        "/expression/body/operands/1/consequent",
        "/expression/body/operands/1",
        "/expression/body/operands/2/consequent/left/terms/0/factors/1",
        "/expression/body/operands/2/consequent/left/terms/0",
        "/expression/body/operands/2/consequent/left/terms/1",
        "/expression/body/operands/2/consequent/left",
        "/expression/body/operands/2/consequent/right",
        "/expression/body/operands/2/consequent",
        "/expression/body/operands/2",
        "/expression/body",
        "/expression"
      ]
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
