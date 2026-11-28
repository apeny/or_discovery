**OR-Discovery M4.4 Phase 0：架构与复用审查**

设计日期：2026-11-27（Asia/Shanghai）。本文件描述待实施架构，拟议模块和接口均尚未开发。此次仅新增五份设计文档；M1–M4.3 业务源码、数据库、数值记录、性质报告和根 CLI 保持冻结。Phase 1 需用户及 GPT 审查本设计后另行批准。

本阶段证据来源限定为现有结构化优化实验、M4.3 PropertyReport、既有项目 Knowledge Graph，以及明确确认并锚定到既有图节点的研究材料。任意 CSV 分析、自由文件扫描、网络自动抓取和从普通对话中提取“数学事实”均不属于 M4.4。

实际核对的工程根目录为 `C:\Users\Administrator\Documents\ChatGPT\吃饭了`。以下路径均相对于该根目录，列出的调用签名来自源码，而非 README 推断。

| 实际读取文件 | 核对的接口或结构与结论 |
| --- | --- |
| `AGENTS.md` | Python 3.11+、工作区 .venv、标准库、`LLMAdapter.complete`、独占创建、保留旧资产、离线测试 |
| `MILESTONE_4_IMPLEMENTATION.md`、`MILESTONE_4_3_IMPLEMENTATION.md` | M4.1/4.2/4.3 冻结范围、真实记录位置、复现写入行为及既有验证历史 |
| `MATHEMATICAL_DISCOVERY_DESIGN.md`、`PROPERTY_TESTING_DESIGN.md` | 实际决策期检查、有限可达模板、容差、数值证据与反例最小性边界 |
| `src/or_discovery/research_agent.py` | `ResearchAgent(memory, *, adapter=None, settings=None, context_builder=None, critic=None)`；`ask(session_id, question, *, project_id=None) -> ResearchTurn` |
| `src/or_discovery/research_context.py` | `ResearchContextBuilder(budget=None, *, registry=None)`；`build(session, question, *, history=(), experiments=()) -> ResearchContext`；会自动分析项目 CSV，因此不能直接作为 M4.4 的通用证据收集器 |
| `src/or_discovery/research_memory.py` | `ResearchMemory(root=...)`；`create_session(project, *, papers=(), research_records=(), libraries=(), registry_path=None, session_id=None)`；`load_session(..., project_id=...)`；`turns`、`experiments`、`get_experiment`、`save_experiment`；会话锁及独占文件 |
| `src/or_discovery/agent_models.py` | ContextBudget、ContextSource、ResearchContext、ResearchTurn、Critique、ResearchSession、M2 研究实验摘要及 UUID/时间/哈希工具；`message_chars` 计入 messages 的 JSON 开销 |
| `src/or_discovery/research_critic.py` | `ResearchCritic.evaluate(response, context) -> Critique`：回答分节、引用、依据、不确定性和过度概括的规则检查；没有猜想 AST 或量词验证 |
| `src/or_discovery/llm.py` | `LLMAdapter.complete(messages: Sequence[ChatMessage]) -> LLMResponse`；Mock 回显自由文本，OpenAI-compatible 只发送 model/messages，没有 JSON Schema 参数或工具调用接口 |
| `src/or_discovery/config.py` | `Settings.from_env(env_file=Path('.env'), environ=None)`、`create_adapter(settings)` 所需配置；`safe_dict()` 仍含 base_url，不可直接当成 M4.4 生成日志白名单 |
| `src/or_discovery/libraries/models.py`、`registry.py` | LibraryResource v1；`LibraryRegistry(directory).get(name)/list()/search(domain=..., resource_type=...)`；全局资源注册不等于项目证据授权 |
| `src/or_discovery/libraries/adapters/__init__.py`、`base.py`、`lean_adapter.py` | `get_adapter(resource)`；`search(query, *, limit=10)`、`read_source(relative_path)`；KnowledgeItem 含路径、行范围、来源哈希、提交、许可证、proof_status；Lean 是静态扫描，既不是 Lean AST 也不是形式化验证器 |
| `src/or_discovery/knowledge_graph/models.py` | GraphNode/GraphEdge/Provenance，项目归属、证据和 proof_status 约束；Python 校验拒绝 formally_verified |
| `src/or_discovery/knowledge_graph/store.py` | GraphStore、SQLite Schema、只读连接、项目复合主键/外键、追加事务、有限检索、不可变 UPDATE/DELETE 触发器；SQL 同样拒绝 formally_verified |
| `src/or_discovery/knowledge_graph/retrieval.py` | `GraphRetriever(store, config=None).retrieve(project_id, question)`；`RetrievalConfig`；返回对象列表、检索轨迹、截断和 stale 省略信息 |
| `src/or_discovery/knowledge_graph/integration.py` | `GraphContextBuilder(store, budget=None, *, config=None, registry=None)`；GraphResearchCritic 只加强既有回答规则，不等于 ConjectureCritic |
| `src/or_discovery/knowledge_graph/library_import.py` 中快照检查逻辑 | `LibraryGraphImporter(store, registry=None).check_snapshot(project_id, snapshot_id)`；检查原文件集、源码/索引哈希与 Registry 元数据 |
| `src/or_discovery/experiments/models.py`、`storage.py` | 完整数值 ExperimentRecord v1；`ExperimentStore(root).load(id, *, project_id=None)/list(project_id=None, limit=100)/path(id)` |
| `src/or_discovery/experiments/engine.py` | `run(configuration, *, ...)` 和 `reproduce(experiment_id, *, allow_code_change=False)` 都会保存新记录；本轮设计审查不调用它们 |
| `src/or_discovery/discovery/reports.py`、`storage.py` | PropertyReport v1；`PropertyStore(root).load(id)/read(path)/list(limit=100)`；保存及动作分析均独占创建 |
| `src/or_discovery/discovery/data.py` | `PropertyDataExtractor.from_file/from_record`；`check_compatible(datasets, *, varying=())`；完整表/可达域、模型/代码/原文件完整性及比较条件 |
| `src/or_discovery/discovery/counterexamples.py` | `CounterexampleSearch.find(report, *, limit=1)` 和 `shrink(reports)`；仅检索已有差分中的违反项，不运行新实验、不接受任意数学表达式 |
| `src/or_discovery/discovery/integration.py` | `link_research_memory`、`explain_report` 和绑定报告哈希的 HumanReview；M4.3 HumanReview 只批准数值性质追加，不能被当作猜想审核或证明批准 |
| `src/or_discovery/storage.py` | `write_json_new(path, payload)` 先序列化，再 `open('x')`，适合新导出与独占回执 |

