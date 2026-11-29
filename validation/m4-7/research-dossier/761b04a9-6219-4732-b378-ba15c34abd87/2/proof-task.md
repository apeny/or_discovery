# 人工证明交接任务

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

## Proof Task / 完整目标

见 [conjecture.md](conjecture.md) 的完整 AST、量词与定义域。

## Mathematical Context / Assumptions / Related Results

[模型](mathematical-model.md) · [假设](assumptions.md) · [相关结果](related-theorems.md)

## Known Counterexamples / Numerical Limitations

[全部反例](counterexamples.md) · [数值证据与限制](numerical-evidence.md)

## Expected Output

```json
{
  "status": "unresolved",
  "reason": "No exact approved package; expected Lean goal cannot be invented."
}
```

**仅用于研究讨论，不能通过 M4.6 提交核验。** 未获批准或未解析定义没有被绕过。请先独立完成实际假设/精确定义与真实审批，再使用已有 M4.5 prepare 生成合法 ProofPackage，最后按 package 模式重新导出。


M4.6 receive 仅接收未验证候选；只有独立 Lean 内核与公理检查成功才能产生 Attestation。外部 success 不会改变证明状态。
