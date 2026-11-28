**OR-Discovery M4.4 Phase 0：猜想生命周期与审查状态机**

本文件是待审查的实施设计，不是已经运行的 Registry、Critic 或 Generator。状态和数据对象遵循 `CONJECTURE_DATA_CONTRACT.md` 的严格契约；这里规定转换条件、权限、事务和失败处理。M1–M4.3 业务代码不变，M4.4 的任何状态均不表示数学命题已被证明。

实际阅读了 `src/or_discovery/research_memory.py`、`research_agent.py`、`llm.py`、`config.py`、`discovery/reports.py`、`discovery/counterexamples.py`、`discovery/integration.py`、`discovery/storage.py`、`experiments/engine.py` 和 `knowledge_graph/models.py`，并核对现有恢复、项目隔离、报告与人工审查测试。现有代码尚无本文件的猜想生命周期；M4.3 `HumanReview` 只批准 numerical_property_only 图关联，不能冒充新的 `HumanReviewRecord`。

生命周期表示处理进度，证据等级表示来源性质，形式化验证表示未来外部验证结果，这三条轴独立保存。`critic_reviewed`、`human_reviewed`、`counterexample_tested`、`approved_for_proof_handoff` 均不能设置 `formal_verification=true`。

| 状态 | 准确含义 | 不包含的承诺 |
| --- | --- | --- |
| `draft` | 应用创建的版本草稿；可为明确标记的人工未完成草稿，或合法 LLM 输出入库后的完整初始草稿 | 内容完整、引用可信或数学合法 |
| `generated` | 已保存的 GenerationRun 产生了通过输出结构检查和引用解析的完整提案 | AST 作用域正确、命题成立或获准使用 |
| `schema_validated` | 完整对象、AST 语义类型/作用域、变量与量词投影、引用闭包均通过确定性校验 | 已证明、已人工批准、无反例 |
| `critic_reviewed` | 对精确版本、证据快照完成了结构化 CriticReport | Critic 通过；该状态本身允许报告含 blocker |
| `human_reviewed` | 真实人工接受该版本继续做限定的反例检验，范围为 `review_for_testing` | 认可命题为真、授权 proof handoff |
| `queued_for_counterexample` | 控制器提交了有界、可追溯的独立服务请求 | 已实际执行或已覆盖整个猜想域 |
| `counterexample_tested` | 已完成一次可解释的反例服务结果，保存实际覆盖与限制 | 没有反例、穷尽了域、已证明 |
| `refined` | 该旧版本已由原子创建的新草稿版本接续；保留全部来源和旧审查 | 新版本更真、自动继承旧批准 |
| `rejected` | 该版本不能沿原版本继续进入接受流程；拒绝原因和证据保存 | 数学上已被正式证伪 |
| `approved_for_proof_handoff` | 新的人工审查允许将精确版本及其材料排队交给 M4.5 | 已创建证明、外部工具接受、已验证定理 |

```mermaid
stateDiagram-v2
    [*] --> draft: 应用独占创建版本及初始事件
    draft --> generated: LLM 完整提案与 GenerationRun 对齐
    draft --> schema_validated: 人工完整草稿确定性校验
    generated --> schema_validated: AST 与引用语义校验
    schema_validated --> critic_reviewed: 保存精确版本的 CriticReport
    critic_reviewed --> human_reviewed: 人工接受继续检验
    human_reviewed --> queued_for_counterexample: 控制器提交有界服务请求
    queued_for_counterexample --> counterexample_tested: 保存实际服务结果
    counterexample_tested --> queued_for_counterexample: 新的明确检验请求
    counterexample_tested --> approved_for_proof_handoff: 新的人工 proof_handoff 接受
    generated --> rejected: 校验失败且明确关闭
    critic_reviewed --> rejected: 阻断问题或人工拒绝
    human_reviewed --> rejected: 撤回或失效后关闭
    counterexample_tested --> rejected: 相关数值冲突或人工拒绝
    approved_for_proof_handoff --> rejected: 明确撤回交接许可
    draft --> refined: 原子产生新版本
    generated --> refined: 原子产生新版本
    schema_validated --> refined: 原子产生新版本
    critic_reviewed --> refined: 原子产生新版本
    human_reviewed --> refined: 原子产生新版本
    counterexample_tested --> refined: 原子产生新版本
```