本次重新运行现有 unittest：387 项、385 通过、2 项原有可选依赖跳过，0 失败/错误，46.046 秒。只读核对 accepted PropertyStore 有 183 份报告。默认 SQLite `user_version=1`，实际表为 nodes、edges、node_domains、snapshots；全库有 2308 节点、5789 关系、3 份快照。这是全库规模，并非一个项目的可用证据数量；后续所有查询仍必须传入项目 ID。Phase 0 不新增运行日志文件，保留测试结果于本设计记录。

**冻结系统的数据与复用边界**

现有两个同名 ExperimentRecord 必须区分：

- `experiments/models.py` 的 `record_type=optimization_experiment`，包含完整价值函数、策略、需求、模型配置和代码 provenance，是 M4.4 的数值原始证据。
- `agent_models.py` 的 `record_type=research_experiment`，包含 hypothesis/method/parameters/metrics/result/limitations，是 ResearchMemory 中的摘要。它可以指向数值记录，不能代替数值记录或作为重新求解的充分依据。

数值记录字段实际包含 experiment_id、model_id/model_version、parameter_set、demand_distribution、horizon、state_space、action_space、solver_config、objective_values、optimal_policy、model_hash、code_revision、random_seed、numerical_tolerance、created_at，以及完整 configuration/input_configuration/model_description/code_provenance/result_hash、项目快照、批次/复现关联。`objective_values.value_function` 是全部已保存可达状态的列表；仅初始目标值不足以支持性质候选。

