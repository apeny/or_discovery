# M1–M4.5 技术设计与 M4.6 实际进度

[文档索引](README.md) · [总体架构](architecture.md) · [路线图](roadmap.md)

## 阶段和历史证据

| 阶段 | 当前实现 | 保留交付证据 |
| --- | --- | --- |
| M1 | 项目/资产 manifest、CSV/可选格式导入、统一 LLM、旧单次 CSV 研究 | [初始化](../INITIALIZATION_REPORT.md)、[CSV 流程](../RESEARCH_WORKFLOW.md) |
| M2 | 多轮 Agent、总预算、持久化记忆、回答后 Critic | [实施](../MILESTONE_2_IMPLEMENTATION.md)；早期[审计](../MILESTONE_2_AUDIT.md)反映补齐前状态 |
| Library Hub | 资源登记、类型隔离、Lean 静态索引 | [设计](../LIBRARY_HUB_DESIGN.md)、[EconCSLib 审查](../ECONCSLIB_REVIEW.md) |
| M3 | 项目隔离 KG、版本快照、stale、有限检索、Agent 注入 | [设计](../KNOWLEDGE_GRAPH_DESIGN.md)、[实施](../MILESTONE_3_IMPLEMENTATION.md) |
| M4.1–4.2 | 模型接口、双产品 DP、可复现实验 | [模型](../OPTIMIZATION_ENGINE_DESIGN.md)、[实验](../EXPERIMENT_ENGINE_DESIGN.md)、[实施](../MILESTONE_4_IMPLEMENTATION.md) |
| M4.3 | 价值/策略性质检测、动作集合、反例和参数比较 | [设计](../MATHEMATICAL_DISCOVERY_DESIGN.md)、[测试设计](../PROPERTY_TESTING_DESIGN.md)、[实施](../MILESTONE_4_3_IMPLEMENTATION.md) |
| M4.4 Phase 0 | 冻结总体契约与 AST 设计；含后续规划，不能当作全量已实现 | [架构](../M4_4_ARCHITECTURE.md)、[契约](../CONJECTURE_DATA_CONTRACT.md)、[AST](../MATHEMATICAL_EXPRESSION_AST.md)、[生命周期](../CONJECTURE_LIFECYCLE.md) |
| M4.4 Phase 1A/1B | 数值来源闭包、确定性 Pattern Miner | [1A](../M4_4_PHASE_1A_IMPLEMENTATION.md)、[1B](../M4_4_PHASE_1B_IMPLEMENTATION.md) |
| M4.4 Phase 2/3 | 离线结构化候选、规则 Critic、质量分数、人工测试审核 | [Phase 2](../M4_4_PHASE_2_IMPLEMENTATION.md)、[Phase 3](../M4_4_PHASE_3_IMPLEMENTATION.md) |
| M4.4 Phase 4A/4B | 有界数值反例搜索、证据约束修订与回归 | [4A](../M4_4_PHASE_4A_IMPLEMENTATION.md)、[4B](../M4_4_PHASE_4B_IMPLEMENTATION.md) |
| M4.5 | 证明准备、精确 IR、受限 Lean 导出、独立 Attestation | [实施](../M4_5_IMPLEMENTATION.md)、[验收](../validation/m4-5/verification.json) |
| M4.6 | 已完成离线文件交接 MVP；原生调度未接通 | [实施](../M4_6_IMPLEMENTATION.md)、[验收](../validation/m4-6/verification.json) |

截至 M4.6 保留验收为 711 项、709 通过、2 项可选跳过、0 失败。M4.5 为 672 项、670 通过、2 跳过。它们是对应历史运行结果；本次重新运行结果见[文档审计](../DOCUMENTATION_AUDIT.md)，不修改旧报告来消除历史差异。

## M1–M3：可追溯研究基础

M1 使用 JSON manifest 和源文件 SHA256；CSV 解析和统计分开，分析全部记录而只展示有限预览。M2 把单次固定 Mock 流程保留为兼容接口，在独立 `ResearchSession` / `ResearchTurn` 中实现多轮 provider 可替换调用。M3 用 SQLite foreign key、project_id 和追加规则保存图谱，避免跨项目引用；静态 Lean 声明及关系都不能自动变成已验证知识。

## M4.1：双产品失销库存模型

源码：[inventory.py](../src/or_discovery/optimization/inventory.py)、[dp.py](../src/or_discovery/optimization/dp.py)。参数与模型行为和求解器独立。

- 状态 `x=(x1,x2)`、动作 `q=(q1,q2)` 都是非负整数。
- 每期共享订货容量：`q1+q2 ≤ Q`；不是库存总容量。存储容量未设上界，但有限期、有限动作和有限需求形成有限可达层。
- 两产品需求独立，各期独立且平稳；零提前期，先订货再发生需求，未满足需求为 lost sales，折扣因子为 1。
- 分布支持 deterministic、uniform、binomial、categorical；没有隐式截断的无限支撑分布。

对产品 i，`y_i = max(x_i+q_i-d_i,0)`，`l_i=max(d_i-x_i-q_i,0)`。

