# OR-Discovery M4.7 更新说明

标签：`m4.7-research-dossier-mvp`

分支：`codex/m4.7-research-dossier`

本次增加 Mathematical Research Dossier，将已有研究猜想、证据和证明包整理为研究者可阅读、可人工交接、可校验来源的材料。

## 新增功能

- 新增独立 `or_discovery.research_dossier` 包，提供 `ResearchDossierService.inspect`、`export`、`verify` 和对应 CLI。
- 按猜想 ID 和版本独立导出：完整 AST、变量和量词、模型与参数、假设、符号绑定、数值证据、全部已知违反行、Critic 与人工审查记录，以及人工证明任务。
- 保留完整实验和性质报告原始字节、来源引用和 SHA256；归档完整差分数据，不受反例预览前 20 项限制。
- 已有合法 ProofPackage 保持原字节和 Lean 声明；缺失定义、假设、推导或批准时明确标记 `unresolved`，研究讨论材料不冒充可核验的证明包。
- 输出独占创建，拒绝覆盖已有版本；检测来源变化、包篡改、归档篡改、额外文件和页面与快照不一致。
- 默认核对当前来源与授权；`--snapshot-only` 仅检查快照完整性，不授予当前授权。
- 附加定理与定义只能显式选择同项目已有 KG 引用；静态 Lean 索引继续保留原证据等级和许可证状态。
- 人工返回 Lean 文件继续复用 M4.6 的 `receive` / `collect`、Lean 内核检查与 FormalVerificationAttestation。

## 命令入口

```powershell
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier --help
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier inspect --help
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier export --help
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier verify --help
```

完整的真实案例命令及人工证明交接步骤见 [M4.7 实施报告](M4_7_IMPLEMENTATION.md)。

## 验收结果

- 全项目 unittest：736 项，734 通过，2 项可选依赖跳过，零失败或错误。
- 新增 25 项测试全部通过；14 项实际 CLI 检查通过。
- 54 项 M4.5/M4.6 定向基线测试通过。
- 已导出 3 份真实研究材料：单调性猜想 v1、v2 和次模性猜想 v1，保留历史反例。
- 人工文件回收使用真实 Lean 内核验证了正确证明与错误证明两条路径。成功 Attestation 的范围仅为 `isolated_test_fixture`，真实研究猜想未获得形式化验证。
- M4.7 冻结验收中 3,627 份既有文件 SHA256 未变，204 处文档链接有效。

机器结果见 [verification.json](validation/m4-7/verification.json)；实际材料见 [单调性猜想 v2](validation/m4-7/research-dossier/761b04a9-6219-4732-b378-ba15c34abd87/2/README.md)。

## 兼容性与限制

M1–M4.6 业务代码、根 CLI、既有猜想、审批和 Attestation 均未修改。本次没有调用 Danus/Archon API、启动外部 Agent、调用付费 LLM 或自动创建正式定理。

真实案例仍缺少证明交接所需的精确定义或批准，因此保持 `research_only`。数值证据不构成数学证明，导出或人工审查不会提升证明状态。Lean 回收沿用现有受审查的文件契约及 tactic 白名单，不接受任意外部代码。

共享 SQLite 原始数据库不随项目材料复制；保存数据库哈希和所选项目记录。实时校验需要原来源路径；离线快照校验不能替代当前授权。