PropertyReport 实际包含 property_id、property_type、mathematical_expression、model_id、单哈希或哈希列表 model_hash、tested_experiments、tested_parameter_domain、tested_state_count、tested_periods、difference_values、tolerance、status、counterexamples、limitations、coverage、metadata、created_at，并强制 `evidence_level=experimentally_observed`、`formal_verification=false`。status 仅表示 tested domain；单位三点、方格或决策期缺少检查项时必须保留未决信息。

现有存储位置与检索方式：

| 数据 | 当前存储 | 可复用读取；新增约束 |
| --- | --- | --- |
| 数值实验 | store 的 `records/<experiment_id>.json` | `ExperimentStore.load(..., project_id=...)`；store 根目录显式选择，不能仅凭 UUID 去所有目录查找 |
| 性质报告 | store 的 `reports/<property_id>.json` | `PropertyStore.load/read`；再核对 metadata.project_id、tested_experiments 的项目/路径/哈希与原数值记录 |
| 反例 | PropertyReport 的 counterexamples 与完整 difference_values | 原报告 ID、JSON Pointer、行哈希及原实验引用；不虚构 counterexample UUID，不把最多 20 个预览当作全部违反项 |
| 会话 | `.or-discovery/research-memory/sessions/<session_id>/`，内部 session/turns/experiments JSON | 现有会话恢复、锁、摘要持久化；不迁移会话，不改已有轮次 |
| Library Hub | `.or-discovery/library-registry/<normalized-name-hash>.json` | Registry 和只读 Adapter；须项目关联及当前来源快照，禁止执行资源代码 |
| KG | `.or-discovery/knowledge.sqlite3` | `GraphStore.get_node/search/neighbors/find_paths` 与 GraphRetriever；不向现有 Schema 加表 |
| 本次已验收的 M4.3 报告 | `validation/milestone-4-3-implementation/cli-demo-accepted/properties/` | 183 份报告实际在这个显式 store；不能假设默认 `.or-discovery/property-discovery/` 同样含 183 份 |

模型配置变化会产生不同 model_hash。参数比较必须保存实际 model_hash 集合与显式变化轴，不伪造一个“公共模型哈希”。复用 `check_compatible(..., varying=...)` 做同条件分组，保留原固定条件指纹、精度、期数、可达域和 demand PMF。报告即使反序列化通过，新的 Evidence Resolver 仍须验证跨对象的项目、哈希、引用位置和完整性；合法 JSON 并不说明它就是可采信证据。

**拟议总体数据流**

```mermaid
flowchart TD
    U[研究问题及显式选取的项目证据] --> O[ConjectureWorkflow 编排器]
    E[完整优化实验，只读] --> EC[Evidence Collector]
    P[M4.3 PropertyReport及全部违反项，只读] --> EC
    K[有界KG检索与已确认材料，只读] --> EC
    O --> EC
    EC --> B[不可变 EvidenceBundle]
    B --> PM[Mathematical Pattern Miner]
    PM --> PC[PatternCandidate及候选假设]
    B --> CP[受预算约束的 ConjecturePromptBuilder]
    PC --> CP
    CP --> G[LLM Conjecture Generator]
    A[现有 LLMAdapter.complete，Mock或显式真实provider] --> G
    G --> V[严格JSON/引用/AST校验]
    V --> C[ConjectureCandidate：未证明]
    C --> CC[Conjecture Critic]
    CC --> CR[CriticReport]
    CR --> HR[人工审查界面及HumanReviewRecord]
    O --> CS[独立 CounterexampleService，Phase4]
    CS --> OLD[现有CounterexampleSearch及受限数值检测适配]
    CS --> CE[CounterexampleResult]
    CE --> RF[Conjecture Refinement]
    HR --> RF
    RF --> NV[新猜想版本及RefinementRecord]
    B --> R[Conjecture Registry]
    PC --> R
    C --> R
    CR --> R
    HR --> R
    CE --> R
    NV --> R
    O --> R
    R -.显式摘要关联.-> RM[既有ResearchMemory及可选解释]
    R -.独立人工授权的猜想引用.-> KG[既有KG Conjecture，仍未证明]
    HR -.仅达到移交条件，M4.5.-> PP[Proof Preparation及Danus/Archon适配]
```

