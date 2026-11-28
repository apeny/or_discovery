# 数据结构与接口契约

[文档索引](README.md) · [Python API](python-api.md) · [阶段设计](milestones.md)

## 版本与校验入口

本页描述已实现的 JSON 和 Python 数据对象，不把 Phase 0 的全部远期 Schema 当作当前支持。字段来自 dataclass、序列化方法和严格校验器；本页后半的字段目录由实际 AST 提取。最终读写应调用 `from_dict()` 或所在模块 validator，而非依靠文档手工拼 JSON。

项目/资产 manifest、Agent、数值实验/性质、证据和证明产物多为 `schema_version=1`，但不共用同一根 envelope。生成 Registry 的 SQLite user_version=1；ReviewRegistry user_version=2 是数据库版本，不能写成候选 schema_version=2。候选 version=2+ 表示修订版本，仍有独立 record/schema/hash。

并非每个旧 manifest 都拒绝未知字段：如 ResearchProject.from_dict 按已知字段读取；Evidence、Pattern、猜想和证明闭合契约则要求精确字段集。不要将某一模块的宽松读取推广为其他模块也接受额外字段。

## 项目、资产、研究会话

| 对象 | 根结构与主要字段 | 不变量 |
| --- | --- | --- |
| ResearchProject | schema_version、id、name、description、created_at、datasets | 时间含时区；项目内资产 ID/path 不重复 |
| DatasetAsset | schema_version、id、name、path、format、size_bytes、sha256、row_count、columns、metadata、created_at | format=csv/pdf/parquet；sha256 小写 64 位；行数未知为 null |
| ResearchRecord | 旧 CSV record_type=research_run v1，项目/资产、问题、统计、interaction、时间和步骤 | Mock-only、固定两消息校验保留；与 ResearchTurn 不可互换 |
| ResearchSession | record_type=research_session v1、项目快照、papers、research_records、libraries、registry_path、id、created_at | 明确关联来源；不是只存外部项目路径 |
| ResearchTurn | agent_turn v1、session/project、sequence、parent_turn_id、问题、context、response、critique、error、时间及 requested_budget | completed/failed 均可持久化；序列与父链连续 |
| ContextSource | id、kind、title、path、sha256、commit_hash、locator、proof_status、license、status、reason、content、facts | 缺失/过期/省略/截断有明确状态；引用不能只剩无来源文本 |

ContextBudget 默认 max_chars=24000、max_source_chars=6000、max_history_turns=8。总长度是 messages 的 roles/content 及 JSON 开销的实际字符数；近似 token 不是模型窗口保证。ResearchContext.to_dict 会记录预算和实际使用情况。

### 两个 ExperimentRecord

`agent_models.ExperimentRecord` 是会话手工记录：hypothesis、method、parameters、metrics、result、limitations、seed、research_record 及 session/project 身份。它不执行 DP。

`experiments.models.ExperimentRecord` 是数值优化完整记录，主要字段分组如下；不能只保存 initial_expected_cost 就冒充完整实验：

| 分组 | 字段 |
| --- | --- |
| 身份 | experiment_id、model_id、model_version、project_id、project_snapshot、batch_id、created_at |
| 参数 | parameter_set、demand_distribution、horizon、configuration、input_configuration、grid_parameters |
| 求解结果 | state_space、action_space、solver_config、objective_values、optimal_policy |
| 复现与来源 | model_hash、code_revision、code_provenance、result_hash、reproduction_of、random_seed、numerical_tolerance |
| 证据 | evidence_level=experimentally_observed、formal_verification=false |

`objective_values.value_function` 是 `{period,state,value}` 行；策略是 `{period,state,action}` 行。state_space 包含所有 `0..T` 可达层，不能用矩形外推网格替代。code_revision 无真实 Git 证据时为 unknown；code_provenance 仍记录实际源文件 SHA。result_hash 绑定 model_hash、state/action space、solver_config、全部 values 和 policy；模型描述/配置还会由 from_dict 重新校验。

## Library Hub 与 Knowledge Graph

LibraryResource v1 包含 name、description、repository_url、domain、resource_type、programming_language、runtime、version、commit_hash、license、capabilities、dependencies、integration_method、local_path、review_status、security_notes，以及 license_verified、license_evidence、reuse_permission。unknown 不能代替核实；许可为 unknown 时禁止标记已验证或允许复用。reuse_permission 取 unknown/conditional/restricted，reuse_permitted 仅表示经过记录审查的有条件复用。

资源类型：unknown/python/lean/paper/algorithm-code；审查状态：unknown/unreviewed/reviewed/execution-approved/rejected。执行能力是 Adapter 独立能力，不能由 language 或 license 推断。

GraphNode / GraphEdge / Provenance 字段见下方自动目录。节点类型为 ResearchQuestion、MathematicalModel、Definition、Theorem、Algorithm、Paper、Library、Experiment、Conjecture；关系为 contains、imports、references、cites、related_to、tested_by、supports。

证据等级词汇：source_declared、static_indexed、experimentally_observed、literature_reported、human_asserted、formally_verified。**现行 GraphStore 的模型与 SQLite 明确拒绝 formally_verified/verified 写入**，该词汇存在不等于已开放正式定理存储。supports 不是证明，静态 Lean Theorem 节点也只是带源声明类型。

快照保存 project/library、resource 元数据、commit、源 manifest、index 路径/hash、registry metadata hash、声明数等。stale 检查比较实际文件、索引和元数据，不依赖定理名字猜数学含义。

### SQLite 与 JSON 登记结构

