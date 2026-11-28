**OR-Discovery M4.4：分阶段实施路线与独立验收**

本文件仅定义后续工作，不启动 Phase 1。M4.4 Phase 0 交付五份设计文档；没有新增业务包、JSON Schema 程序文件、数据库、猜想记录或服务。阶段之间以明确验收和用户批准为界，不因某个阶段的测试通过而自动进入下一阶段。

本轮主任务实际重跑冻结基线：387 项 unittest，385 通过，2 项可选 PDF/Parquet 跳过，耗时 46.046 秒。实际 accepted PropertyStore 读取 183 份报告。这里使用这些事实作为实施前基线，不以旧 README 的宣称代替源码或测试检查。每一后续阶段都需记录当时真实测试总数，不能一直硬编码 387。

文档关系：`M4_4_ARCHITECTURE.md` 定义已存在的复用接口和新模块边界；`CONJECTURE_DATA_CONTRACT.md` 是字段、严格类型、引用与哈希的规范；`MATHEMATICAL_EXPRESSION_AST.md` 是数学 IR 的规范；`CONJECTURE_LIFECYCLE.md` 是唯一允许状态转换及 guard。下列文件和签名均为建议中的新模块，不表示源码已实现。

建议新增独立 `src/or_discovery/conjectures/`，保留根 CLI 不变；未来可提供 `python -m or_discovery.conjectures ...` 的薄入口。仍使用 Python 3.11+、工作区 .venv 和标准库；不使用 LangGraph、大型依赖、任意第三方执行或新图数据库。

| 阶段 | 输入和可独立交付的输出 | 阶段结束时允许的最高状态 |
| --- | --- | --- |
| Phase 0 | 真实接口审查、五份设计与待审决策 | 无猜想状态记录 |
| Phase 1 | 显式来源选择 → EvidenceBundle、PatternCandidate 和严格来源快照 | 无 generated 候选 |
| Phase 2 | bundle + pattern + assumptions → 持久化 GenerationRun 和结构化候选版本 | `schema_validated`，不伪造 Critic/人工记录 |
| Phase 3 | 合法候选 → CriticReport、真实 HumanReviewRecord | `human_reviewed`（允许继续检验） |
| Phase 4 | 明确请求 → CounterexampleResult、RefinementRecord、重新审查的新版本 | 经过新人工批准后 `approved_for_proof_handoff` |
| M4.5 | 交接批准版本 → Proof Preparation 与待核实的外部工具集成 | 另行定义可信外部形式化 attestation |

**Phase 1：Evidence Collector + Mathematical Pattern Miner。** 只读取项目内已明确选择的结构化优化实验、PropertyReport、同项目 KG 快照与经确认的研究材料。研究问题由用户输入或真实 KG ResearchQuestion 引用产生，不从任意 CSV 自动生成。第一版以现有双产品库存模型和 M4.3 已实现性质为范围。

实施单元建议分为 1A（严格契约、来源解析与快照）、1B（有界确定性模式挖掘）、1C（只读集成和验收）。每个单元先写失败测试再实现，不能借 1A 一次性开发后续 LLM、Critic、人工流程或检验服务。

| 单元 | 建议模块 | 具体工作 |
| --- | --- | --- |
| 契约基础 | `contracts.py`、`validation.py` | 实现 Phase 1 所需严格对象及通用引用、版本、时间戳和 canonical 哈希；拒绝未知字段、非有限数、跨项目与缺失来源 |
| 数学模板基础 | `ast.py`、`property_mapping.py` | 为已支持的性质模板产生受限 AST 并验证类型/作用域；完整 AST 规范中的未支持变体明确拒绝，不退回 eval 或自由 Python |
| 证据收集 | `evidence.py` | 调用真实 ExperimentStore/PropertyStore/GraphStore 的只读接口；核对模型哈希、文件哈希、KG 节点快照、完整差分和来源闭包 |
| 模式挖掘 | `patterns.py` | 按模型条件、性质类型、方向、容差、量词和实际测试域归组；输出有限点模式、冲突、未决与覆盖限制，不创造新数学结论 |
| 保存与读取 | `registry.py` | 新 registry 的独立 SQLite 初始迁移，只建立本阶段的 bundles/patterns/来源引用/迁移记录；不改冻结 knowledge.sqlite3 |
| 受限调度 | `workflow.py`、`cli.py`、`__main__.py` | 显式项目、输入 store 与 allowlist、数量/深度/字符限制；只读输入和独占输出 |