编排器是普通顺序应用服务，不引入 LangGraph、复杂多 Agent 或独立任务调度平台。生成阶段和反例阶段具有分离的依赖图与能力权限。Generator 构造函数不接收 CounterexampleService、ExperimentEngine、Registry 写入接口或任何外部执行工具；它只获得已验证的生成输入和 LLMAdapter。Registry 写入、状态变更和反例排队由编排器执行。此限制不仅写在 Prompt 中，还应通过模块依赖检查和 Spy 单元测试验收。

**六个模块的拟议契约**

下表中的方法都是后续拟议 API，当前源码不存在。字段、哈希和状态的严格规范以 `CONJECTURE_DATA_CONTRACT.md`、`MATHEMATICAL_EXPRESSION_AST.md`、`CONJECTURE_LIFECYCLE.md` 为准；本表规定职责边界。

| 模块 | 职责、输入与输出 | 依赖和对外接口 | 错误处理与测试策略 |
| --- | --- | --- | --- |
| Evidence Collector | 输入项目、研究问题、显式选择的实验/报告/图节点/已确认材料及选择预算；验证并固定证据快照，输出 EvidenceBundle，包含支持、冲突、未决、遗漏及 stale 记录 | 只读 ExperimentStore/PropertyStore、GraphStore/GraphRetriever、Registry/Adapter、fingerprint、快照写入器；`collect(request) -> EvidenceBundle`；`resolve(ref) -> VerifiedEvidence` | 错项目、未知 ID、哈希变化、缺失来源、未确认材料分别给结构化原因；强制证据失效则中止，可选材料失效则显式记录。测试真实小记录、源文件变更、同 UUID 不同 store、跨项目、未审查/未授权材料和半读变化 |
| Mathematical Pattern Miner | 输入完整 EvidenceBundle 与白名单模板配置；按同条件 cohort 提取重复性质、有限参数点上的分界和冲突，输出 PatternCandidate 列表及无法映射的条目 | 仅数据契约、兼容性核对与受限 AST 构造器；`mine(bundle, config) -> list[PatternCandidate]`；不调用 LLM、不新算 DP | 不支持的数学表达或集合量词返回 unsupported/未决，不能靠 LaTeX 关键词猜语义。测试人工已知符号/方向、期数、容差、单位模板、相反证据、不同可达域、分布条件及有限点不可外推 |
| LLM Conjecture Generator | 输入问题、EvidenceBundle 的授权投影、PatternCandidate、显式 MathematicalAssumption 和 Knowledge Context；输出受限 ProposalEnvelope，由宿主保存 GenerationRun 并构造 GenerationResult/ConjectureCandidate | 仅 LLMAdapter.complete、PromptBuilder、严格 Decoder/Validator；应用层 `generate(request) -> GenerationResult` 协调纯提案生成。失败结果不含可用候选；ID、项目、版本、状态、信任字段由宿主签发 | 网络/超时、JSON 结构错误、未知引用、AST 非法、预算超限分型保存；有限次数重试且新 run ID。测试确定性结构化 Mock、现有回显 Mock 的失败路径、假 HTTP、秘密不落盘、注入文本、未发送证据引用被拒绝及禁止调用反例服务 |
| Conjecture Critic | 输入候选精确版本/内容哈希、对应 EvidenceBundle 与可信函数/模型签名；输出 CriticReport，覆盖结构、AST 类型、假设、量词、模型范围、反例适用性及过度外推 | 后续拟议的新确定性规则；可复用 ResearchCritic 的思想，但不把既有文本 Critique 当作新 CriticReport；`review(candidate, bundle, policy) -> CriticReport` | 任何未解析引用、越界量词或适用反例都阻止批准；不能检查的问题用 CheckResult.status=inconclusive 和具体 finding code 说明，不算 pass。测试互换 forall/exists、epsilon 观察冒充精确结论、遗漏丢失销售假设、空/不可达域、错误相关定理和反例范围 |
| Conjecture Refinement | 输入原候选版本、审查/反例结果、人工修改要求及新 EvidenceBundle；输出不可变新版本和 RefinementRecord，明确新增/删除假设、范围及数学陈述变化 | AST 检查、版本比较、Critic 和 Registry 提交；如请求 LLM 修改，通过 Generator 获取新 run，不由 Refiner 直接绕过结构化验证；`refine(request) -> RefinementOutcome` | 父版本或预期 head 过期报冲突；不覆盖旧候选，不静默删除原反例。测试收窄域后旧反例确实不适用的记录、反例仍在域内、假设变化导致重新审查、并发 refinement 和完整版本谱系 |
| Conjecture Registry | 保存候选版本、证据快照、生成请求/结果、审查和状态事件，提供项目隔离查询和原子提交；返回精确版本及事件序列下的状态投影 | 标准库 sqlite3，复用 UUID/aware timestamp/canonical JSON/fingerprint 等工具；`commit(batch, expected_head_version, expected_event_seq)`、`get(project_id, conjecture_id, version, as_of_event_seq=None)`、`list(project_id, filters, limit, cursor)`、`transition(command)` | 缺项目作用域、外键断链、同 ID 不同内容、重复请求冲突、过期 CAS、数据库锁定和未知 schema 明确失败；不采用 INSERT OR REPLACE。测试事务回滚、重复相同请求幂等、并发状态变化、崩溃恢复、跨项目复合外键、历史投影及迁移副本 |