| 存储 | 当前表或文件 | 身份、关联与不可变性 |
| --- | --- | --- |
| GraphStore（user_version=1） | snapshots、nodes、node_domains、edges；formal_theorems view | 主键含 project_id；关系端点和快照使用同项目外键；UPDATE/DELETE 触发器拒绝；正式证据写入有额外 CHECK |
| ConjectureRegistry（user_version=1） | schema_migrations、records、record_links、run_requests、run_outcomes、candidates、events | records 以 project_id+record_id 定位；引用包含目标 hash/type；候选只存 version=1，生成事件序列只允许 1..3 |
| ReviewRegistry（user_version=2） | 保留前述表，增加 review_critics、review_decisions、review_events、review_commands、review_migration_receipts | 新库迁移保留原库；review 命令以项目+幂等键和 request hash 约束；序列与最新 Critic 精确绑定 |
| RefinementRegistry（JSON overlay） | registry.json；projects/project/conjectures/cid/base.json；versions/002.json 等 | base 绑定原 review 库；新版本事务包含候选、Critic、事件与修订来源；不可原地覆盖或跳号 |

实际 DDL 与校验分别见 [GraphStore](../src/or_discovery/knowledge_graph/store.py)、[生成 Registry](../src/or_discovery/conjectures/registry.py)、[ReviewRegistry](../src/or_discovery/conjectures/review_registry.py)、[修订 Registry](../src/or_discovery/conjectures/refinement/registry.py)。不同 application_id / user_version 的数据库不能混用。文件 hash、迁移脚本 hash 和数据库版本也不能相互代替。

## PropertyReport 与动作集合

PropertyReport 根为 `schema_version=1, record_type=numerical_property_report`。字段包括 property_id、property_type、mathematical_expression、model_id/hash、tested_experiments、tested_parameter_domain、tested_state_count、tested_periods、difference_values、tolerance、status、counterexamples、limitations、coverage、metadata、created_at、evidence_level、formal_verification。

状态只有 holds_on_tested_domain、violated、inconclusive；由实际 difference 行与参数敏感性结果校验。tested_parameter_domain.kind=finite_samples_only，不能写连续外推。tested_state_count 是实际参与状态去重计数，不是所有可达状态总数。

报告展示的 counterexamples 可能只是前 20 项；完整违反项保留在 difference_values。来源闭包和 Pattern Miner 必须覆盖全部违反行，不能只信展示列表。ActionSetAnalysis 的 rows 同时保存 q_values、strict_optimal_actions、epsilon 意义的 optimal_actions、唯一性、数值平局、差距和 precision；两组集合不等价。

## Evidence / Pattern / Conjecture 的 envelope

```json
{
  "schema_version": 1,
  "record_type": "由具体契约限定的类型",
  "record_id": "实际 UUID",
  "project_id": "实际项目 UUID",
  "created_at": "带时区 ISO 时间",
  "content_sha256": "对不含本字段的规范 JSON 计算的 SHA256",
  "payload": {}
}
```

这是结构说明，示意文字不是可提交的真实记录。RecordRef 使用 `{record_type,record_id,content_sha256}`；VersionRef 使用 `{conjecture_id,version,candidate_content_hash}`；Evidence RefID 是应用计算的 `e:SHA256` 来源引用标识，不能用随机字符串替代它。artifact 的原字节文件哈希、规范 payload 哈希和 candidate_content_hash 含义不同。

| 对象 | 主要 payload | 实际边界 |
| --- | --- | --- |
| EvidenceBundle | 问题、显式来源 refs、实验/报告/反例引用、模型哈希、参数点、source_manifest、omissions、completeness、freshness | Phase 1A 只接受其数值闭包切片；KG/confirmed materials/assumption_records 当前不因字段存在而自动可收集 |
| PatternCandidate | bundle_ref、pattern_fingerprint、性质、表达/AST、model_scope、parameter_domain、detector_configuration、三类 report refs、反例、coverage、limitations、miner 版本/hash | observed_support/observed_conflict/mixed/inconclusive；无法可靠 AST 映射时为 null 且不可进入生成列表 |
| MathematicalAssumption | assumption_id、statement、formal_ast、category、source_ref_ids、确认状态/引用、model_scope_hash、内容 hash、limitations | 当前 Generator 新假设是 proposed；不能自动变 human_confirmed |
| ConjectureCandidate | 标题、自然语言、mathematical_statement、formal_ast、variables、quantifiers、assumptions/bindings、conclusion、model_scope、parameter_domain、支持/冲突/theorem 引用、bundle/pattern refs、generation_run_id、origin、version、parent、status、event_seq、candidate_content_hash、renderer、uncertainties | Phase 2 最高 schema_validated；实际版本由对应 Registry 校验 |
| CriticReport | 精确 candidate/version、bundle、9 组 checks、findings、verdict、recommendation、代码版本/hash、method | pass_with_limits/needs_revision/reject/inconclusive；规则通过不证明命题 |
| HumanReviewRecord | reviewer 身份、时间、精确版本、最新 Critic/CE 引用、scope、decision、comments、requested_changes、state_change、acknowledgement | 现有 Phase 3 producer 只允许 review_for_testing；不能从中推断 proof_handoff 已批准 |
| RefinementRecord | 原/新版本、逐项 changes、原因、trigger、证据、保留冲突、generation_run、author、新 draft 状态 | 追加版本、完整 lineage，不删除反例或改写原猜想 |

coverage 必须区分 checked_stencil_count、participating_state_count、tested_periods、decision_stencil_count、terminal_stencil_count、missing_stencil_count、coverage_ref_ids。去重键为 `experiment_model_period_state_stencil_tolerance`。计数未知不得填写伪零。

模型组比较需一致的参数、需求、期数、代码、容差、axis/direction/mode、量词及实际域；只允许显式 varying_axes 差异。实验 Engine 可以生成网格，但 Pattern/Sensitivity 不可自行创造未测试参数点。

## 受限 AST

根为 `{schema_version:1, record_type:mathematical_expression, symbols:[...], expression:{...}}`。变量必须绑定，量词保留顺序和域，根类型为 Bool；严格区分 forall 与 exists、决策/终端、严格动作与 epsilon 集合。

当前节点有 Variable、Constant、Addition、Subtraction、Multiplication、Comparison、Inequality、LogicalAnd、LogicalOr、Implication、ForAll、Exists、FunctionApplication、SetMembership、Tuple、IndexedVariable、FiniteSet。Phase 0 中的 Interval 等规划不属于现行 AST validator 的全量支持。

