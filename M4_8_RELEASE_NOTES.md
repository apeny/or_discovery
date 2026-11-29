# M4.8 更新说明：任务账本与可观测性

M4.8 为已有研究引擎增加独立的任务追踪层，让研究材料、执行步骤、失败、重试、人工交接和输出文件能够沿同一条任务历史核验。

本次在 M4.7 提交 `97ec1e46247a35d6d700b6a1c6d7c8fd35749886` 基础上增量发布。原 M1–M4.7 代码、配置、依赖和历史结果保持冻结。本说明是新增发布文档，不改写实施时已封存的验证记录。

## 新增功能

- **任务账本**：使用标准库 SQLite 保存 TaskRun、StepRun、TaskEvent 和 ArtifactRef；事务保证事件与投影一致，支持项目隔离、幂等、SHA256 事件链和历史重放。
- **步骤追踪**：支持 20 个阶段及依赖关系，区分必需、可选、不适用、实际执行、历史记录观察与明确跳过；任务执行、数学研究和形式化验证分别记录状态。
- **服务适配**：复用已有实验、性质检测、证据闭包、Pattern Miner、Mock 生成、Critic、反例、ProofPackage、文件交接及 Dossier 接口，不重写数学算法或原审批门禁。
- **中断恢复**：核对进程 PID 和创建标记；保留中断、失败和孤立输出。重试创建新步骤并记录原因、父尝试和输入变化，恢复不会重复派发原证明 Job。
- **人工交接**：记录操作对象哈希、时间、结果和本地身份声明；该声明不替代原数学审批，也不授予证明状态。
- **可核验报告**：输出 JSON、Markdown、事件前缀、产物清单与 manifest，通过发布事件绑定报告哈希；来源篡改仍会使完整性校验失败。
- **独立 CLI 与健康检查**：新增 `python -m or_discovery.task_runs`，提供创建、运行、列表、详情、时间线、步骤、产物、报告、验证、恢复与默认只读健康检查。
- **Windows 边界处理**：统一长短路径别名、限制嵌套请求的读取范围、保护已有输出目录，并为原生 Lean 进程保留路径长度空间。

## 使用入口

在工作区根目录的 PowerShell 中：

```powershell
.\.venv\Scripts\python.exe -m or_discovery.task_runs --help
.\.venv\Scripts\python.exe -m or_discovery.task_runs `
  --ledger .\validation\m4-8\acceptance\run-01\task-ledger.sqlite3 list
```

创建新任务、配置 Profile、记录人工操作和显式重试的完整用法见 [M4_8_IMPLEMENTATION.md](M4_8_IMPLEMENTATION.md)。原 CLI 保持不变；通过原入口独立运行的操作不会自动获得 TaskRun。

## 验证结果

| 项目 | 实际结果 |
| --- | --- |
| 旧基线 | 736 项：734 通过，2 项可选依赖跳过 |
| 最终完整回归 | 796 项：794 通过，2 项可选依赖跳过，0 失败 |
| 新增测试 | 60 项 |
| 端到端场景 | T01–T14 全部通过 |
| 新旧 CLI 检查 | 26 条命令达到预期 |
| 验收账本 | 16 个任务、187 条事件，完整性和外键检查通过 |
| 原文件冻结 | 3923 份清单内原文件哈希一致，无修改、无缺失 |

验收覆盖三份真实 Dossier、缺失输入、数值冲突、Critic 阻断、人工等待与继续、真实进程终止和重启、三次重试、重复请求、篡改、跨项目拒绝以及 TEST_ONLY 隔离。最初的 Windows 路径与启动器 PID 验收失败及其产物均保留，没有覆盖历史记录。

真实 Lean 成功与失败路径仅使用隔离测试材料。成功 Attestation 的范围是 `isolated_test_fixture`，没有将真实研究猜想标记为已证明，没有自动创建正式 Theorem。

## 范围与限制

- 使用显式任务入口追踪，不自动监控所有旧 CLI、桌面进程或外部工具。
- 原生 Danus/Archon 自动执行未启用；证明交接继续使用现有人工文件流程。
- 生成包装固定使用 Mock；本次未调用真实 LLM 或付费 API、未执行外部 Agent、未新增依赖。
- 进程身份未知、代码发生变化或副作用无法解释时，需要人工核查；不推断成功。
- 部分复杂检测和后续猜想版本搜索采用现有结果只读引用，具体支持边界见实施报告。
- 历史 `verification.json` 中的 `git_committed=false` / `git_pushed=false` 描述实施验收时刻；本次新增 Git 提交与标签记录后续发布动作，不修改该历史快照。

## 证据与文件清单

- [最终机器验收](validation/m4-8/verification.json)
- [最终完整测试日志](validation/m4-8/final-tests-02.log)
- [端到端验收](validation/m4-8/acceptance/run-01/acceptance.json)
- [CLI 检查](validation/m4-8/cli-results.json)
- [冻结检查](validation/m4-8/freeze-check.json)
- [实施文件及哈希清单](validation/m4-8/new-files.json)