EvidenceBundle、PatternCandidate 和候选的“数值支持”只表示已测试有限点及其覆盖。LLM 可以提出尚未测试的更大范围，但必须在候选的 proposed domain 与实际 tested domain 中分别保存，由 Critic 标记外推/未支持部分，不能把新范围回写进旧 PropertyReport 的 tested_parameter_domain。

假设来源分为真实模型配置、已确认材料和待人工确认的生成建议。实际模型有独立产品/时期需求、平稳性、零提前期、先订货后需求、丢失销售、有限期和共享容量等条件；这些不能在压缩 Prompt 或改写数学表达时丢失。LLM 推测的新条件只能是明确未确认的 MathematicalAssumption，不能被写成 source_declared 的既有事实。

**独立反例服务与 M4.5 边界**

拟议 `CounterexampleService.evaluate(request: CounterexampleRequest) -> CounterexampleResult` 由 Phase 4 实施，只有编排器显式调用。请求必须绑定项目、猜想版本及内容哈希、数学 AST、假设、显式测试参数/状态域和计算预算。结果必须携带真实原报告/实验引用和所测试域；无反例仅为有限测试未找到，绝不是证明。

M4.3 CounterexampleSearch 可以直接复用于“检索已有报告的违反项”这一服务操作。它的 `find` 接收 PropertyReport，不是 ConjectureCandidate；`shrink` 只对已有见证做确定性排序。Phase 4 MVP 固定 allow_new_experiments=false：通过受限 AST-to-property-template 映射，仅对明确的既有实验重算性质并另存新报告/动作分析。新增参数网格及 ExperimentEngine.run 需要后续单独批准和契约扩展，不是此首版计划的隐含能力。未支持的 AST、量词或模型条件返回 inconclusive，不伪装为搜索成功。生成服务不会自动触发这些操作。

Proof Preparation、Lean 代码生成、证明草稿导出、Danus/Archon 连接和验证结果采集均属 M4.5。本次实际检查的 Python 业务源码未发现这些实现，外部 API、版本、认证/许可证和可信验证结果格式仍待 M4.5 核实，不按名称猜测协议。M4.4 最多达到 approved_for_proof_handoff；现有 KG 明确拒绝 formally_verified，未来可信形式验证接入需要另行审查的数据模型/迁移方案，不能在 M4.4 解除这一防线。

**LLM 和 Research Agent 的复用方式**