类型为 Bool、Nat、Int、Rational、Real、定长 Vector、Set 和受限 Function。Constant 的 decimal_observation 必须绑定实际数值来源，不是精确 Real 常数。Nat 减法按契约提升 Int。当前数值函数是固定 catalog 中的 value/epsilon/float_strict 语义，不能导出任意 Python 函数或执行字符串。

## 搜索和生命周期

M4.3 `discovery.counterexamples.CounterexampleSearch` 从已检查差分行提取/缩小反例。M4.4 `CounterexampleSearchService` 则根据 SearchSpec 执行有界数值搜索和独立见证重算，它们不是同一个接口。

SearchSpec 闭合字段包括 candidate/project、bundle/pattern refs、search_mode、variable_domains、parameter_domains、period_scope、tolerance、求值/求解/时间限额、random_seed、stop_on_first_witness、authorization、批准源根与 extension_acknowledged。run/witness/audit 使用独立 Phase 4A 根 envelope，含 candidate_ref、search_spec_hash、search_domain_hash、source_hashes、result_hash、search_status 和 payload；不套用上述通用 content_sha256 envelope。

实际搜索状态有 counterexample_found、witness_validated、no_counterexample_in_tested_domain、inconclusive、unsupported、stale、failed。没有发现反例不表示全域真，也不能自动产生 proof_handoff 接受。

```mermaid
stateDiagram-v2
  state "新版本 draft" as revision_draft
  [*] --> draft
  draft --> generated
  generated --> schema_validated
  schema_validated --> critic_reviewed
  critic_reviewed --> human_reviewed: 明确测试审核
  critic_reviewed --> rejected
  human_reviewed --> queued_for_counterexample
  queued_for_counterexample --> counterexample_tested
  counterexample_tested --> revision_draft: 有依据的修订
```

此图表示跨阶段概念流程，不是可绕过 Registry 的通用 transition API。Phase 4A run 不修改原候选；Phase 4B 追加独立版本事务；实际 producer 的允许状态比冻结总体规划更窄。M4.5 检查 approved_for_proof_handoff 的真实证据，但不生产该审批；不会增加 proved 状态。

## M4.5 证明义务与 Attestation

ProofObligation 使用独立扁平闭合结构：schema/record_type、obligation/project、精确 candidate_ref/hash、原 AST/projections、假设、scope/domain、function/definition/theorem bindings、evidence refs、numerical limitations、unresolved obligations、semantic_fidelity、observation_taint、type_map、authorization、fixture_only 和 content_hash。数值来源不足以绑定精确 V 时必须阻断。

包固定 9 文件：manifest.json、obligation.json、assumptions.json、symbol-bindings.json、source-references.json、theorem-statement.lean、proof-task.json、README.md、hashes.json。包摘要绑定文件哈希映射，hashes.json 本身不循环包含自身哈希；外层验收可记录该文件 SHA。重新计算外壳哈希仍不能合法改变原 goal、假设和 IR 绑定。

FormalVerificationAttestation 是独立扁平 JSON，不修改 M4.4 record。绑定 candidate、obligation/package、statement/proof/driver、assumptions、Lean/Lake 版本、toolchain/manifest/dependencies、真实命令/退出码、目标类型、日志、公理、时间、scope 和 content_hash。theorem_type_hash_kind 明确是 Lean #check 渲染声明文本的 UTF-8 SHA256，不是声称内核 Expr 的标准化摘要。

## M4.6 文件协议

request 类型为 proof_execution_request：job_id、backend/profile、package_path、精确项目/版本/hash、fixture_only、全部交接文件 hash 和 content_hash。response 类型为 proof_execution_response：同一 job/request/package 绑定、固定 candidate.lean、proof_sha256、proof_origin=external_file、fixture_only，且 kernel_checked/formal_verification 必为 false。

请求和响应各有最后创建的空 READY；缺少标记不能视为发布完成。collection 为新记录，含 request/package、backend/transport、等待/错误、attempt/attestation 路径和核验状态；只有可信核验成功才可设置 kernel_checked。TEST_ONLY 成功时 formal_verification 表示该测试命题的内核检查，research_formal_verification 仍为 false。文件生产者身份没有被 receipt 认证。

## 自动字段目录

下列目录由源码生成，列出所有公开 dataclass 字段及核心闭合字段集，便于避免同名类型混淆；默认表达式是 Python 源表达式而非执行结果。阅读时结合前述不变量及具体 `to_dict/from_dict`；内部辅助对象不构成长期稳定接口保证。

### or_discovery.agent_models.ContextBudget