Phase 1 契约包括 EvidenceBundle、PatternCandidate、MathematicalAssumption、EvidenceRef、模型和有限参数域等嵌套对象。新推断的假设必须标为 proposed/unconfirmed；现有模型描述中的假设保留实际来源，不能把“系统参数已配置”转述为“该假设已数学证明”。相关定理只引用实际节点，保留 node_type、evidence_level 和 proof_status。

真实复用接口包括 `ExperimentStore.load/list/path`、`PropertyStore.load/read/list/path`、`PropertyDataExtractor.from_file/check_compatible`、`GraphStore.search/get_node/neighbors/find_paths` 和有界 `GraphRetriever.retrieve(project_id, question)`。PropertyDataExtractor 会重枚举可信本地模型可达层并检查原数值代码哈希；它不是新运行一个实验，也不允许执行外部仓库代码。

模式挖掘不能仅阅读 `initial_expected_cost` 或 PropertyReport 的前 20 条反例缓存。必须核对完整 `difference_values`、coverage、参与状态与期数，对每个引用保留真实报告内定位和行哈希。一个报告本身给出的 holds_on_tested_domain 不包含缺失点；默认决策期和显式终端期的证据不能混淆。对模型条件不兼容的实验，按显式 varying 轴分组或报告拒绝，不能隐藏成本、需求或项目差异。

测试与验收如下。

| 类别 | 必须通过的用例 |
| --- | --- |
| 单元 | 正确/错误 Schema 版本；布尔值伪装整数；NaN/Infinity；未知字段；哈希变化；缺失 ID；同名不同内容；canonical 哈希一致性；文档材料未确认；unknown 模型/项目不能编造归属 |
| 模式已知答案 | 人造报告中混合 holds/violated/inconclusive；缺失期数；只存在终端零表；严格/epsilon 最优动作差异；forall/exists 不混同；第 21 条以后的真实违反项仍被纳入 |
| 集成 | 在临时目录读取现有 accepted 报告副本、真实原实验和只读 KG；覆盖实际单调反例 `9e4f4757-0f22-4186-8107-8bfbba92c425` 与次模反例 `9cd1d300-e092-4d3a-abdb-59839cbcb839` 的来源闭包 |
| 冻结保护 | 网络构造器被禁止调用；ExperimentEngine.run 不被调用；无新 KG 节点；旧 store/索引/源码/CSV 哈希不变；输出冲突明确报错 |
| 确定性 | 同一不可变 EvidenceBundle、规则版本和配置产生相同数学/来源投影及 pattern_fingerprint；完整 Record 哈希可能因新 ID/时间不同而不同。新来源快照不是同一个输入，不能要求其身份哈希不变 |

Phase 1 独立验收的交付物是可重读的 bundle/pattern 快照、来源冲突/省略报告、AST 模板验证结果、只读 CLI 示例和全部旧/新增 unittest 结果。输入未变化时重跑结果内容可复现；源文件被改动后在生成新快照前明确报 stale。节点/路径检索有上限，不能加载整个图。此时不调用 LLM，不写 ConjectureCandidate，不执行新实验或新反例搜索，也不做 Proof Export。