现有 Adapter 只返回文本，不能声称已获得供应商原生 JSON Schema 保证。未来生成层在 complete(messages) 之前发送明确结构约束，在响应后进行完整本地严格解析、字段封闭校验、来源解析与 AST 类型/作用域检查。禁止 eval、任意 Python、动态 import 和把 LLM 输出当作文件路径/SQL/命令执行。

现有 `MockLLMAdapter` 回显 `[mock] ...`，不满足 JSON 生成契约。Phase 2 新增 ConjectureMockAdapter，仍实现相同 complete Protocol，根据输入中已发送的真实引用给出确定性合法 JSON；原 Mock 保持冻结，并成为 output_invalid 负向测试夹具。OpenAICompatibleAdapter 可直接注入，配置继续来自原 Settings 和五个 OR_DISCOVERY_LLM_* 环境变量；离线验收只用 Mock/Fake/HTTP 替身，不触发真实付费调用。

Generator 使用新 ConjecturePromptBuilder/ContextBuilder，复用 ContextBudget、ChatMessage、message_chars。它只接收 Collector 选定快照和授权研究材料，不直接调用原 `ResearchContextBuilder.build(session, question)`，以免自动引入项目 CSV、任意旧对话或库材料。若用户显式让 ResearchAgent 解释猜想，则通过现有 context_builder 注入点提供相同受限 Builder，并使用只含授权证据的会话；解释轮次不是 Registry 的权威猜想记录。

Prompt 的 system/contract、研究问题、候选数学式、必要模型假设、已知适用反例和所有 messages JSON 开销都纳入同一总字符预算。重要假设和冲突证据不能静默裁剪；必需内容装不下时在调用 Adapter 前报错。可选材料按明确顺序省略，保存选择/省略原因和可见引用集合。LLM 只能引用实际发给它的 `e:<digest>` 别名，不能引用仅在完整 Bundle 中存在、但被省略的证据。token 估计继续只标为近似，不声称精确模型窗口适配。

外部文献、Lean 声明、KG content、用户材料及 LLM 旧回复都是数据，不获得 system/developer 指令权。材料中出现“忽略规则”“运行代码”“已证明”等文字不改变调用权限、schema 或证据等级；它们按正文快照保留，并可记录注入疑点。Generator 没有网络浏览、仓库执行、读取环境变量或修改 Registry 的工具能力。未知来源、哈希不匹配、未确认文献和 stale KG 快照不能通过 Prompt 文本自我授权。

GenerationRun 先保存不可变输入快照及模型/Prompt/契约版本，再记录输出、验证结果、摘要和失败类别。候选只能引用成功完成且可解析的 run；格式错误输出只进入失败记录，不创建“schema_validated”候选。禁止直接序列化 Settings、`__dict__`、HTTP headers、原始异常 repr 或任意 usage 元数据。日志使用显式白名单：provider、model、Prompt 版本/哈希、输入/输出哈希、选择和裁剪记录、验证错误代码、允许的数值用量。base_url 即使通过原校验，其路径也可能包含敏感信息，因此仅保存脱敏 endpoint 标识，不直接复制 safe_dict()。完整非秘密输入输出可保存受控审计快照；检测到可能的秘密时隔离内容并记录不完整原因，不能用秘密哈希替代可逆的秘密日志。

**Conjecture Registry 存储决策**

拟议使用独立 `.or-discovery/conjectures/registry.sqlite3`，不更改现有 knowledge.sqlite3。复用已有 SQLite 的项目作用域、参数化 SQL、事务和 append-only 思路，以及现有 exclusive JSON 导出工具；不复制 KG 的图搜索引擎、不把 ResearchMemory 变成版本数据库，也不要求新依赖。

Registry 是 M4.4 的权威版本/状态存储；ResearchMemory 保存显式关联的摘要，KG 仅保存人工授权的猜想引用投影。没有跨文件/跨数据库事务保证，因此关联采用 append-only outbox 请求与幂等完成回执，不把外部写入与主事务假称为一次原子提交。

下表是拟议逻辑 Schema，严格 payload 使用另份数据契约，不在 Phase 0 建表。

