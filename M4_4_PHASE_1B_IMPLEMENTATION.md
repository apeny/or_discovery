**OR-Discovery M4.4 Phase 1B + 最小 1C 实施结果**

已完成确定性 Pattern Miner、受限 AST、独立 CLI 和不可变 JSON 验收产物；本轮停止，不进入 Phase 2。

新增核心文件：`src/or_discovery/conjectures/property_mapping.py`、`ast.py`、`patterns.py`。
新增测试：`tests/test_conjecture_patterns.py`、`tests/test_conjecture_ast.py`。
必要增量仅修改独立 `src/or_discovery/conjectures/cli.py`；原字节备份和可审查差异为 `validation/m4-4-phase-1b/cli.py.before` 与 `cli.patch`。根 CLI、Phase 1A contracts/validation/evidence 和 M1–M4.3 均未改动。

直接复用 EvidenceBundle、严格 JSON/Record 哈希校验、EvidenceClosureService.revalidate 和 SourcePolicy。矿工只接收已保存且通过 Phase 1A 复核的 Bundle；内存对象还必须给出 bundle_path，并与其文件一致。partial Bundle 不生成候选，缺失 coverage 输出审计问题，不把未知计数写成零。

接口：`MathematicalPatternMiner().mine(bundle_or_path, config) -> list[PatternCandidate]`；`save(bundle_or_path, output_root, config)` 独占输出。config 只接受 bundle_path、varying_axes、approved_source_roots、experiments_roots。输出严格使用 `Record<"pattern_candidate", ...>`，包含冻结契约全部字段；fingerprint 是 payload 去掉 pattern_id 与 pattern_fingerprint 的 canonical SHA256。新 ID/时间不参与 fingerprint。

| 模板 | 实际语义与边界 |
| --- | --- |
| monotonicity | 明确 axis/direction，使用实际正步长，不补造单位邻点 |
| discrete_convexity | 仅真实单位三点的坐标二阶差分 |
| submodularity / supermodularity | 仅真实单位方格交叉差分，符号方向分别保留 |
| threshold_structure | own_order、cross_substitution、cross_complement 的全部 epsilon 最优动作比较；不把线内存在选择诊断转换为全局 exists |
| parameter_sensitivity | 明确 varying_axes 与原报告一致，仅保留真实已运行配置点；其余固定条件、来源和实际测试域仍需相同 |

unsupported：未知结构类型/缺失必要 metadata 不按公式字符串猜测；order_threshold 的不变性/歧义结构暂不转换 AST；严格最优集合不能冒充原 detector 的 epsilon 语义；派生需求矩轴的模型族映射暂不支持。几何不匹配、未知数值谓词、AST 超过当前 64 个子句或冻结深度/节点数上限时保留可追溯记录、formal_ast=null 和原因，不进入可生成列表。缺少可确定 coverage 时不生成 PatternCandidate。

AST 实现当前有限模板需要的 Constant、Variable、Tuple、FiniteSet、ForAll、Exists、算术、比较、逻辑、FunctionApplication、IndexedVariable 和 SetMembership。严格校验封闭字段、来源别名、固定函数签名、已保存调用域、类型、变量及量词作用域；不执行 AST。未用到的 Interval、符号参数等语法安全拒绝。观测小数保留来源和 observation_taint；Nat 相减提升 Int。epsilon=0 也保持 epsilon 集合标签。

分组依据包含 model_hash（参数族仅在显式变化轴下例外）、原配置/需求、模型版本/假设、代码来源、solver、源容差及比较容差、axis/direction/mode、量词、期数角色和实际参与状态域。组内不同检查子集取真实 stencil 并集，AST 只量化这些列出的 stencil；不把 participating states 当作完整网格。多实验 sensitivity 切片保留原报告状态和逐实验行 lineage，同组相同报告按最强冲突状态归类。