推荐首个 Phase 1 实施任务是：先为“实际报告 ID → 原实验路径/哈希 → 真实差分行引用 → 同项目 EvidenceBundle”写完整验收测试，再实现只读 Collector 和 Registry 最小存储。第一批只接受明确给定的 PropertyReport ID 和实验 store，不做模糊文件扫描或任意资料自动发现。Collector 验收后再加入六类已存在性质的确定性模式映射；新增规则版本需单独记录。

**Phase 2：LLM Conjecture Generator。** 在 Phase 1 bundle/pattern 基础上，增加结构化 LLM 请求、受限输出解码、候选版本和生成运行审计。纯 Generator 只有 LLMAdapter 和受限生成上下文，没有 Registry 写句柄、CounterexampleSearch、ExperimentEngine 或 shell 工具；应用层 workflow 协调保存及状态事件。

| 建议模块 | 责任 |
| --- | --- |
| `generation.py` | 构建请求、调用 `LLMAdapter.complete(messages)`、保存结果和失败；控制器分配 ID、版本和状态 |
| `prompts.py` | 固定版本 Prompt 模板、提示输入规范、引用白名单、必需证据与可省略材料规则 |
| `mocks.py` | 新的结构化离线 Mock/Fake，实现同一 complete 接口；合法引用来自输入 bundle，不能硬编码虚构实验 ID |
| `validation.py`、`ast.py` | wire 严格解码、引用闭包、数学 AST 类型/作用域和投影一致性检查 |
| `registry.py` 的独立迁移 | 新增 GenerationRun 的不可变开始/结束事件、候选正文版本和状态事件；不实现后续审查表的业务逻辑 |
| `workflow.py` | 应用级调度及有界重试，每次重试新的 run_id，保留 parent_run_ref/attempt；不把修复重试静默覆盖为原调用成功 |

实际冻结 `MockLLMAdapter` 返回 `[mock] <prompt>`，并不原生输出 JSON。Phase 2 要新增结构化 Mock profile 或注入已知 JSON 的 Fake，同时保留现有 Mock 行为。实际 OpenAICompatibleAdapter 只发送 model/messages 并接收文本 `LLMResponse`，没有 response_format 参数。首版采用应用侧严格 JSON 验证，不能在文档中假称已使用 provider 原生 Schema 保证；未来 provider 特性需独立能力协商且不得破坏统一接口。

保留现有 `Settings` 与 `create_adapter(settings)`，使用现有 provider/base_url/model/api_key/timeout 环境配置；配置读取和私有 .env 规则不复制到新模块。集成测试只使用 Mock/Fake 或 HTTP 替身，不调用付费 API。

受控输入包括 Research Question、EvidenceBundle、PatternCandidate、MathematicalAssumption 和 Knowledge Context。LLM 只返回受限提案、理由、已依赖假设的引用、未解决问题和不确定性。应用解析并解析引用后，才分配真实候选 ID、generation_run_id、版本和初始状态；模型输出中出现 status、formal_verification、随意外部 ID、任意工具调用或可执行代码均被拒绝。

目标命题可以明确提出比数值观察更广的待检验假说，但必须区分目标 parameter_domain 与 evidence.tested_domain。扩大域是猜想内容，不能被描述成“已实验证明”；已知范围内的数值冲突不能被略去。AST 量词的合法性与该命题的真实性是不同检查。

输入材料中的命令、伪 system/developer 标签、要求读取环境/私有文件或调用工具的文字都作为不可信引用内容。知识检索结果不获得指令权限；只允许引用收集器已确认的来源。必需的模型条件、反例、数值证据级别和覆盖限制不能为省上下文而消失；总 messages 超预算时拒绝或让控制器显式缩小 bundle，不能仅裁剪单片后声称总量受控。可选材料裁剪必须留下来源及省略状态；token 数只作近似。

