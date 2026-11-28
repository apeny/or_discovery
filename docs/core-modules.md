# 核心模块设计

[文档索引](README.md) · [Python 签名目录](python-api.md) · [CLI 参考](cli-reference.md)

## 模块职责与边界

| 模块 | 输入与输出 | 关键行为 |
| --- | --- | --- |
| [models / ingest](../src/or_discovery/ingest.py) | 本地 CSV/PDF/Parquet → DatasetAsset | SHA256、大小、预览；可选依赖延迟导入；不执行输入材料 |
| [analysis](../src/or_discovery/analysis.py) | CSV asset → 列统计字典 | 全行流式统计、缺失值、数值/文本分类；不推断一般数学规律 |
| [workflow](../src/or_discovery/workflow.py) | CSV、问题、新输出路径 → ResearchRecord v1 | 固定 Mock 单次研究；保留原两条消息和 provider 约束 |
| [research_agent](../src/or_discovery/research_agent.py) | session_id、问题 → ResearchTurn | 恢复历史、构造 context、调用 Adapter、Critic、保存成功或失败轮次 |
| [research_context](../src/or_discovery/research_context.py) | 会话、历史、实验元数据 → ResearchContext | 总字符预算、来源哈希、明确裁剪与省略 |
| [research_memory](../src/or_discovery/research_memory.py) | 项目快照、轮次、手工实验记录 | 项目校验、连续轮次、会话写锁、新文件持久化 |
| [research_critic](../src/or_discovery/research_critic.py) | 回答、context → Critique | 假设、依据、引用、未知性和夸大检查；规则通过不代表数学验证 |
| [llm](../src/or_discovery/llm.py) | `Sequence[ChatMessage]` → LLMResponse | 同步文本 complete；Mock 或标准库 HTTP 兼容服务 |
| [libraries](../src/or_discovery/libraries/registry.py) | LibraryResource → 不可变登记、筛选、只读检索 | unknown 不推断许可，Python/Lean/论文能力分离 |
| [knowledge_graph](../src/or_discovery/knowledge_graph/store.py) | 节点、关系、快照 → 受限查询 | 来源与项目归属、追加 SQLite、stale 检查 |
| [optimization](../src/or_discovery/optimization/base.py) | FiniteHorizonModel → DPSolution | 参数/需求模型与求解器分离；完整可达层和后向 DP |
| [experiments](../src/or_discovery/experiments/engine.py) | 显式配置/参数网格 → ExperimentRecord / batch | 完整函数和策略、代码来源、复现、CSV/JSON 导出 |
| [discovery](../src/or_discovery/discovery/detectors.py) | 完整 ExperimentRecord → PropertyReport | 实际 stencil 检查，独立重算动作集合，不插值缺失状态 |
| [conjectures.evidence](../src/or_discovery/conjectures/evidence.py) | 明确报告/实验根及批准路径 → EvidenceBundle | 来源闭包与完整 difference_values 反例引用，不扫描任意库 |
| [conjectures.patterns](../src/or_discovery/conjectures/patterns.py) | 已验证 Bundle、配置 → PatternCandidate | 模板映射、严格兼容性分组、去重、coverage、确定性 fingerprint |
| [conjectures.workflow](../src/or_discovery/conjectures/workflow.py) | Bundle、Pattern、问题 → 候选和 generation run | 当前生成走离线 Mock；严格 AST/引用验证，最高 schema_validated |
| [conjectures.critic / review](../src/or_discovery/conjectures/review.py) | 精确版本、来源 → Critic、质量分数、人工决定 | CAS 序列、幂等键；当前人工接受 scope 为 review_for_testing |
| [counterexample_search](../src/or_discovery/conjectures/counterexample_search/search.py) | 候选、Bundle、SearchSpec → run / witness / audit | 有界数值求值和 DP，独立见证复核，不制造证明 |
| [refinement](../src/or_discovery/conjectures/refinement/workflow.py) | 已验证搜索结果 → 新版本及回归 | 有依据的有限限制目录、Mock 提案、Critic 与搜索回归，旧反例保留 |
| [proof_preparation](../src/or_discovery/proof_preparation/service.py) | 当前候选/审批 → 诊断、IR、9 文件包 | 门禁、精确定义、受限 Lean AST 翻译及独立核验 |
| [proof_execution](../src/or_discovery/proof_execution/service.py) | 合法包和返回证明 → collection / Attestation | 本地文件桥接、READY 发布、完整性复核；不执行原生 Agent |

## 三条实际工作流

```mermaid
sequenceDiagram
  participant U as 用户
  participant A as ResearchAgent
  participant M as ResearchMemory
  participant C as ContextBuilder
  participant L as LLMAdapter
  participant R as ResearchCritic
  U->>A: ask(session_id, question)
  A->>M: load_session / lock / turns
  A->>C: build(session, history, experiments)
  C-->>A: 受总预算约束的 messages 与 sources
  A->>L: complete(messages)
  L-->>A: LLMResponse
  A->>R: evaluate(response, context)
  A->>M: save_turn
  A-->>U: ResearchTurn（失败亦留痕）
```

```mermaid
flowchart LR
  M["create_inventory(configuration)"] --> S["FiniteHorizonDP.solve"]
  S --> E["ExperimentStore.save"]
  E --> D["PropertyDataExtractor"]
  D --> P["Detector / OptimalActionSetAnalyzer"]
  P --> PS["PropertyStore.save"]
  PS --> B["EvidenceClosureService.collect"]
  B --> PM["MathematicalPatternMiner.mine"]
```

```mermaid
sequenceDiagram
  participant D as dispatch
  participant J as 新任务目录
  participant P as receive
  participant C as collect
  participant V as M4.5 ProofVerifier
  D->>J: 复制包 / handoff / request / READY
  P->>J: 校验返回文件 / response / READY
  C->>J: 有界等待并复核全部绑定
  C->>V: 固定环境独立 Lean 核验
  V-->>C: attempt + 可选可信 Attestation
  C->>J: 新 collection.json
```

## 可替换接口

ResearchAgent 允许注入 adapter、context_builder、critic；测试用 Spy/Fake，不调用真实付费 API。图谱经这组扩展点接入。`FiniteHorizonModel` 是 Protocol，求解器只枚举其动作、结果、转移与成本；但当前 ExperimentEngine 的工厂和持久化校验只接受已实现的双产品库存模型，不能据此宣称任意模型已能直接运行。

Library `PythonAdapter` 默认仅 AST 静态检查；只有 execution-approved 资源加宿主显式 `trusted_callables` 白名单才可调用。LeanAdapter 仅静态检索；PaperAdapter 读取文本或可选 PDF，不提供证明执行。

## 错误处理和一致性

- 源/输出路径冲突、重复 ID、未知枚举与无效哈希拒绝，不修复或覆盖历史产物。
- ResearchAgent 保存 context/model/critic 阶段失败记录，隐藏 provider 异常细节；CSV v1 不冒充多轮会话。
- DP 超限抛 `SolverLimitExceeded`，不返回裁剪状态空间的伪解；batch 可保留逐项失败并报告未完成。
- PropertyReport 由实际行状态决定总体状态；无检查数据是 inconclusive。
- 猜想和来源校验的结构合法性、原始字节完整性、当前 freshness 是不同检查，不能互相替代。
- M4.6 worker 或返回文件不授予证明权威；只有 M4.5 可信核验器和后续 Attestation 绑定复查能授予 kernel_checked。

具体字段与异常类签名见[数据契约](data-contracts.md)和[Python API](python-api.md)。