去重键固定为 experiment_model_period_state_stencil_tolerance。相同模型/配置/代码及完整结果哈希的复制或复现视为同一观测，保留全部实验、报告、行 Pointer 与反例 RefID。checked_stencil_count、participating_state_count、决策/终端计数和 tested_periods 按去重后真实行计算；不按报告数投票。missing 只用已知计数或完整缺失见证计算，重叠截断预览无法确定时拒绝该组。有限参数点不做区间外推或笛卡尔积。

真实案例只读取用户指定两份 Phase 1A Bundle：

| Bundle | PatternCandidate | 支持 / 冲突 / 混合 / 未决 | 差分检查 / 反例 Ref |
| --- | --- | --- | --- |
| 9d271f42-799e-454c-a950-0086f429647e | 45aa81b6-01f9-43a3-8b91-4071fa369fa7 | 0 / 1 / 0 / 0 | 3 / 1 |
| 05bbf34f-75fe-4f4a-886a-8e70263849a5 | 2a97294f-f894-4d05-86a2-19eac442216e | 0 / 1 / 0 / 0 | 1 / 1 |

两个主验收案例共 **2 个 PatternCandidate，0 支持、2 冲突、0 混合、0 未决**；均有 AST，没有 unsupported。另一次确定性重跑产生 1 个新 ID 的不可变产物，fingerprint 与原运行一致，不算新增独立发现。全部反例来自完整 difference_values RefID，保留第 21 项及以后反例的行为由 26 项 fixture 测试验证。

真实产物位于 `validation/m4-4-phase-1b/real-cases/<monotonicity|submodularity>/patterns/`，各有 audits/pattern-mining-audit.json 和 verification.json。汇总验收为同阶段根目录 verification.json；逐命令实参、stdout/stderr 在 cli/。所有输入 Bundle 字节保持不变。默认 CLI 仅复核冻结快照，当前原件未重新授权读取，original_source_checks=not_requested、freshness=unavailable；不声称原件此刻 current。

PowerShell 示例（output-root 必须尚不存在）：

```powershell
.\.venv\Scripts\python.exe -m or_discovery.conjectures patterns mine `
  --bundle '.\validation\m4-4-phase-1a\real-cases\monotonicity\bundles\9d271f42-799e-454c-a950-0086f429647e.json' `
  --output-root '.\my-new-pattern-output'
```

敏感性报告另需重复 `--varying-axis capacity` 等显式轴。未知模板/coverage 问题返回 partial 和审计，CLI 退出 2；正常验收退出 0；目录碰撞退出 2 且不覆盖。旧 evidence 命令、根模块和控制台入口均已检查。

本轮只运行一次当前完整基线：467 项，465 通过、2 跳过，63.1 秒。TDD 红灯和必要定向测试日志均保留；新增 32 项定向测试全部通过。唯一一次最终完整 unittest：**499 项，497 通过、2 项原有 PDF/Parquet 可选测试跳过，0 失败/错误，83.895 秒**。旧 CSV、Research Agent 多轮恢复、Library Hub、KG 和 Phase 1A 回归均包含在该次完整运行中。实际 CLI 共 7 条符合预期，包括两真实案例、一次重复运行和一次输出碰撞。

一次冻结核对读取既有清单中的 2274 个文件：2273 个未变；唯一允许变化是上述独立 CLI，已验证备份等于原哈希；未授权变化和缺失均为 0。五份 Phase 0 文档、M1–M4.3、原报告/实验/Bundle、原测试和第三方参考源码保持原哈希。没有遍历全仓库或扫描全部报告；只对明示清单做最终哈希核对。

最小契约适配：M4.3 实际反例 RefID 位于 EvidenceBundle，原 PropertyReport 只有最多 20 个 counterexamples 预览，因此矿工按原 property_id/row_index 解析 Bundle 全部引用；策略容差字段实际为 action_values[*].precision.absolute_tolerance。Phase 0 契约未改写。

限制：这是有限数值证据的确定性归组，不是证明。evidence_level 始终 experimentally_observed，formal_verification 始终 false。没有 LLM、外部 API、新 DP/性质报告、CounterexampleSearch、新 KG 节点或 Registry SQLite；不会进入 Phase 2。