图为主要路径，完整允许关系以下表为准；任何未列出的转换均拒绝。该图没有 `proved` 或 `formally_verified` 节点。

| 原状态 | 目标状态 | 必须同时满足的 guard | 原子保存的原因材料 |
| --- | --- | --- | --- |
| 无版本 | `draft` | 项目已存在，应用分配 ID，版本号未占用，输入来源允许；若为完整提案则结构检查已过 | 不可变版本内容、创建来源和初始 StateTransition |
| `draft` | `generated` | 来源为 LLM 或 LLM refinement，已有同项目 GenerationRun；完整提案通过 wire Schema 与引用白名单解析；内容不变 | GenerationRun 引用、生成理由、不确定性与转换事件 |
| `draft` | `schema_validated` | 来源为人工或非 LLM refinement；草稿已是完整不可变内容，全部确定性校验通过 | 校验结果和转换事件 |
| `generated` | `schema_validated` | AST 类型、作用域、定义域、变量/量词/结论投影正确；所有引用可解析，原文件/节点快照哈希匹配 | 版本与证据哈希、校验器版本、转换事件 |
| `schema_validated` | `critic_reviewed` | CriticReport 已保存且绑定该候选内容哈希和 EvidenceBundle；不论 verdict 通过或阻断均记录“已审查” | CriticReport 引用和转换事件 |
| `critic_reviewed` | `human_reviewed` | `HumanReviewRecord.scope=review_for_testing`、`decision=accept`；绑定候选内容、版本、bundle 和最新 CriticReport；无未解决 blocker | 人工记录和转换事件 |
| `human_reviewed` | `queued_for_counterexample` | 输入/人工审查仍有效；请求绑定精确版本；有限域、算法映射、预算和输出根明确；只由控制器提交 | CounterexampleRequest 和转换事件 |
| `queued_for_counterexample` | `counterexample_tested` | 可用结果已保存；结果与请求、版本、输入哈希一致；实际期数/状态/参数覆盖和失败限制完整 | CounterexampleResult 和转换事件 |
| `counterexample_tested` | `queued_for_counterexample` | 用户或审查工作流明确请求另一次有界检验；同一内容的旧结果保留，新请求不能复用旧 job ID | 新请求和转换事件 |
| `counterexample_tested` | `approved_for_proof_handoff` | 最新结果 outcome=none_on_tested_domain，完整完成已配置的有界请求，非零有效覆盖，无相关未解决反例；重新执行证据一致性 Critic；新的 `proof_handoff` 人工接受绑定最新材料 | 最新 CriticReport、CounterexampleResult、HumanReviewRecord 和转换事件 |
| `draft`、`generated`、`schema_validated`、`critic_reviewed`、`human_reviewed`、`queued_for_counterexample`、`counterexample_tested` | `rejected` | 明确关闭理由、发起者及相应校验/审查/结果；如果请求执行中，需取消或封存结果用途 | 拒绝依据、必要的取消记录和转换事件 |
| `draft`、`generated`、`schema_validated`、`critic_reviewed`、`human_reviewed`、`counterexample_tested` | `refined` | 同一事务创建新版本 draft 和完整 RefinementRecord；旧内容不改，新版本严格版本号递增 | 新旧版本引用、差异、原因、新证据及两个版本的审计事件 |
| `approved_for_proof_handoff` | `rejected` | 真实人工撤回，或新冲突/来源失效导致系统明确撤回；保留既有交接请求但标注许可已撤销 | 撤回记录、冲突材料和转换事件 |

`rejected` 与 `refined` 版本不能回到生成、检验或接受路径。被拒绝版本仍可作为新版本的 lineage：保存 RefinementRecord 并创建新 draft，旧版本保持 rejected。已获 handoff 许可的版本如需改写，先明确撤回为 rejected，再创建后继；不会悄悄将旧批准转给新命题。执行中的检验先取消或封存，不允许一边改写版本一边接受原 job 的结果。

**不可变版本与草稿。** Registry 的候选版本正文不可变。未完成人工 draft 中的 null 数学字段只能在后继版本补齐：创建 RefinementRecord、新 draft，旧 draft 变 refined。不能对同一个版本先保存空 AST，再覆盖成生成结果。LLM 调用期间仅保存 GenerationRun；只有结构合法且引用解析成功的完整返回，才在一次事务中建立完整 draft 并追加 generated 事件。若语义校验也同步成功，可以紧接着追加 schema_validated 事件；两个事件均保留。