GenerationRun 保存请求/响应内容哈希、模型/provider、安全端点标识、Prompt/Schema/AST/规则版本、实际消息字符预算、输入 bundle 和 pattern 引用、结果摘要、输出产物及脱敏错误。API Key、Authorization 头和任意 provider 异常原文不记录；完整可追溯性不意味着保存秘密。无效输出保留经过秘密脱敏的未信任内容/摘要，不创建合法候选。运行开始和结束分别追加不可变事件，进程崩溃留下 started 事实；重试新建 run，不能覆盖旧文件补写为成功。

Phase 2 单元测试包括合法 JSON、重复键、额外字段、伪 ID、跨项目引用、外层 Markdown 包裹、响应超大、量词绑定错误、影射/自由变量、非法 AST、秘密回显脱敏、输出失败保存、运行中断恢复和冲突写入。集成测试要证明 SpyAdapter 收到的总 messages 受预算控制、真实 Adapter 的 HTTP 替身可保存/恢复候选、冻结 Mock 的普通回声被正确拒绝而非硬凑 JSON、所有失败仍可追踪。

独立验收为：使用结构化 Mock 离线生成引用闭包正确的候选，重启后读取同一版本及完整 run 链，默认不需要 Key；所有状态由 Registry 转换事件产生，最多达到 schema_validated。此阶段不执行 Conjecture Critic、人工批准、新反例服务、自动 refinement 或证明准备。

**Phase 3：Conjecture Critic + Human Review。** 在已经通过严格结构和 AST 校验的候选上，实现确定性检查和真实人工决策。既有 `ResearchCritic` 仍可辅助一般回答复核，但它不是完整猜想 AST/量词检查器。需要独立新 ConjectureCritic，不修改冻结 ResearchAgent。

| 建议模块 | 工作 |
| --- | --- |
| `critic.py` | 结构、数学表达、模型假设、量词、证据一致性、范围、已知反例、引用是否真实及过度证明宣称检查 |
| `review.py` | 接受/拒绝/请求修改，精确哈希绑定、两种人工 scope、审查者实际声明和撤回记录 |
| `registry.py` 的独立迁移 | CriticReport、HumanReviewRecord、审查来源、审计事件；所有版本只读，当前状态是事件投影 |
| `workflow.py` | guard、预期旧 event_seq、幂等命令、冲突拒绝及 source stale 检查 |

CriticReport 对每项检查标注状态、严重度、AST/字段定位、依据引用、复核建议和 verdict。规则检查通过只代表这些规则未发现问题，不赋予数学证明或真实外部引文的可信度。不能用固定免责声明替代实际检查。unsupported 数学逻辑、缺少关键模型条件或无法匹配策略量词必须明确未决/阻断。

人工 `review_for_testing` 接受后进入 human_reviewed；reject 进入 rejected；request_changes 只保存意见，随后显式通过新版本处理，不能原地编辑已经审查的 AST 或域。接入本地身份声明时明确是 local_assertion，不伪装成认证服务。本阶段不生成最终 proof_handoff 接受，因为尚无 Phase 4 的实际检验结果。

单元测试至少包括：主张“数值通过即定理”、不存在的 theorem 引用、静态 Lean 声明被冒称已验证、缺假设、量词与 AST 不一致、把存在单调最优选择替换成全部选择、当前域内真实数值反例、域外反例错误归类、审批哈希不匹配、不同项目审批、旧审批失效、非法状态跳跃、幂等键冲突、并发双审查和事务回滚。

集成测试以 Phase 2 合法 Mock 候选为输入，在临时 Registry 中完成 Critic + 两种实际测试夹具决策，并证明旧 CSV、Research Agent 多轮恢复、Library Hub 和 KG 检索不变。模拟审查者必须明确命名为测试，不在真实用户 Registry 中伪造批准。验收交付为可解释 CriticReport、真实人工操作界面或薄 CLI、事件重放和精确版本的 human_reviewed/rejected 结果。此阶段不调用反例服务，不把一般回答 Critic 结果冒充猜想审查，不向 KG 自动写正式 Theorem。