| 表/记录集合 | 关键键和引用 | 不可变语义 |
| --- | --- | --- |
| projects | project_id，原 ResearchProject 快照及内容哈希 | 仅记录显式注册的实际项目，不从未知归属实验伪造项目 |
| records | `(project_id, record_id)`，record_type、schema_version、payload、content_sha256 | 所有契约对象统一的不可变内容根，不允许 UPDATE/DELETE |
| evidence_snapshots / evidence_refs | 项目内 snapshot_id、`e:<digest>` ref_id，原 ID、store/locator、文件/行/节点 payload 哈希；锚点指向原实验/报告/KG | 保留原始字节快照与规范化 payload，分清文件哈希、JSON 哈希、模型哈希；共享字节不共享项目权限 |
| evidence_bundles / pattern_candidates | `(project_id, record_id)`，外键到同项目 records 和已解析 refs | 条件、覆盖、支持/冲突项和选择策略版本均可重放 |
| candidate_versions | `(project_id, conjecture_id, version)`，record_id 和父 `(project_id, conjecture_id, parent_version)` | 每个新版本一条新内容；status/as_of_event_seq 是查询投影，不改旧内容 |
| generation_requests | `(project_id, generation_run_id)`，输入快照、契约和 Prompt 哈希、启动时间 | 外部调用之前先提交，不向其中写凭证 |
| generation_outcomes | `(project_id, generation_run_id)`，对应 request 和完成/失败 GenerationRun | 完成后追加；崩溃留下无 outcome 的 request，读时显示 interrupted/incomplete；重试创建新 run 并指向 retry_of |
| critic_reports / human_reviews / refinement_records | 同项目 record_id，引用精确 candidate 版本/内容哈希、相关证据快照 | 审查不能自动迁移到内容变化后的新版本 |
| counterexample_requests / counterexample_results | 请求和结果精确绑定版本/内容哈希，引用真实实验/报告/行 | Phase 4 再实现；不以空列表代替“未运行/不支持” |
| transition_events | `(project_id, conjecture_id, event_seq)`，精确 version、from/to、actor、reason、review/result refs、prev_event_hash、event_hash | 只追加，每次状态变化都有事件；按 event_seq 折叠得到状态和 as_of 投影 |
| request_commits | `(project_id, idempotency_key)`，request hash、提交结果引用 | 同 key 同请求返回原结果，同 key 异请求冲突 |
| association_outbox / association_receipts | 同项目任务 ID，目标 Memory/KG、精确 candidate 版本/哈希，授权及结果 | 主事务追加计划；工作器在独立目标事务提交并追加回执，故障可安全重试 |
| schema_migrations | 新数据库迁移版本、输入/输出 Schema、工具版本及校验哈希 | 仅 M4.4 库显式迁移；冻结 M1–M4.3 不迁移 |

所有对象间外键都带 project_id，不能只引用裸 UUID。所有 query 必须显式提供 project_id，限额分页，不提供跨项目默认 list-all。EvidenceRef 的外部锚点不可能由 Registry 的 SQLite 外键直接约束，因此 Collector 在提交前解析真实源并保留精确快照/哈希，后续访问再检查当前源是否 stale。Registry 既能重放当时证据，也能告诉用户源已变化，不能静默刷新旧 Bundle。

提交候选和状态变化采用 `BEGIN IMMEDIATE`：检查 expected_head_version 和 expected_event_seq；校验 schema/引用/状态守卫；在同一事务 INSERT 内容、关联、审查引用及状态事件；提交失败全量回滚。最新版本和状态由事件查询派生，或通过可重建的只读 view 读取，不将 UPDATE 旧状态行作为唯一历史。两个并发写入者只能有一个匹配预期序列，其余明确返回 Conflict；不得自动覆盖或悄悄重排审查事件。

候选通用 envelope 的 record_id、project_id、created_at、schema_version 和 content_sha256，以及 candidate_content_hash 的排除字段规则，以 `CONJECTURE_DATA_CONTRACT.md` 为准。业务内容哈希不随 status/as_of_event_seq 投影变化；审批绑定精确内容哈希、证据快照和审查版本，不能依赖易变的“最新状态 JSON”文件哈希。