输出不是 JSON、含未知字段、虚构证据 ID 或缺少必需字段时，只保存经过秘密脱敏的原始输出摘要/产物、错误码和 GenerationRun 的失败结果，不创建“看似合法”的候选版本。不能用填充 unknown 的方式伪造外部 ExperimentRecord、PropertyReport、KG 节点或 CounterexampleResult。

**输入证据与后续检验的区别。** EvidenceBundle 是生成时固定的输入快照。反例检验输出作为绑定精确候选版本的后续审计材料追加，不改写原 bundle。否则每次检验都迫使更换 bundle 和候选内容，形成无意义的重复审批循环。后续结果未改变命题内容时，可在同版本上再检验和复核；如结果要求改变假设、量词、定义域或结论，则新建 bundle/版本并重新走完整审查流程。

`ConjectureCandidate.status` 与 `as_of_event_seq` 是 Registry 重放事件后的只读投影，不是 LLM 可设置的字段。`candidate_content_hash` 绑定数学与版本内容，不受状态投影变化影响；返回对象的 `content_sha256` 则校验完整只读投影。任何内容修改必须创建新版本。对象字段和哈希的精确排除规则以 `CONJECTURE_DATA_CONTRACT.md` 为准。

新的实验和报告来源闭包通过 `EvidenceBundle.collection_purpose=counterexample_result` 的新快照保存，`parent_bundle_ref` 指向生成时 bundle 并保留全部原引用。CounterexampleResult 使用 `result_evidence_bundle_ref` 指向该扩展；bundle 不反向引用尚未完成的结果对象，避免哈希循环。候选的原始 bundle 引用不变；检验后 Critic 和人工审查绑定这一包含原始证据与新增检验来源的扩展快照。替换原生成输入来源、修改命题/假设/范围需新候选版本，单纯追加同内容命题的检验来源不自动产生新版本。

**人工审查权限。** 第一份接受记录只允许测试，不能预先批准一个尚不存在的检验结果。proof_handoff 审查必须在检验后另行发生，绑定候选版本和内容哈希、EvidenceBundle 哈希、最新 CriticReport 哈希及最终 CounterexampleResult 哈希。审查结果支持 accept、reject、request_changes；request_changes 仅提出修改，不制造接受状态，实际修改必须另建版本。

人工确认指“接受明确陈述的条件与处理范围”，不表示已证明这些数学假设。条件性猜想中的未证明假设必须继续作为证明义务列出；材料来源尚未确认、绑定符号不清或存在已知范围内数值冲突时不能用人工按钮绕过 blocker。真实同项目来源的一个相关反例不会因为被 LLM 改称“噪声”而消失。

本地审查记录是 `local_assertion`，记录实际审查者身份声明，不声称已经完成身份认证或密码学签名。本次 Phase 0 不生成任何人工批准记录；未来单元测试须将模拟审查者标成模拟，并限制在临时数据库。

**独立反例服务。** Generator 只输出结构化提案，没有 CounterexampleSearch 依赖、服务句柄或工具调用权限。Critic 读取 bundle 中既有反例；新的检验由控制器向独立服务提交 CounterexampleRequest，结果回到 Registry、Critic 和 Refinement。

实际 M4.3 `CounterexampleSearch.find(report, limit=1)` 只从该报告全部 `difference_values` 中挑选 violated 项；`shrink(reports)` 只在已检查违反项之间按有限排序选择见证。它不能接受任意 AST、自动计算新参数实例或证明没有反例。Phase 4 必须明确两种操作：

| 操作 | 实际能力与约束 |
| --- | --- |
| 已有报告反例查询 | 复用 find/shrink；记录原报告哈希、真实行定位、行哈希和是否匹配当前候选域，不生成新实验 ID |
| 新的有界数值检验 | 仅对受支持的库存性质模板，将 AST、量词、模型条件映射到冻结检测器；bounded_recompute 只使用明确选择的既有优化实验，可另存新 PropertyReport/动作分析，不创建新优化实验 |

Phase 4 首版固定 `allow_new_experiments=false`。生成新参数网格、求解新优化实验或搜索新的模型条件属于另行批准的扩展，不包含在本次 M4.4 首版服务能力中。

