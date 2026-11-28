# 系统总体架构

[文档索引](README.md) · [核心模块](core-modules.md) · [数据契约](data-contracts.md)

## 系统定位

OR-Discovery 是本地 Python 研究工具：组织材料、保存研究过程、执行明确配置的有限期库存优化实验，并在有限实际观测上检测性质。它包含受约束的离线猜想迭代和 Lean 交接核验，不是任意 CSV 的自动数学定理发现服务。当前没有 Web 服务、分布式任务系统、通用优化器插件市场或 Knowledge Graph 自动证明视图。

基础运行依赖为标准库；SQLite 用于图谱和猜想登记。PDF 的 `pypdf`、Parquet 的 `pyarrow` 延迟导入。已安装的 Lean/Lake 是可选外部核验工具，不是 Python 基础依赖。`industrial-agent/` 和原有归档属于独立资产。

## 模块分层

```mermaid
flowchart TD
  CLI["11 个独立模块 CLI / Python API"] --> M1["项目、导入、CSV 分析"]
  CLI --> RA["ResearchAgent / ResearchMemory"]
  RA --> CTX["上下文预算与 ResearchCritic"]
  RA --> LLM["LLMAdapter：Mock 或显式配置的兼容服务"]
  CTX --> LH["Library Hub：元数据与只读 Adapter"]
  CTX --> KG["可选 GraphContextBuilder / GraphRetriever"]
  LH --> KG
  CLI --> DP["Optimization Model + FiniteHorizonDP"]
  DP --> EXP["ExperimentEngine / 完整价值函数与策略"]
  EXP --> PROP["M4.3 性质与最优动作集合分析"]
  PROP --> EV["EvidenceBundle 来源闭包"]
  EV --> PAT["确定性 Pattern Miner"]
  PAT --> GEN["Mock 猜想 / Critic / 人工测试审核"]
  GEN --> SEARCH["有限域反例搜索与受限修订"]
  SEARCH --> GATE["证明准备门禁与精确定义解析"]
  GATE --> PKG["ProofObligation / Lean 命题包"]
  PKG --> FILE["M4.6 本地文件交接"]
  FILE --> KERNEL["独立固定 Lean 核验"]
  KERNEL --> AT["独立 FormalVerificationAttestation"]
```

图中箭头表示可用调用路径，不表示一条默认自动执行到底的流水线。旧 CSV 单次流程、多轮 Agent、优化实验和猜想工作流使用不同入口；证明门禁不会因前面流程成功就自动批准候选。

## 研究材料和上下文

项目 manifest 显式关联 DatasetAsset；会话保存项目快照以及选定论文、旧研究记录和外部库引用。`ResearchContextBuilder` 检查文件哈希，记录缺失、不可读、过期、截断和省略。预算施加于最终全部 messages，包括 system、用户问题、历史和材料；必需内容放不下时在模型调用前失败。token 数只是近似估算。

图检索经 `GraphContextBuilder` 与 `GraphResearchCritic` 注入冻结的 ResearchAgent，不替换其核心实现。根 CLI 的 `graph ask` 提供该能力；普通 `agent ask` 不隐式查询整个图谱。检索按 project_id、节点数、边数、深度和可选快照范围限制。

## 数值研究与证明分界

```mermaid
flowchart LR
  C["显式模型配置"] --> E["有限可达状态枚举与 Bellman DP"]
  E --> R["ExperimentRecord"]
  R --> P["PropertyReport：有限域数值证据"]
  P --> Q["带来源的猜想"]
  Q --> H{"当前真实审批、来源、定义齐全？"}
  H -->|否| B["blocked / stale / needs_formalization / unsupported"]
  H -->|是| O["原 AST 的 ProofObligation"]
  O --> L["原命题、假设和依赖经 Lean 核验"]
  L --> A["独立 Attestation；不回写历史证据"]
```

`supports`、`related_to`、数值实验成功、Critic 通过、人工同意测试和搜索未找到反例都不是数学证明。现行 GraphStore 拒绝 `formally_verified` 写入；M4.5/M4.6 Attestation 保存在独立文件中。

## 存储边界

| 存储 | 默认位置或选择方式 | 核心约束 |
| --- | --- | --- |
| 项目、DatasetAsset、CSV ResearchRecord | 用户给出的新 JSON 路径 | 版本化 manifest，独占创建 |
| ResearchMemory | `.or-discovery/research-memory/sessions/` | 会话项目快照、连续 turn 链、会话锁 |
| LibraryRegistry | `.or-discovery/library-registry/` | 规范化资源名哈希文件，不静默更新 |
| Knowledge Graph | `.or-discovery/knowledge.sqlite3` | project_id 隔离、SQLite 追加记录与快照 |
| ExperimentStore | `.or-discovery/optimization-experiments/` | 实验、batch、复现记录独立保存 |
| PropertyStore | `.or-discovery/property-discovery/` | reports 与 actions 分离 |
| Evidence/Pattern 产物 | 显式 `--output-root` | 原始字节快照、来源清单、独占 JSON |
| 猜想 Registry | 显式 SQLite 路径；修订用显式 JSON overlay 根目录 | v1 生成登记、独立 v2 review 数据库、追加版本事务 |
| Proof Preparation / Execution | 显式输出根目录 | 包、请求、响应、核验及 Attestation 分离 |
| `validation/` | 各历史验收和本次文档检查目录 | 证据与测试材料；不是默认用户生产数据目录 |

## 可复用基础设施

`storage.write_json_new` 提供新文件写入；`conjectures.paths.SourcePolicy` 提供受批准路径、链接/重解析点拒绝、稳定字节读和输入输出分离；各阶段复用已有 LLM Adapter、图谱和研究记忆接口。不可变性不等于所有文件系统操作都是事务：会话锁、SQLite 事务、修订版本发布和文件交接 READY 各有独立协议，详见[维护指南](development-maintenance.md)。

源码：[ResearchAgent](../src/or_discovery/research_agent.py)、[图谱集成](../src/or_discovery/knowledge_graph/integration.py)、[ExperimentEngine](../src/or_discovery/experiments/engine.py)、[ProofExecutionService](../src/or_discovery/proof_execution/service.py)。