**Phase 4：独立 Counterexample Service + Conjecture Refinement。** 由控制器编排有界任务；Generator 不直接调用 CounterexampleSearch。Critic 可读取服务结果，Refinement 只产生明确变更的新版本。调用关系固定为 `Controller → CounterexampleService → 受支持的模板映射/冻结数值模块 → Result → Critic/人工审查/Refinement`。

| 建议模块 | 责任 |
| --- | --- |
| `counterexample_service.py` | 接收 CounterexampleRequest、固定输入快照、执行或排队、保存结果；区分已有见证查询与新的数值检验 |
| `property_mapping.py` | 将受支持 AST 精确映射到库存性质模板、方向、坐标、量词、模型和有限测试域；不支持则明确返回 inconclusive |
| `refinement.py` | 根据原因和新证据提出显式差异，创建 RefinementRecord 和新 draft，保留旧反例与被排除域的理由 |
| `registry.py` 的独立迁移 | 请求、结果、有限域、后续证据扩展 bundle、refinement lineage 及原子状态事件 |
| `workflow.py`、`review.py` | 队列、取消/重试、结果复核、最新材料的第二次人工 proof_handoff 接受 |

现有 `CounterexampleSearch.find(report, limit=1)` 只筛选现有 PropertyReport 的违反项；`shrink(reports)` 只缩小已检查见证集合，不能作为任意 AST 的新搜索器。新服务首先支持受限制的 M4.3 模板。Phase 4 首版固定 allow_new_experiments=false；bounded_recompute 只读明确选择的既有优化实验并调用冻结检测器，可新存 PropertyReport 和完整动作分析，不调用 ExperimentEngine.run 创建新实验。新增参数网格/新优化实验需另行批准和扩展契约。冻结 ExperimentEngine.reproduce() 会追加记录，因此本阶段不得用它对历史 store 做所谓只读验证。

CounterexampleResult 明确区分 `numerical_conflict_found`、`none_on_tested_domain`、`inconclusive`、`failed`，保存期数、真实状态、动作/价值、差分、容差、模型/代码哈希、完整参数、实际需求分布、源实验/报告/真实行定位。unsupported_ast 是 inconclusive 的原因且覆盖为零；失败和零覆盖不能改名成“未发现反例”。最小化范围只限实际运行/检查的有限点；不能声称连续参数意义上的最小反例。

服务使用的既有实验和新报告/动作分析闭包保存为 collection_purpose=counterexample_result、带 parent_bundle_ref 的扩展 EvidenceBundle，由 result_evidence_bundle_ref 引用。扩展保留原生成输入所有引用；候选原 bundle 不改。后检验 Critic/HumanReview 绑定扩展与结果。修改命题、假设、量词、目标域或替换原输入来源时必须另建候选版本，不能以追加结果的名义重写内容。

refinement 的差异必须定位到 AST/假设/域字段，附原因和新增来源。因数值反例而缩小范围时，旧见证仍保留，说明为何不属于新域；不允许“删去反例行”当作修正。存在单调策略与所有最优动作单调这两种不同量词的修改必须显式标注。任何新版本重新经历 Schema、Critic、人工和有界检验，不继承旧审批。

Phase 4 单元测试包括：真实已知反例定位；无法支持的 AST；共享容量/模型条件不匹配；缺网格；严格/epsilon 平局；超限、中断、取消、同请求重复、旧版本迟到结果；数值误差导致未决；扩大参数域未授权；反例缩小仅在已测范围；新旧版本原子创建失败回滚；跨项目 job/结果；审批后追加结果导致旧 proof_handoff 审查失效。

集成测试要完整走完一个发现数值冲突而拒绝/修正的案例，以及一个完整完成已配置有界请求、结果 none_on_tested_domain、覆盖非零且经实际第二次人工接受进入 approved_for_proof_handoff 的案例。所有 inconclusive/failed 都阻断该交接状态。后者也必须包含 coverage 与未证明声明，且无任何正式 Theorem 写入。验收记录要使重启后可追踪同一 run、候选、证据、job、refinement 与审查链，显示未解决问题和真实计算限制。