不支持的 AST、无法确定的策略量词或不完整模型条件返回未决/unsupported 信息及零覆盖，不能伪报 tested successfully。失败、超时、源码不匹配不能当作“未发现反例”。服务返回的无反例结论始终限定为实际检验域。

结果契约的枚举为 `numerical_conflict_found`、`none_on_tested_domain`、`inconclusive`、`failed`。不支持的表达使用 `inconclusive`，错误码为 `unsupported_ast`、实际覆盖为零，不额外制造一个成功状态。

可解释的未决完成结果可进入 counterexample_tested，但 handoff guard 会阻断所有 inconclusive、零有效覆盖、未完整完成请求、未解决冲突和 failed；只有 none_on_tested_domain 且完整完成已配置请求才可能进入人工 handoff 审查。纯运行失败只保存失败结果/尝试记录，候选保持 queued_for_counterexample，等待新的显式重试或拒绝；不以状态自循环伪造已检验。具体运行枚举见数据契约。

数值违反项只构成 numerical contradiction，不冒称精确实数意义上的正式证伪。它在本阶段仍是需要处理的阻断证据。若反例确实超出修改后的候选范围，原见证仍保留，并附明确域包含判断；缩小范围产生新版本，不能删除见证后继续复用旧批准。

**一致性和审计。** 每个转换都写 StateTransition：同项目候选与版本、前后状态、单调 event_seq、前事件哈希、actor、带时区时间、原因、所有因果产物引用、预期旧序号和幂等键。写入前验证正文/证据哈希、合法边和权限；在同一个 SQLite 事务中插入不可变事件并更新可重建的当前投影。不同项目的外键必须包含 project_id，不能只用全局 UUID 关联。

event_seq 在同一猜想的所有版本间单调递增。首个版本创建事件的前哈希为空；后继版本创建虽然 from=null（该新版本尚无状态），其前哈希仍须连接同一猜想上一全局事件，并校验父版本和 RefinementRecord，不能从新版本重置审计链。

并发控制使用 expected_event_seq（compare-and-swap）。旧版本/旧序号命令返回冲突并不写新状态；相同幂等键且内容一致返回原事件，不再生成第二次转换；相同键不同内容拒绝。版本创建、RefinementRecord、旧版本 supersession 事件与新版本创建事件必须同事务成功，否则全部回滚。SQL 事务不能与外部 LLM/数值 job 长时间绑定，采用先保存请求、再执行、再校验追加结果的三步协议。

事件哈希链提供意外损坏检测和可重放审计，不等同于对有写权限攻击者的防篡改签名。导出的状态快照须独占新建并携带 as_of_event_seq；禁止覆盖旧快照。源文件消失、哈希变化、KG 节点快照过期或原材料批准被撤回，标记来源健康状态为 stale，并追加检查/拒绝审查结果；阻断新的接受和交接，不静默改写历史状态为通过。

由于模型/证据过期而重新收集资料时，生成新的 EvidenceBundle 并创建新候选版本。旧结果保持原始证据与时间语义。对已交接版本发现失效时追加明确撤回事件；外部执行方必须在启动前重新检查许可事件序号和候选内容哈希。

**M4.5 边界。** `approved_for_proof_handoff` 仅授权后续 Proof Preparation。M4.4 不生成 Lean/Danus 证明、不调用 Archon，不设置 formally_verified。未来只有配置为可信验证方的外部形式化验证产物，包含目标命题/假设/模型绑定、输入输出哈希、工具和工具链版本、库提交、执行结果及验证策略，才能支持独立的 FormalVerificationAttestation。

该 attestation 还必须证明实际验证的命题与批准的精确 AST 及假设一致；工具返回自然语言“proof found”或含占位符的文件均不足够。现有 `knowledge_graph.models.evidence()` 明确拒绝 formally_verified，GraphNode 也拒绝 proof_status=verified，不能在冻结模块中绕开限制。未来可信 attestation 的落库与展示需要 M4.5 另行审查，不能将 M4.4 猜想状态表当作升级正式定理的捷径。

验收至少包括所有允许边与未列出边、非法跳跃、双重人工审查、审批后输入变化、相关反例阻断、未决和失败区分、跨项目引用、双写冲突、重放幂等、崩溃回滚、拒绝后新版本 lineage、refinement 不继承审查、LLM 输出试图设置状态/证据等级、旧 Registry 快照重放和事件哈希损坏。具体阶段划分见 `M4_4_IMPLEMENTATION_ROADMAP.md`。
