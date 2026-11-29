# 人工证明交接任务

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

## Proof Task / 完整目标

见 [conjecture.md](conjecture.md) 的完整 AST、量词与定义域。

## Mathematical Context / Assumptions / Related Results

[模型](mathematical-model.md) · [假设](assumptions.md) · [相关结果](related-theorems.md)

## Known Counterexamples / Numerical Limitations

[全部反例](counterexamples.md) · [数值证据与限制](numerical-evidence.md)

## Expected Output

```json
{
  "theorem_name": "ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f.candidate_proof",
  "goal": "ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f.conjecture_statement",
  "allowed_contract": "One theorem with exactly the supplied goal type; restricted tactic body only. No imports, commands, declarations, sorry, native_decide or external execution."
}
```

原始合法包已逐字节保留在 [proof-package/](proof-package/README.md)。用户自行决定是否使用外部工具并人工带回 Lean 文件；这里只复用 M4.6 文件回收与核验。

```text
theorem ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f.candidate_proof : ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f.conjecture_statement := by
  <请返回真实证明；此占位行不可提交>
```

```powershell
# 这些是供用户人工执行的操作；导出本身不启动任何后端。
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution dispatch `
  --package '<本 Dossier 的 proof-package 绝对路径>' --backend archon `
  --output-root '<新的任务根目录>' --allow-test-fixture
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution receive `
  --job '<dispatch 返回的 job_path>' --proof '<人工取回的证明.lean>' --allow-test-fixture
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution collect `
  --job '<相同 job_path>' --environment '<已核实的 environment.json>' --allow-test-fixture
```

M4.6 receive 仅接收未验证候选；只有独立 Lean 内核与公理检查成功才能产生 Attestation。外部 success 不会改变证明状态。