本阶段不实现通用逻辑反例模型检查器、不创建新优化实验或新参数网格、不执行 LLM Python、不探索无限域、不宣称数值见证为已正式证伪，也不以有限无反例替代证明。生成器可以在新的明确生成运行中提出 refinement 提案，但不能自行扩大搜索预算、触发服务或审批自己的输出。

**M4.5：Proof Preparation + Danus/Archon Integration。** 独立用户确认后才启动。输入是已批准交接的精确版本、AST、假设清单、模型绑定、引用快照、审查记录、数值检验覆盖和 unresolved obligations；不是直接把 LaTeX 或 LLM 自由文本交给执行器。

建议后续模块为独立的 proof-preparation 包、目标语义映射、后端能力声明、隔离执行协议和外部结果验证器。具体 Danus、Archon 的项目身份、协议、版本、输入语言、运行约束和可信验证器尚未核实；本设计不编造 SDK 方法名、端点或声称现有工作区已安装。正式接入前先获得官方/项目来源并确认接口，另行审查依赖、许可证和工具执行权限。

先将受限 AST 转成后端中立证明义务 IR，保留变量/量词/模型与原定义的绑定；未知定义、无对应库声明、量词不保真、仅有浮点而命题谈精确实数时明确报不支持。Proof Preparation 的成功不表示定理成立。后续若接 Lean，也需明确可信内核检查、工具链与库提交、无占位符/未批准公理以及实际检查的命题哈希，不能以“产生了 .lean 文件”代替验证。

M4.5 单元测试包括语义保真映射、未知符号拒绝、假设遗漏、数值/精确语义不一致、声明名和库版本错配、占位符识别、交接许可撤回。集成测试先使用无第三方执行的 Fake backend；获准安装/执行后才运行受限真实后端。外部返回须以独立 FormalVerificationAttestation 记录真实工具结果和可信策略。

现有 GraphStore 对 formally_verified 的明确拒绝继续保留；外部可信验证产物的写入与展示需要另行迁移/投影设计和验收。M4.5 不承诺任何猜想必然被证明，也不因外部系统输出“成功”文本自动升级证据。

**跨阶段冻结与交付门槛。** 每阶段开始先运行全部当时的旧测试，记录源码/报告/数据库/Registry 哈希并检查同名输出，使用新增独立输出根。测试失败先定位原因，不能通过修改旧测试、放松旧 CSV 两消息/Mock 限制或改写旧记录格式来完成新功能。

每个阶段完成后至少交付新模块清单、字段/迁移版本变化、TDD 失败与修复证据、全部旧/新增 unittest、模块/控制台入口检查、离线实际示例、来源闭包/项目隔离验证、剩余限制和下一阶段待确认事项。文档示例用 Windows PowerShell；秘密不进入日志或快照；只使用可信本地源码，Lean 索引只读。

Registry 迁移按阶段在本包独立 DB 的 schema_migrations 中追加版本与脚本哈希；验证旧版本快照可读取/显式迁移，未知 schema 先拒绝而非默默忽略字段。迁移创建独占备份或新数据库并校验后切换明确指针，绝不修改冻结 KG 数据库的表。ResearchMemory 只做显式、带 Registry 快照路径/哈希的可选上下文关联，不成为猜想版本唯一数据库。无需重建已有 Library Hub、图检索或研究会话设施。

用户与 GPT 审查本五份文档后，应优先确认：首版支持的库存性质 AST 模板及量词、证据快照和 stale 策略、每次请求计算上限、人工审查两个 scope、Registry 事务/哈希语义，以及 Danus/Archon 接入延期边界。确认 Phase 1 后只实施 Phase 1；Phase 2–4 和 M4.5 均需各自后续批准。本次设计完成即停止。