```text
c(x,q,d) = Σ_i [order_cost_i*q_i + holding_cost_i*y_i + lost_sales_cost_i*l_i]
V_T(x)   = Σ_i terminal_inventory_cost_i*x_i
V_t(x)   = min_{q>=0, q1+q2<=Q} Σ_d p1(d1)*p2(d2) [c(x,q,d)+V_{t+1}(y)]
```

DP 先枚举所有可行动作下可达的状态层和转移，再后向递推。保留 `t=0..T` 全部价值行，策略仅 `0..T-1`。严格更小值才替换动作；完全相等按字典序选一个。numerical_tolerance 不会将更差动作当成 DP 最优动作。概率是浮点数，有限枚举不等于有理数或形式化精确证明。

默认 SolverConfig：horizon≤30、单期状态≤5000、总状态≤20000、每状态动作≤1000、每动作结果≤256、转移评估≤200000；超限明确失败。实现存储转移核，内存与可达状态×动作×需求组合相关。

## M4.2：实验与复现

ExperimentRecord 保存 resolved/input configuration、完整价值函数、策略、state/action space、模型描述/哈希、代码 Git revision 或 unknown、实际源码清单哈希、随机种子及容差。枚举 DP 不采样，random_seed 只是记录，不能被描述为蒙特卡洛实验。

参数网格由显式 axes 生成有限笛卡尔积，并受 max-runs 限制；这是实验生成能力。复现重新求解，比较全部状态、数值和策略，默认要求源码指纹一致。`--allow-code-change` 是显式对比覆盖，不会把新代码结果伪装成原代码运行。CSV/JSON 导出使用新目录。

## M4.3：数值性质

只在存在的可达状态上构造 stencil，默认排除终端期，可显式选期。主要检查：

```text
一阶差分 Δ_i V(x)   = V(x+e_i)-V(x)
二阶差分 Δ²_i V(x)  = V(x+2e_i)-2V(x+e_i)+V(x)
交叉差分 Δ12 V(x)   = V(x+e1+e2)-V(x+e1)-V(x+e2)+V(x)
```

单调方向控制差分符号；离散凸性要求二阶差分不小于负容差；次模交叉差分不大于容差，超模取反向。缺少完整 stencil 不能插值。报告的 holds_on_tested_domain 只适用于列出的检查点和容差。

动作分析独立重算每个可行动作 Q 值，同时保存浮点严格最小集合与 `Q-minQ≤epsilon` 集合、唯一性、runner_up_gap 和精度。阈值/替代/互补结构不能只看原 DP 单一字典序策略。

参数敏感性必须声明 varying axes，并检验其余模型条件兼容；输出真实离散点和失败边界。它不自动创造参数笛卡尔积，也不外推连续区间。

## M4.4：有限证据上的猜想迭代

```mermaid
flowchart LR
  E["完整来源闭包"] --> P["兼容分组、stencil 去重与 coverage"]
  P --> G["受约束 Mock 提案与 AST 校验"]
  G --> C["规则 Critic + 质量分类"]
  C --> H["人工 review_for_testing"]
  H --> S["有限域搜索与独立数值见证核查"]
  S --> R["有依据的有限缩域 / 新版本"]
  R --> C
```

来源闭包仅处理明确选定的优化实验、PropertyReport 和完整差分反例。契约中的 KG/material 字段不表示 Phase 1A 已能收集任意文献。Pattern 指纹按冻结规则、完整域/容差/来源计算；重复报告不算独立支持。

Generator 不执行 CounterexampleSearch。当前 ConjectureGenerator 阻止直接 OpenAICompatibleAdapter，默认 ConjectureMockAdapter。结构验证不是数学证明。Phase 3 人工接受仅授权 testing，不能提供 proof_handoff。Phase 4B 只能在数学依据目录中选择缩域条件，不能随意添加消除反例的假设；历史反例保留，新版本单独发布。

## M4.5 / M4.6：证明准备和文件桥接

M4.5 检查当前精确版本、Critic、完整非零反例搜索覆盖、当前来源、模型/域/假设绑定和真实 proof_handoff 接受。现有真实单调性 v2、次模性 v1 仍被阻断；没有用 TEST_ONLY 审批代替用户审批。

ProofObligation 原样保存 AST、量词、假设、结论和来源；观测浮点传播 observation_taint，不能变成精确有理数。库存数值 V 尚无可靠精确 Lean 定义。Real/Mathlib 和未知函数不能靠猜测补齐。只可表达的命题导出 `def ... : Prop`，不插入 sorry 或 axiom。

M4.6 复用上述包、门禁、核验器，只增加自动文件 spool。复制包和 handoff 后发布请求 READY；接收证明和 response 后发布返回 READY；collect 有界等待、重复检查绑定并调用 Lean。独立 Attestation 核验 theorem 类型、假设、工具与依赖哈希、公理、命令退出码和日志，不向 KG 写回正式 Theorem。

M4.6 保留两次成功内核核验，都是同一独立算术 TEST_ONLY 命题的不同记录；一次真实编译失败未产生 Attestation。**M4.6 已交付，不等于 Danus/Archon 原生自动求证已交付。**