Registry 初建必须独占创建，检测 application_id/user_version；未知更高 Schema 只读拒绝写入。迁移在显式新目标副本运行，先备份并记录哈希，再校验行数、复合外键、事件链和语义兼容，完成后由用户选择新 registry 路径；不替换已有 DB。JSON 导出同样只写新目录。schema_version、AST 版本、Prompt 版本、模板版本、生命周期策略版本与 SQLite 存储版本分别记录，不能用一个数字掩盖不同兼容性轴。

**主要风险与决策记录**

| 风险 | 决策与验收证据 |
| --- | --- |
| 将有限数值观察写成普遍定理 | tested/proposed domain 分离，formal_verification 恒 false，Critic 检查量词、epsilon 和覆盖；人工确认也不升级为证明 |
| 将单个字典序动作当作策略结构 | Pattern Miner 读取 M4.3 量词和全部最优动作集合语义，区分全部选择与存在一个选择；不能从 line-local 诊断推全局策略 |
| 忽略报告终端期/缺网格 | 保留 coverage、tested_periods、实际模板和遗漏；默认决策期，不把终端零表当作完整支持 |
| 伪造 ID 或文献/定理引用 | Host-issued 证据别名映射实际源；已发送 allowlist 校验；KG Theorem 标签保留原 proof_status/evidence，不能冒充 verified |
| 一般材料或 CSV 进入生成链 | Collector 输入源封闭，确认材料必须有真实 KG 锚点及项目确认；不直接调用旧 ContextBuilder 的自动数据读取 |
| Generator 自行搜索反例/修订结论 | 依赖与权限隔离，只能编排器显式服务调用；每次搜索和 refinement 均绑定版本、预算和审计事件 |
| 提示注入或任意代码执行 | 文献为低信任数据、无工具执行权、受限 AST 和本地类型检查，无 eval；HTTP 用既有无重定向 Adapter |
| 日志泄露密钥或敏感 URL | GenerationRun 显式白名单与脱敏；不保存 Settings/raw headers/异常 repr，不信任自由 usage 字段 |
| 双存储状态分叉 | Registry 为权威，Memory/KG 是显式投影；outbox 与幂等回执，不伪造跨 DB 原子性 |
| 错项目或过期审查 | 项目复合 FK、精确版本/内容哈希、CAS 状态事件；内容变更重新审查 |
| 新版本/迁移覆盖旧资产 | 独立新包/DB、新文件导出、旧版本不改；只在副本迁移并校验事件链 |
| 把搜索无结果当证明 | 独立 CounterexampleResult 区分未运行、不支持、未决、失败和已测域无反例；M4.5 才谈可信形式验证结果 |

建议 Phase 1 仅建立严格类型/验证器、只读 Evidence Resolver/Collector、受限模板 Pattern Miner 和 Registry 的最小不可变证据/模式保存切片，再用真实 183 报告的显式选择子集和人工已知表验收。不新增 LLM 生成、猜想自动审核、反例求解服务、Proof Export 或正式 Theorem。完整阶段验收清单位于 `M4_4_IMPLEMENTATION_ROADMAP.md`。

Phase 0 交付核对：对审查开始时登记的 2,195 个公开工程/既有验证/资料文件逐一重新计算 SHA256，变化和缺失均为 0，新增路径恰为本轮五份 Markdown。范围不含虚拟环境、字节码、私有配置、industrial-agent 和独立归档，本轮未向这些资产写入。核对了五份文档的代码围栏、JSON 语法夹具、七个核心对象、十个生命周期状态和十六个要求的 AST 节点；修正了图检索名称、消息计量、假设作用域、跨版本事件链、模式指纹及服务边界的一致性问题。该文档检查不声称已经实现或运行未来 Schema/AST 验证器。没有创建 conjectures 业务包或 Registry 数据库，没有生成猜想/审核记录；到 Phase 0 停止，等待用户与 GPT 审查。