[源码](../src/or_discovery/agent_models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `max_chars` | `int` | `24000` |
| `max_source_chars` | `int` | `6000` |
| `max_history_turns` | `int` | `8` |

### or_discovery.agent_models.FileReference

[源码](../src/or_discovery/agent_models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `path` | `str` | 无默认；通常为构造必填 |
| `sha256` | `str` | `'unknown'` |

### or_discovery.agent_models.LibraryReference

[源码](../src/or_discovery/agent_models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `name` | `str` | 无默认；通常为构造必填 |
| `query` | `str` | `''` |

### or_discovery.agent_models.ResearchSession

[源码](../src/or_discovery/agent_models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `project` | `ResearchProject` | 无默认；通常为构造必填 |
| `papers` | `list[FileReference]` | `field(default_factory=list)` |
| `research_records` | `list[FileReference]` | `field(default_factory=list)` |
| `libraries` | `list[LibraryReference]` | `field(default_factory=list)` |
| `registry_path` | `str` | `'unknown'` |
| `id` | `str` | `field(default_factory=lambda: str(uuid4()))` |
| `created_at` | `str` | `field(default_factory=now)` |

### or_discovery.agent_models.ContextSource

[源码](../src/or_discovery/agent_models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `id` | `str` | 无默认；通常为构造必填 |
| `kind` | `str` | 无默认；通常为构造必填 |
| `title` | `str` | 无默认；通常为构造必填 |
| `content` | `str` | `''` |
| `path` | `str` | `'unknown'` |
| `sha256` | `str` | `'unknown'` |
| `commit_hash` | `str` | `'unknown'` |
| `locator` | `str` | `'unknown'` |
| `proof_status` | `str` | `'not-applicable'` |
| `license` | `str` | `'unknown'` |
| `status` | `str` | `'available'` |
| `reason` | `str` | `''` |
| `original_chars` | `int` | `0` |
| `facts` | `dict[str, Any]` | `field(default_factory=dict)` |

### or_discovery.agent_models.ResearchContext

[源码](../src/or_discovery/agent_models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `project_id` | `str` | 无默认；通常为构造必填 |
| `session_id` | `str` | 无默认；通常为构造必填 |
| `question` | `str` | 无默认；通常为构造必填 |
| `messages` | `list[ChatMessage]` | 无默认；通常为构造必填 |
| `sources` | `list[ContextSource]` | 无默认；通常为构造必填 |
| `history` | `list[dict[str, Any]]` | 无默认；通常为构造必填 |
| `budget` | `ContextBudget` | 无默认；通常为构造必填 |

### or_discovery.agent_models.CriticFinding

[源码](../src/or_discovery/agent_models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `code` | `str` | 无默认；通常为构造必填 |
| `severity` | `str` | 无默认；通常为构造必填 |
| `message` | `str` | 无默认；通常为构造必填 |
| `reference_ids` | `list[str]` | `field(default_factory=list)` |

### or_discovery.agent_models.Critique

[源码](../src/or_discovery/agent_models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `verdict` | `str` | 无默认；通常为构造必填 |
| `findings` | `list[CriticFinding]` | 无默认；通常为构造必填 |
| `recommendation` | `str` | 无默认；通常为构造必填 |

### or_discovery.agent_models.ResearchTurn

[源码](../src/or_discovery/agent_models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `session_id` | `str` | 无默认；通常为构造必填 |
| `project_id` | `str` | 无默认；通常为构造必填 |
| `sequence` | `int` | 无默认；通常为构造必填 |
| `question` | `str` | 无默认；通常为构造必填 |
| `status` | `str` | 无默认；通常为构造必填 |
| `started_at` | `str` | 无默认；通常为构造必填 |
| `completed_at` | `str` | 无默认；通常为构造必填 |
| `id` | `str` | `field(default_factory=lambda: str(uuid4()))` |
| `parent_turn_id` | `str \| None` | `None` |
| `context` | `ResearchContext \| None` | `None` |
| `response` | `LLMResponse \| None` | `None` |
| `critique` | `Critique \| None` | `None` |
| `error` | `dict[str, Any] \| None` | `None` |
| `path` | `str` | `'unknown'` |
| `requested_budget` | `ContextBudget \| None` | `None` |

### or_discovery.agent_models.ExperimentRecord

[源码](../src/or_discovery/agent_models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `session_id` | `str` | 无默认；通常为构造必填 |
| `project_id` | `str` | 无默认；通常为构造必填 |
| `hypothesis` | `str` | 无默认；通常为构造必填 |
| `method` | `str` | 无默认；通常为构造必填 |
| `parameters` | `dict[str, Any]` | 无默认；通常为构造必填 |
| `metrics` | `dict[str, Any]` | 无默认；通常为构造必填 |
| `result` | `str` | 无默认；通常为构造必填 |
| `limitations` | `list[str]` | 无默认；通常为构造必填 |
| `seed` | `int \| None` | `None` |
| `research_record` | `FileReference \| None` | `None` |
| `id` | `str` | `field(default_factory=lambda: str(uuid4()))` |
| `created_at` | `str` | `field(default_factory=now)` |

### or_discovery.config.Settings

[源码](../src/or_discovery/config.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `provider` | `str` | `'mock'` |
| `model` | `str` | `'mock-v1'` |
| `base_url` | `str` | `'https://api.openai.com/v1'` |
| `timeout_seconds` | `float` | `30.0` |
| `api_key` | `str` | `field(default='', repr=False)` |

### or_discovery.conjectures.counterexample_search.optimizer.SolvedModel

[源码](../src/or_discovery/conjectures/counterexample_search/optimizer.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `record` | `ExperimentRecord` | 无默认；通常为构造必填 |
| `path` | `Path` | 无默认；通常为构造必填 |
| `action_analysis` | `dict \| None` | 无默认；通常为构造必填 |
| `optimizer_kind` | `str` | 无默认；通常为构造必填 |
| `expected_model_hash_override` | `str \| None` | `None` |

### or_discovery.conjectures.critic.CriticContext

[源码](../src/or_discovery/conjectures/critic.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `bundle` | `dict` | 无默认；通常为构造必填 |
| `patterns` | `list` | 无默认；通常为构造必填 |
| `refs` | `dict` | 无默认；通常为构造必填 |
| `sources` | `dict` | 无默认；通常为构造必填 |
| `catalog` | `dict` | 无默认；通常为构造必填 |
| `health` | `dict` | 无默认；通常为构造必填 |

### or_discovery.conjectures.prompts.GenerationContext

[源码](../src/or_discovery/conjectures/prompts.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `bundle` | `dict` | 无默认；通常为构造必填 |
| `patterns` | `list` | 无默认；通常为构造必填 |
| `sources` | `dict` | 无默认；通常为构造必填 |
| `refs` | `dict` | 无默认；通常为构造必填 |
| `model_guards` | `list` | 无默认；通常为构造必填 |
| `rendered_refs` | `list` | 无默认；通常为构造必填 |
| `omitted_refs` | `list` | 无默认；通常为构造必填 |
| `catalog` | `dict` | 无默认；通常为构造必填 |
| `domains` | `dict` | 无默认；通常为构造必填 |
| `required_conflicts` | `list` | 无默认；通常为构造必填 |

### or_discovery.discovery.actions.ActionSetAnalysis

[源码](../src/or_discovery/discovery/actions.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `analysis_id` | `str` | 无默认；通常为构造必填 |
| `experiment_id` | `str` | 无默认；通常为构造必填 |
| `model_hash` | `str` | 无默认；通常为构造必填 |
| `source_data_hash` | `str` | 无默认；通常为构造必填 |
| `tolerance` | `float` | 无默认；通常为构造必填 |
| `rows` | `list` | 无默认；通常为构造必填 |
| `provenance` | `dict` | 无默认；通常为构造必填 |
| `integrity_hash` | `str` | `field(init=False)` |

### or_discovery.discovery.data.PropertyData

[源码](../src/or_discovery/discovery/data.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `experiment_id` | `str` | 无默认；通常为构造必填 |
| `model_id` | `str` | 无默认；通常为构造必填 |
| `model_hash` | `str` | 无默认；通常为构造必填 |
| `horizon` | `int` | 无默认；通常为构造必填 |
| `values` | `dict` | 无默认；通常为构造必填 |
| `policy` | `dict` | 无默认；通常为构造必填 |
| `parameters` | `dict` | 无默认；通常为构造必填 |
| `demand_distribution` | `dict` | 无默认；通常为构造必填 |
| `state_space` | `dict` | 无默认；通常为构造必填 |
| `action_space` | `dict` | 无默认；通常为构造必填 |
| `numerical_tolerance` | `float` | 无默认；通常为构造必填 |
| `code_provenance` | `dict` | 无默认；通常为构造必填 |
| `source` | `dict` | 无默认；通常为构造必填 |
| `configuration` | `dict` | 无默认；通常为构造必填 |
| `record_json` | `str \| None` | `None` |
| `data_hash` | `str` | `field(init=False)` |

### or_discovery.discovery.integration.HumanReview

[源码](../src/or_discovery/discovery/integration.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `reviewer` | `str` | 无默认；通常为构造必填 |
| `decision` | `str` | 无默认；通常为构造必填 |
| `reviewed_at` | `str` | 无默认；通常为构造必填 |
| `report_sha256` | `str` | 无默认；通常为构造必填 |
| `scope` | `str` | 无默认；通常为构造必填 |

### or_discovery.discovery.reports.PropertyReport

[源码](../src/or_discovery/discovery/reports.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `property_id` | `str` | 无默认；通常为构造必填 |
| `property_type` | `str` | 无默认；通常为构造必填 |
| `mathematical_expression` | `str` | 无默认；通常为构造必填 |
| `model_id` | `str` | 无默认；通常为构造必填 |
| `model_hash` | `str \| list` | 无默认；通常为构造必填 |
| `tested_experiments` | `list` | 无默认；通常为构造必填 |
| `tested_parameter_domain` | `dict` | 无默认；通常为构造必填 |
| `tested_state_count` | `int` | 无默认；通常为构造必填 |
| `tested_periods` | `list` | 无默认；通常为构造必填 |
| `difference_values` | `list` | 无默认；通常为构造必填 |
| `tolerance` | `float` | 无默认；通常为构造必填 |
| `status` | `str` | 无默认；通常为构造必填 |
| `counterexamples` | `list` | 无默认；通常为构造必填 |
| `limitations` | `list` | 无默认；通常为构造必填 |
| `coverage` | `dict` | `field(default_factory=dict)` |
| `metadata` | `dict` | `field(default_factory=dict)` |
| `created_at` | `str` | `field(default_factory=now)` |
| `evidence_level` | `str` | `'experimentally_observed'` |
| `formal_verification` | `bool` | `False` |

### or_discovery.experiments.models.ExperimentRecord

[源码](../src/or_discovery/experiments/models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `experiment_id` | `str` | 无默认；通常为构造必填 |
| `model_id` | `str` | 无默认；通常为构造必填 |
| `model_version` | `str` | 无默认；通常为构造必填 |
| `parameter_set` | `dict` | 无默认；通常为构造必填 |
| `demand_distribution` | `dict` | 无默认；通常为构造必填 |
| `horizon` | `int` | 无默认；通常为构造必填 |
| `state_space` | `dict` | 无默认；通常为构造必填 |
| `action_space` | `dict` | 无默认；通常为构造必填 |
| `solver_config` | `dict` | 无默认；通常为构造必填 |
| `objective_values` | `dict` | 无默认；通常为构造必填 |
| `optimal_policy` | `list` | 无默认；通常为构造必填 |
| `model_hash` | `str` | 无默认；通常为构造必填 |
| `code_revision` | `str` | 无默认；通常为构造必填 |
| `random_seed` | `int \| None` | 无默认；通常为构造必填 |
| `numerical_tolerance` | `float` | 无默认；通常为构造必填 |
| `created_at` | `str` | 无默认；通常为构造必填 |
| `configuration` | `dict` | 无默认；通常为构造必填 |
| `input_configuration` | `dict` | 无默认；通常为构造必填 |
| `model_description` | `dict` | 无默认；通常为构造必填 |
| `code_provenance` | `dict` | 无默认；通常为构造必填 |
| `result_hash` | `str` | 无默认；通常为构造必填 |
| `project_id` | `str` | `'unknown'` |
| `project_snapshot` | `dict \| None` | `None` |
| `batch_id` | `str \| None` | `None` |
| `grid_parameters` | `dict` | `field(default_factory=dict)` |
| `reproduction_of` | `str \| None` | `None` |
| `evidence_level` | `str` | `'experimentally_observed'` |
| `formal_verification` | `bool` | `False` |

### or_discovery.knowledge_graph.models.Provenance

[源码](../src/or_discovery/knowledge_graph/models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `source_id` | `str` | 无默认；通常为构造必填 |
| `path` | `str` | `'unknown'` |
| `sha256` | `str` | `'unknown'` |
| `repository_url` | `str` | `'unknown'` |
| `commit_hash` | `str` | `'unknown'` |
| `locator` | `str` | `'unknown'` |
| `license` | `str` | `'unknown'` |
| `source_url` | `str` | `'unknown'` |

### or_discovery.knowledge_graph.models.GraphNode

[源码](../src/or_discovery/knowledge_graph/models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `project_id` | `str` | 无默认；通常为构造必填 |
| `node_type` | `str` | 无默认；通常为构造必填 |
| `title` | `str` | 无默认；通常为构造必填 |
| `sources` | `list[Provenance]` | 无默认；通常为构造必填 |
| `evidence_level` | `str` | 无默认；通常为构造必填 |
| `content` | `str` | `''` |
| `domain` | `list[str]` | `field(default_factory=lambda: ['unknown'])` |
| `proof_status` | `str` | `'unknown'` |
| `snapshot_id` | `str \| None` | `None` |
| `metadata` | `dict[str, Any]` | `field(default_factory=dict)` |
| `id` | `str` | `field(default_factory=lambda: str(uuid4()))` |
| `created_at` | `str` | `field(default_factory=now)` |

### or_discovery.knowledge_graph.models.GraphEdge

[源码](../src/or_discovery/knowledge_graph/models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `project_id` | `str` | 无默认；通常为构造必填 |
| `source_id` | `str` | 无默认；通常为构造必填 |
| `target_id` | `str` | 无默认；通常为构造必填 |
| `relation` | `str` | 无默认；通常为构造必填 |
| `sources` | `list[Provenance]` | 无默认；通常为构造必填 |
| `evidence_level` | `str` | 无默认；通常为构造必填 |
| `metadata` | `dict[str, Any]` | `field(default_factory=dict)` |
| `id` | `str` | `field(default_factory=lambda: str(uuid4()))` |
| `created_at` | `str` | `field(default_factory=now)` |

### or_discovery.knowledge_graph.retrieval.RetrievalConfig

[源码](../src/or_discovery/knowledge_graph/retrieval.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `enabled` | `bool` | `True` |
| `max_nodes` | `int` | `8` |
| `max_edges` | `int` | `16` |
| `max_depth` | `int` | `1` |
| `domain` | `str \| None` | `None` |
| `snapshot_ids` | `tuple[str, ...]` | `()` |

### or_discovery.libraries.adapters.base.AdapterCapabilities

[源码](../src/or_discovery/libraries/adapters/base.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `can_read` | `bool` | `True` |
| `can_search` | `bool` | `True` |
| `can_execute` | `bool` | `False` |
| `can_verify` | `bool` | `False` |

### or_discovery.libraries.adapters.base.KnowledgeItem

[源码](../src/or_discovery/libraries/adapters/base.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `resource_name` | `str` | 无默认；通常为构造必填 |
| `kind` | `str` | 无默认；通常为构造必填 |
| `name` | `str` | 无默认；通常为构造必填 |
| `path` | `str` | 无默认；通常为构造必填 |
| `line_start` | `int` | 无默认；通常为构造必填 |
| `line_end` | `int` | 无默认；通常为构造必填 |
| `text` | `str` | 无默认；通常为构造必填 |
| `signature` | `str` | 无默认；通常为构造必填 |
| `source_sha256` | `str` | 无默认；通常为构造必填 |
| `commit_hash` | `str` | 无默认；通常为构造必填 |
| `license` | `str` | 无默认；通常为构造必填 |
| `source_url` | `str` | 无默认；通常为构造必填 |
| `proof_status` | `str` | `'not-applicable'` |
| `surface` | `str` | `'unknown'` |
| `truncated` | `bool` | `False` |
| `context` | `dict[str, Any]` | `field(default_factory=dict)` |

### or_discovery.libraries.adapters.base.ResourceAdapter

[源码](../src/or_discovery/libraries/adapters/base.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `suffixes` | `set[str]` | `set()` |

### or_discovery.libraries.models.LibraryResource

[源码](../src/or_discovery/libraries/models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `name` | `str` | 无默认；通常为构造必填 |
| `description` | `str` | `'unknown'` |
| `repository_url` | `str` | `'unknown'` |
| `domain` | `list[str]` | `field(default_factory=lambda: ['unknown'])` |
| `resource_type` | `str` | `'unknown'` |
| `programming_language` | `str` | `'unknown'` |
| `runtime` | `str` | `'unknown'` |
| `version` | `str` | `'unknown'` |
| `commit_hash` | `str` | `'unknown'` |
| `license` | `str` | `'unknown'` |
| `capabilities` | `list[str]` | `field(default_factory=lambda: ['unknown'])` |
| `dependencies` | `list[str]` | `field(default_factory=lambda: ['unknown'])` |
| `integration_method` | `str` | `'unknown'` |
| `local_path` | `str` | `'unknown'` |
| `review_status` | `str` | `'unknown'` |
| `security_notes` | `list[str]` | `field(default_factory=lambda: ['Execution is disabled by default.'])` |
| `license_verified` | `bool` | `False` |
| `license_evidence` | `str` | `'unknown'` |
| `reuse_permission` | `str` | `'unknown'` |

### or_discovery.llm.ChatMessage

[源码](../src/or_discovery/llm.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `role` | `str` | 无默认；通常为构造必填 |
| `content` | `str` | 无默认；通常为构造必填 |

### or_discovery.llm.LLMResponse

[源码](../src/or_discovery/llm.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `content` | `str` | 无默认；通常为构造必填 |
| `model` | `str` | 无默认；通常为构造必填 |
| `provider` | `str` | 无默认；通常为构造必填 |
| `usage` | `dict[str, Any]` | `field(default_factory=dict)` |

### or_discovery.models.DatasetAsset

[源码](../src/or_discovery/models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `name` | `str` | 无默认；通常为构造必填 |
| `path` | `str` | 无默认；通常为构造必填 |
| `format` | `str` | 无默认；通常为构造必填 |
| `size_bytes` | `int` | 无默认；通常为构造必填 |
| `sha256` | `str` | 无默认；通常为构造必填 |
| `id` | `str` | `field(default_factory=lambda: str(uuid4()))` |
| `row_count` | `int \| None` | `None` |
| `columns` | `list[str]` | `field(default_factory=list)` |
| `metadata` | `dict[str, Any]` | `field(default_factory=dict)` |
| `created_at` | `datetime` | `field(default_factory=_now)` |

### or_discovery.models.ResearchProject

[源码](../src/or_discovery/models.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `name` | `str` | 无默认；通常为构造必填 |
| `description` | `str` | `''` |
| `id` | `str` | `field(default_factory=lambda: str(uuid4()))` |
| `datasets` | `list[DatasetAsset]` | `field(default_factory=list)` |
| `created_at` | `datetime` | `field(default_factory=_now)` |

### or_discovery.optimization.base.Variable

[源码](../src/or_discovery/optimization/base.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `name` | `str` | 无默认；通常为构造必填 |
| `kind` | `str` | 无默认；通常为构造必填 |
| `lower` | `int \| None` | 无默认；通常为构造必填 |
| `upper` | `int \| None` | 无默认；通常为构造必填 |

### or_discovery.optimization.base.Outcome

[源码](../src/or_discovery/optimization/base.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `demand` | `Vector` | 无默认；通常为构造必填 |
| `probability` | `float` | 无默认；通常为构造必填 |

### or_discovery.optimization.base.FiniteHorizonModel

[源码](../src/or_discovery/optimization/base.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `horizon` | `int` | 无默认；通常为构造必填 |
| `initial_state` | `Vector` | 无默认；通常为构造必填 |
| `state_variables` | `tuple[Variable, ...]` | 无默认；通常为构造必填 |
| `decision_variables` | `tuple[Variable, ...]` | 无默认；通常为构造必填 |

### or_discovery.optimization.distributions.FiniteDemand

[源码](../src/or_discovery/optimization/distributions.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `spec_json` | `str` | 无默认；通常为构造必填 |
| `pmf` | `tuple[tuple[int, float], ...]` | 无默认；通常为构造必填 |

### or_discovery.optimization.dp.SolverConfig

[源码](../src/or_discovery/optimization/dp.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `numerical_tolerance` | `float` | `1e-09` |
| `max_horizon` | `int` | `30` |
| `max_states_per_period` | `int` | `5000` |
| `max_total_states` | `int` | `20000` |
| `max_actions_per_state` | `int` | `1000` |
| `max_outcomes_per_action` | `int` | `256` |
| `max_transition_evaluations` | `int` | `200000` |

### or_discovery.optimization.dp.DPSolution

[源码](../src/or_discovery/optimization/dp.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `initial_state` | `tuple[int, ...]` | 无默认；通常为构造必填 |
| `values` | `dict` | 无默认；通常为构造必填 |
| `policy` | `dict` | 无默认；通常为构造必填 |
| `transition_evaluations` | `int` | 无默认；通常为构造必填 |

### or_discovery.optimization.inventory.InventoryParameters

[源码](../src/or_discovery/optimization/inventory.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `capacity` | `int` | 无默认；通常为构造必填 |
| `horizon` | `int` | 无默认；通常为构造必填 |
| `initial_inventory` | `tuple[int, int]` | 无默认；通常为构造必填 |
| `order_cost` | `tuple[float, float]` | 无默认；通常为构造必填 |
| `holding_cost` | `tuple[float, float]` | 无默认；通常为构造必填 |
| `lost_sales_cost` | `tuple[float, float]` | 无默认；通常为构造必填 |
| `terminal_inventory_cost` | `tuple[float, float]` | `(0.0, 0.0)` |

### or_discovery.optimization.inventory.TwoProductInventory

[源码](../src/or_discovery/optimization/inventory.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `parameters` | `InventoryParameters` | 无默认；通常为构造必填 |
| `demand` | `tuple[FiniteDemand, FiniteDemand]` | 无默认；通常为构造必填 |

### or_discovery.proof_execution.config.ExecutionSettings

[源码](../src/or_discovery/proof_execution/config.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `max_proof_bytes` | `int` | `65536` |
| `max_package_bytes` | `int` | `2 * 1024 * 1024` |
| `verification_timeout` | `float` | `30.0` |
| `max_wait_seconds` | `float` | `30.0` |
| `poll_interval` | `float` | `0.1` |

### or_discovery.records.ResearchRecord

[源码](../src/or_discovery/records.py)

| 字段 | Python 类型 | 源码默认表达式 |
| --- | --- | --- |
| `project` | `ResearchProject` | 无默认；通常为构造必填 |
| `dataset_id` | `str` | 无默认；通常为构造必填 |
| `question` | `str` | 无默认；通常为构造必填 |
| `analysis` | `dict[str, Any]` | 无默认；通常为构造必填 |
| `messages` | `list[ChatMessage]` | 无默认；通常为构造必填 |
| `response` | `LLMResponse` | 无默认；通常为构造必填 |
| `started_at` | `datetime` | 无默认；通常为构造必填 |
| `completed_at` | `datetime` | 无默认；通常为构造必填 |
| `steps` | `list[dict[str, str]]` | 无默认；通常为构造必填 |
| `id` | `str` | `field(default_factory=lambda: str(uuid4()))` |

### 核心闭合字段集

下列名称均从当前源码常量直接读取；具体字段类型、不变量和嵌套契约由链接的校验器执行。

#### or_discovery.conjectures.validation.ENVELOPE_KEYS

[校验源码](../src/or_discovery/conjectures/validation.py)

```text
content_sha256, created_at, payload, project_id, record_id, record_type, schema_version
```

#### or_discovery.conjectures.validation.BUNDLE_KEYS

[校验源码](../src/or_discovery/conjectures/validation.py)

```text
assumption_records, bundle_id, collection_purpose, collection_request_hash, collector_source_hash, collector_version, completeness, confirmed_material_refs, counterexample_refs, evidence_level, experiment_refs, formal_verification, freshness, knowledge_graph_refs, model_hashes, omissions, parameter_domain, parent_bundle_ref, project_manifest, property_report_refs, refs, research_question, selection_policy, source_manifest
```

#### or_discovery.conjectures.patterns.PATTERN_KEYS

[校验源码](../src/or_discovery/conjectures/patterns.py)

```text
bundle_ref, contradicting_report_refs, counterexample_refs, coverage, detector_configuration, evidence_level, evidence_status, formal_ast, formal_verification, inconclusive_report_refs, limitations, mathematical_expression, miner_source_hash, miner_version, model_scope, parameter_domain, pattern_fingerprint, pattern_id, property_type, supporting_report_refs
```

#### or_discovery.conjectures.patterns.COVERAGE_KEYS

[校验源码](../src/or_discovery/conjectures/patterns.py)

```text
checked_stencil_count, coverage_ref_ids, decision_stencil_count, deduplication_key, missing_stencil_count, participating_state_count, terminal_stencil_count, tested_periods
```

#### or_discovery.conjectures.counterexample_search.models.SPEC_KEYS

[校验源码](../src/or_discovery/conjectures/counterexample_search/models.py)

```text
approved_source_roots, authorization, bundle_ref, candidate_id, extension_acknowledged, max_evaluations, max_solver_runs, numerical_tolerance, parameter_domains, pattern_ref, period_scope, project_id, random_seed, schema_version, search_mode, stop_on_first_witness, timeout_seconds, variable_domains
```

#### or_discovery.conjectures.counterexample_search.models.COMMON

[校验源码](../src/or_discovery/conjectures/counterexample_search/models.py)

```text
bundle_ref, candidate_ref, created_at, model_hash, pattern_ref, payload, project_id, record_id, record_type, result_hash, schema_version, search_domain_hash, search_spec_hash, search_status, source_hashes
```

#### or_discovery.proof_preparation.models.OBLIGATION_KEYS

[校验源码](../src/or_discovery/proof_preparation/models.py)

```text
assumptions, authorization, candidate_content_hash, candidate_ref, conclusion, content_hash, created_at, definition_bindings, evidence_refs, fixture_only, formal_ast, function_bindings, model_scope, numerical_limitations, obligation_id, observation_taint, parameter_domain, project_id, quantifiers, record_type, schema_version, semantic_fidelity, theorem_dependencies, type_map, unresolved_obligations, variables
```

#### or_discovery.proof_preparation.models.ATTESTATION_KEYS

[校验源码](../src/or_discovery/proof_preparation/models.py)

```text
assumptions_hash, attestation_id, axiom_dependencies, candidate_content_hash, candidate_ref, content_hash, dependency_commits, dependency_source_hashes, environment_fingerprint, kernel_checked, lake_manifest_hash, lake_version, lean_source_hash, lean_toolchain_hash, lean_version, project_id, proof_obligation_hash, proof_package_hash, proof_source_hash, record_type, schema_version, sorry_ax_present, theorem_name, theorem_type_hash, theorem_type_hash_kind, toolchain_binary_hashes, verification_command, verification_driver_hash, verification_exit_code, verification_log_hash, verification_policy_version, verification_result, verification_scope, verified_at
```

#### or_discovery.proof_execution.transport.REQUEST_KEYS

[校验源码](../src/or_discovery/proof_execution/transport.py)

```text
backend, backend_profile, candidate_content_hash, candidate_ref, content_hash, created_at, file_hashes, fixture_only, job_id, package_path, project_id, proof_obligation_hash, proof_package_hash, record_type, schema_version
```

#### or_discovery.proof_execution.transport.RESPONSE_KEYS

[校验源码](../src/or_discovery/proof_execution/transport.py)

```text
content_hash, created_at, fixture_only, formal_verification, job_id, kernel_checked, proof_file, proof_origin, proof_package_hash, proof_sha256, record_type, request_hash, schema_version
```

#### conjectures/generation_models.py / ModelScope

[校验源码](../src/or_discovery/conjectures/generation_models.py)

```text
assumption_ids, configuration_refs, definition_ref_ids, model_hashes, model_id, model_versions, precision, scope_kind, scope_status, semantic_bindings
```

#### conjectures/generation_models.py / ConjectureCandidate

[校验源码](../src/or_discovery/conjectures/generation_models.py)

```text
as_of_event_seq, assumption_bindings, assumptions, bundle_ref, candidate_content_hash, conclusion, conjecture_id, contradicting_evidence, evidence_level, formal_ast, formal_verification, generation_run_id, mathematical_statement, model_scope, natural_language, open_questions, origin, parameter_domain, parent_version, pattern_refs, quantifiers, related_theorems, renderer_version, status, supporting_evidence, title, uncertainties, variables, version
```

#### conjectures/generation_models.py / MathematicalAssumption

[校验源码](../src/or_discovery/conjectures/generation_models.py)

```text
assumption_content_hash, assumption_id, category, confirmation_record_ref, confirmation_status, formal_ast, introduced_by, limitations, model_scope_hash, source_claim_locator, source_ref_ids, statement
```

#### conjectures/generation_models.py / GenerationRun

[校验源码](../src/or_discovery/conjectures/generation_models.py)

```text
adapter_source_hash, assumption_refs, attempt, bundle_ref, candidate_versions, character_budget, completed_at, error, formal_verification, generation_run_id, input_artifact, input_candidate, input_summary, model_requested, model_returned, omitted_ref_ids, output_artifact, output_summary, parent_run_ref, pattern_refs, previous_run_event_ref, prompt_template_sha256, prompt_version, provider, rendered_ref_ids, request_payload_sha256, research_question_hash, run_event_seq, started_at, status, usage
```

#### conjectures/review_models.py / CriticReport

[校验源码](../src/or_discovery/conjectures/review_models.py)

```text
advisory_generation_run_ref, bundle_ref, candidate, checks, counterexample_result_ref, critic_report_id, critic_source_hash, critic_version, evidence_level, findings, formal_verification, method, recommendation, verdict
```

#### conjectures/review_models.py / HumanReviewRecord

[校验源码](../src/or_discovery/conjectures/review_models.py)

```text
acknowledgement, bundle_ref, candidate, comments, counterexample_result_ref, critic_report_ref, decision, human_review_id, policy_version, requested_changes, requested_state_change, reviewed_at, reviewer, scope
```

#### conjectures/refinement/models.py / RefinementRecord

[校验源码](../src/or_discovery/conjectures/refinement/models.py)

```text
author, changes, conjecture_id, generation_run_id, new_bundle_ref, new_evidence_ref_ids, new_status, new_version, original_bundle_ref, original_version, reason, refinement_id, retained_conflict_ref_ids, trigger, triggering_record_refs
```

