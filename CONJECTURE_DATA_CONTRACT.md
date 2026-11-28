**OR-Discovery M4.4 Phase 0：严格数据契约 v1（设计，尚未实现）**

日期：2026-11-27。本文是与 JSON Schema 等价的封闭代数类型契约及语义校验规则；只交付 Markdown 规范，不创建模型类、Schema 文件、注册库或生成记录。现有业务对象保持冻结。AST 节点和类型以 `MATHEMATICAL_EXPRESSION_AST.md` 为准；状态转换以 `CONJECTURE_LIFECYCLE.md` 为准。本文定义对象字段和跨对象约束；API 名称在架构文档中明确标记为拟议接口。

类型记法具有规范性：`Obj{...}` 的字段全部必需，拒绝额外字段；`A | B` 是带显式 tag 的互斥联合；`T|null` 才允许 null；`List<T>[a..b]` 限制数量且不允许 null 项。没有“可省略且默认通过”的字段。`Map<K,V>` 只允许声明的键类型。业务校验不能只验证 JSON 外形。

| 原子类型 | 严格定义 |
| --- | --- |
| UUID | canonical 小写 UUID 字符串，按现有 `identifier` 的实际规则复用；不得将新生成的本地 ID 伪装成外部实验 ID |
| SHA256 | 64 位小写十六进制，必须说明被哈希对象；不能用 `unknown` 代替可采信证据的哈希 |
| Time | 带时区 ISO 8601 时间，复用 `timestamp`；不接受无时区时间 |
| Text | 非空 Unicode 字符串，默认上限 16,000 字符；需要更小限制时另列 |
| Nat / PosInt | JSON integer，分别 >=0 / >=1；Python bool 不视为整数 |
| FiniteReal | 有限 JSON number，拒绝 NaN/Infinity、bool、数值字符串和隐式转换 |
| ExactNumber / AST / AssumptionASTFragment / SymbolDefinition | 见 AST 文档，精确整数/分数与观测小数有不同 tag；仅假设片段可显式借用祖先量词变量 |
| Fact<T> | `Obj{knowledge:"known",value:T}` 或 `Obj{knowledge:"unknown",reason:Text}`；不能同时带 value 和 reason |
| RefID | `e:` 加 64 位小写 SHA256，由 Collector 根据项目、来源种类、原 ID、内容哈希、定位符确定性分配；这是本地引用别名，不是实验/定理的新 ID |
| JSONSnapshot | 仅限已核对来源的有限 JSON 原文；递归深度 <=32、单件 <=64 MiB，不能含代码执行对象或当作未经类型检查的数学含义 |

`Kind` 为 EvidenceRef 下表的六个 kind 字面量；`LifecycleStatus` 为 ConjectureCandidate.status 的十个字面量。本文所谓 AST 的严格类型包含结构契约和其独立语义门禁：generated 可保存结构合法但待语义复核的完整提案；只有 schema_validated 才承诺作用域、类型及定义域义务全部通过。

所有持久化新记录统一为 `Record<K,P>`：

```text
Obj{
  schema_version: 1,
  record_type: K,
  record_id: UUID,
  project_id: UUID,
  created_at: Time,
  content_sha256: SHA256,
  payload: P
}
```

`content_sha256` 是除该字段之外整个 Record 的 canonical JSON SHA256；canonical 规则复用 `optimization.base.canonical`：UTF-8、排序对象键、紧凑分隔符、保留 Unicode、拒绝非有限数。数组次序保留，只有规范明确为集合的数组在写前按指定键排序。JSON 解析还需拒绝重复键、超深、超大文本和尾随内容。记录哈希不等于文件原始字节哈希，也不是来源真实性签名。

所有内部关联使用 `RecordRef = Obj{record_type:Text,record_id:UUID,content_sha256:SHA256}`，record_type 必须来自本文已定义记录 tag 的白名单。外键必须带调用方项目范围解析；不是凭 UUID 在全库搜索。版本引用使用 `VersionRef = Obj{conjecture_id:UUID,version:PosInt,candidate_content_hash:SHA256}`。引用的目标必须已存在，或与引用者在同一事务内创建；不得悬空。

**来源引用与数学作用域。** `EvidenceRef` 不是可由 LLM 自由补全的字符串。其公共字段和 variant 都是封闭对象：

```text
EvidenceRef = Obj{
  ref_id: RefID, kind: Kind, project_id: UUID,
  artifact: ArtifactRef,
  locator: Locator,
  selected_payload_sha256: SHA256,
  evidence_level: source_declared|static_indexed|experimentally_observed|
                  literature_reported|human_asserted,
  proof_status: unknown|not-applicable|not-checked|contains-placeholder|axiom,
  license: Fact<Text>, repository_url: Fact<Text>, commit_hash: Fact<Text>,
  parent_ref_ids: List<RefID>[0..32],
  binding: SourceBinding
}
ArtifactRef = Obj{
  path: Text, file_sha256: SHA256,
  snapshot_path: Text, snapshot_file_sha256: SHA256,
  media_type: application/json|text/plain|text/markdown|application/pdf,
  hash_kind: file_bytes
}
Locator = Obj{
  json_pointer: Text|null,
  line_start: PosInt|null, line_end: PosInt|null,
  page_start: PosInt|null, page_end: PosInt|null,
  description: Text
}
```

至少一种定位方式非 null；空 JSON Pointer `""` 可表示整件 JSON，是 Text 非空规则的明确例外。起止范围成对、正序、不超出实际来源；JSON Pointer 按标准转义且能解析到真实节点。`selected_payload_sha256` 是定位所得完整值的 canonical JSON 哈希（文本则是 UTF-8 字节哈希），不能对截断摘要冒充全文。artifact 指向冻结原文件和独占复制的快照，读取前后核对原哈希；快照失败则不录为可用引用。

| Kind | SourceBinding 的全部字段 | 必须核对 |
| --- | --- | --- |
| `experiment` | `Obj{kind:"experiment",experiment_id:UUID,source_schema_version:1,model_id:Text,model_version:Text,model_hash:SHA256,result_hash:SHA256}` | 用 `ExperimentRecord.from_dict`；record_type 必须为 optimization_experiment，不是 M2 同名研究摘要；project_id 必须已知且相等 |
| `property_report` | `Obj{kind:"property_report",property_id:UUID,source_schema_version:1,model_hashes:List<SHA256>[1..100]}` | 用 `PropertyReport.from_dict`；绑定实际 tested_experiments，逐件解析其源记录；多模型哈希不能强行合并 |
| `counterexample` | `Obj{kind:"counterexample",property_id:UUID,row_index:Nat,experiment_id:UUID,model_hash:SHA256,row_sha256:SHA256}` | 定位父 PropertyReport 的 `/difference_values/<row_index>`，状态实际为 violated，值和状态可回查；若引用报告 counterexamples 缓存，也必须反向解析到原违反行；不能编造 counterexample 外部 UUID |
| `graph_node` | `Obj{kind:"graph_node",node_id:UUID,node_type:Text,node_payload_sha256:SHA256,snapshot_id:UUID|null}` | 同项目 GraphNode.to_dict 的 canonical 快照，保留 sources；node_type 白名单沿用现有图类型，Theorem 类型本身不代表 verified |
| `graph_edge` | `Obj{kind:"graph_edge",edge_id:UUID,source_node_id:UUID,target_node_id:UUID,relation:Text,edge_payload_sha256:SHA256}` | 同项目边及两端真实节点；关系不能推导证明；graph_edge 必须有两个父节点 RefID |
| `confirmed_material` | `Obj{kind:"confirmed_material",graph_anchor_ref_id:RefID,confirmation:RecordRef}` | 真实材料路径、页/行定位及人工确认；锚点必须是同项目已有 Paper/Definition 等实际 KG 节点，不为满足引用自动创建节点 |

图来源不把整个可能变化的 SQLite 文件哈希当作单节点内容身份：ArtifactRef 快照是该节点/边的规范化 JSON 导出，原数据库路径另外写入采集清单定位；对象身份由 `(project_id,node_id,payload_sha256)` 定位。未来重新读取节点、来源文件、库快照 stale 状态分别检查。图对象不存在独立原 JSON 文件时，artifact.path 指向采集生成的独占导出文件，文件字节哈希和 node_payload_sha256 分别保存；清单保留数据库绝对路径及查询主键。不得伪称该导出是原仓库源码。

confirmed_material 的 `MaterialConfirmation` 辅助记录为 `Record<"material_confirmation", Obj{graph_anchor_ref_id:RefID,material_path:Text,material_file_sha256:SHA256,locator:Locator,reviewer:Reviewer,decision:accept|reject,reviewed_at:Time,notes:Text}>`。确认记录可先绑定真实 graph_node 引用，材料引用再引用确认记录，避免循环外键。`Reviewer = Obj{reviewer_id:Text,display_name:Text,authentication:local_assertion|verified_identity,identity_evidence:RecordRef|null}`；当前无身份认证基础设施时只能 local_assertion，不得自称 verified_identity。

来源图是有向无环依赖：实验→性质报告→反例；节点→边/材料。不存在的、跨项目的、哈希已变的、未经确认的或超过权限/许可范围的来源记录到 omission，不进入可采信 refs。`unknown` 许可保留未知，不代表允许再分发。数值来源固定 experimentally_observed；Lean 静态索引保留 static_indexed 和原 proof_status，M4.4 不新增 formally_verified 证据。

`ModelScope = Obj{scope_kind:single_model|explicit_model_family,model_id:Text,model_versions:List<Text>[1..16],model_hashes:List<SHA256>[1..100],definition_ref_ids:List<RefID>[1..100],configuration_refs:List<RefID>[1..100],assumption_ids:List<UUID>[0..100],semantic_bindings:List<SemanticBinding>[1..128],precision:Precision,scope_status:resolved|unresolved}>`。

`SemanticBinding = Obj{symbol_id:Text,semantic_key:Text,definition_ref_ids:List<RefID>[1..16],parameter_path:Text|null,bound_value:JSONSnapshot|null}`。模型参数、V/Q/可达域/可行动作/最优集各绑定受信模型语义目录，definition_ref_ids 指向真实模型描述或相关确认定义。`parameter_path` 是固定白名单路径，不是可执行路径。对参数族的全称量化用 AST binder，不能把单一 experiment.model_hash 偷换为任意模型族。

`Precision = Obj{semantics:binary64_observation|exact_symbolic_target,source_tolerances:List<Obj{experiment_ref_id:RefID,absolute_tolerance:FiniteReal}>[1..100],comparison_tolerance:FiniteReal,certified_error_bound:false}`。容差在 [0,0.01] 内；exact_symbolic_target 仅表示猜想目标语义，必须有独立模型定义来源和未证明标记，不能把二进制浮点表变成精确函数定义。

`ParameterDomain = Obj{tested_points:List<ParameterPoint>[1..100],proposed_domain:AssumptionASTFragment|null,domain_kind:finite_tested_points|unverified_extension,varying_axes:List<Text>[0..12],compatibility:Compatibility,extrapolation:Obj{proposed:bool,reason:Text|null,verified:false}}`。

`ParameterPoint = Obj{experiment_ref_id:RefID,model_hash:SHA256,configuration:JSONSnapshot}`；内容必须与原配置一致，不能把分别观察到的各参数值做未运行笛卡尔积。`Compatibility = Obj{status:compatible|partitioned|incompatible,groups:List<Obj{group_id:Text,experiment_ref_ids:List<RefID>[1..100],fixed_condition_hash:SHA256,varying_axes:List<Text>[0..12]}>[1..100],reason:Text}`。默认拒绝 incompatible；partitioned 分组分别挖掘，不能跨条件平均得出性质。proposed_domain 不为空时即属于 unverified_extension；明确将“目标猜想的域”与“证据实际覆盖域”分开保存。

proposed_domain 是带 required_scope 的布尔参数域谓词，实际量词集合域仍在主 AST 的 SetNode 中，二者通过受限模板映射核对，不能把完整 Bool 命题误用为 Set。无法核对域包含关系时需复核。finite_tested_points 必须 proposed_domain=null、extrapolation.proposed=false、reason=null；unverified_extension 必须有非 null proposed_domain、proposed=true 和明确 reason，verified 始终 false。

**EvidenceBundle。**

```text
Record<"evidence_bundle", Obj{
  bundle_id: UUID,
  parent_bundle_ref: RecordRef|null,
  collection_purpose: generation|counterexample_result,
  research_question: Obj{question_id:UUID,text:Text,origin:user|research_session,
                        session_id:UUID|null,turn_id:UUID|null},
  project_manifest: ArtifactRef,
  experiment_refs: List<RefID>[1..100],
  property_report_refs: List<RefID>[1..1000],
  counterexample_refs: List<RefID>[0..10000],
  knowledge_graph_refs: List<RefID>[0..90],
  confirmed_material_refs: List<RefID>[0..100],
  refs: List<EvidenceRef>[2..12000],
  model_hashes: List<SHA256>[1..100],
  parameter_domain: ParameterDomain,
  assumption_records: List<RecordRef>[0..100],
  collection_request_hash: SHA256,
  collector_version: Text, collector_source_hash: SHA256,
  selection_policy: Obj{policy_id:Text,include_contradictions:true,
                       default_period_scope:decision_periods_only},
  source_manifest: List<SourceObservation>[1..12000],
  omissions: List<Omission>[0..12000],
  completeness: complete_for_explicit_request|partial|failed,
  freshness: current|stale|unavailable,
  evidence_level: experimentally_observed, formal_verification:false
}>
```

`SourceObservation = Obj{ref_id:RefID,original_location:Text,source_identity:Text,hash_kind:file_bytes|canonical_graph_payload,observed_at:Time,expected_sha256:SHA256,observed_sha256:SHA256,snapshot_sha256:SHA256,status:current|stale}>`；只描述成功观察且有哈希的来源。失败源用 `Omission = Obj{requested_source:Text,source_kind:Text,reason_code:missing|unreadable|stale|unknown_project|unconfirmed|unanchored|unsupported|limit|excluded_by_request,details:Text,expected_hash:Fact<SHA256>,observed_hash:Fact<SHA256>,critical:bool}>`。requested_source 是来自显式采集请求，不允许含密钥；不得将失败源编造为 RefID。

bundle_id 等于 envelope.record_id。所有顶层 refs 列表必须解析到 refs 表中对应种类，RefID 唯一，parent_refs 闭包完整。研究问题可新分配本地 question_id；若 origin=research_session，必须真实载入 session/turn 并核对项目。研究对话只能提供问题意图，不自动成为数学证据；M2 研究实验摘要也只能作为定位原数值文件的入口。Phase 1 至少要求一个已知项目优化实验及其 M4.3 报告，不接受任意 CSV 为数学证据。

生成输入的 parent_bundle_ref=null、collection_purpose=generation。检验后若有新报告/见证来源，创建 collection_purpose=counterexample_result 的扩展 bundle，parent_bundle_ref 指向原输入或先前扩展；保留原 RefID 及完整 payload，不替换原证据。扩展不反向引用将要生成的结果对象，避免哈希循环。新原始文件代替旧文件、数学假设或声明域变化，不能视作无害扩展，须走新版本 refinement。

**PatternCandidate。**

```text
Record<"pattern_candidate", Obj{
  pattern_id:UUID, bundle_ref:RecordRef,
  pattern_fingerprint:SHA256,
  property_type:monotonicity|discrete_convexity|submodularity|
                supermodularity|threshold_structure|parameter_sensitivity,
  mathematical_expression:Text,
  formal_ast:AST|null,
  model_scope:ModelScope, parameter_domain:ParameterDomain,
  detector_configuration:Obj{axis:0|1|null,direction:nonincreasing|nondecreasing|null,
      mode:order_threshold|own_order|cross_substitution|cross_complement|null,
      periods:List<Nat>[0..30],tolerance:FiniteReal},
  supporting_report_refs:List<RefID>[0..1000],
  contradicting_report_refs:List<RefID>[0..1000],
  inconclusive_report_refs:List<RefID>[0..1000],
  counterexample_refs:List<RefID>[0..10000],
  coverage:Coverage,
  evidence_status:observed_support|observed_conflict|mixed|inconclusive,
  limitations:List<Text>[1..100],
  miner_version:Text,miner_source_hash:SHA256,
  evidence_level:experimentally_observed,formal_verification:false
}>
```

`Coverage = Obj{checked_stencil_count:Nat,participating_state_count:Nat,tested_periods:List<Nat>[0..31],decision_stencil_count:Nat,terminal_stencil_count:Nat,missing_stencil_count:Nat,coverage_ref_ids:List<RefID>[1..1000],deduplication_key:experiment_model_period_state_stencil_tolerance}`。去重保留 lineage：同一实验复制/复现、同一报告重复保存、单报告与 sensitivity 聚合报告重复出现，不能当作独立支持票数。可分组列出复现一致性，但不按“通过报告数”计算普遍成立概率。精确重复和不同模型哈希/容差的项不能混为一组。

pattern_id 等于 record_id。formal_ast=null 表示模板尚未可靠转换，该模式不进入 Generator 的可生成列表；没有对任意表达式字符串进行自动 LaTeX 语义解析。phase1 模板转换仅限受支持性质，未支持的结构明确记录 unsupported，不删反例来形成假模式。带终端期的报告可引用，但不得仅凭终端零表描述决策期性质。

pattern_fingerprint 是 payload 去掉 pattern_id、pattern_fingerprint 后的 canonical 哈希；绑定同一个不可变 bundle_ref、模板/源码版本与完整数学/来源投影。同 bundle 重跑可得到相同 fingerprint，而 Record.content_sha256 因新 ID/时间不同可以不同。新采集 bundle 或证据来源改变会改变该 fingerprint，不能用它宣称不同来源是同一实验。它不充当外部 PropertyReport 哈希。

**MathematicalAssumption。**

```text
Record<"mathematical_assumption", Obj{
  assumption_id:UUID, statement:Text, formal_ast:AST|AssumptionASTFragment|null,
  category:model_definition|distribution|feasibility|parameter_condition|
           quantifier_domain|numerical_precision|proposed_restriction,
  source_ref_ids:List<RefID>[0..32],
  source_claim_locator:Locator|null,
  confirmation_status:proposed|source_confirmed|human_confirmed|rejected,
  confirmation_record_ref:RecordRef|null,
  introduced_by:collector|generator|human|refinement,
  model_scope_hash:SHA256, assumption_content_hash:SHA256,limitations:List<Text>[0..32]
}>
```

assumption_id 等于 record_id。source_confirmed 必须有真实来源，确认的是“该来源声明此假设”，不等于假设在现实中为真；human_confirmed 需有绑定假设内容哈希的人工记录。无来源的新限制只能 proposed，并阻断 proof_handoff。formal_ast=null 的自然语言假设可以保留供人工核对，但无法通过完整 AST/假设一致性门禁。不能用“已确认假设”作为“已经证明结论”。

`AssumptionConfirmation = Record<"assumption_confirmation", Obj{assumption_content_hash:SHA256,model_scope_hash:SHA256,source_ref_ids:List<RefID>[0..32],reviewer:Reviewer,decision:accept|reject,reviewed_at:Time,comments:Text}>`。assumption_content_hash 仅哈希 `statement,formal_ast,category,source_ref_ids,source_claim_locator,model_scope_hash`；不包含 confirmation 本身。先审查这个明确正文摘要，再创建引用该确认的不可变 human_confirmed 假设记录，避免“假设引用确认、确认又引用假设完整哈希”的循环。之后确认状态变化产生新的假设记录和候选版本，旧记录不覆盖。

假设片段 required_scope 中的自由变量只能借用 Candidate.assumption_bindings 位置的真实祖先量词，并核对相同 symbol_id/类型。不能为了将 `h>=0` 变成闭式而写成“所有 h 均非负”，也不能把量词后件的局部变量借到前件。完整候选 AST 始终要求闭合。

**ConjectureCandidate。** 所有用户要求字段均保留；数据和状态由应用控制。

```text
Record<"conjecture_candidate", Obj{
  conjecture_id:UUID, title:Text,
  natural_language:Text,
  mathematical_statement:Text|null,
  formal_ast:AST|null,
  variables:List<SymbolDefinition>[0..128],
  quantifiers:List<QuantifierProjection>[0..32],
  assumptions:List<RecordRef>[0..100],
  assumption_bindings:List<Obj{assumption_id:UUID,node_path:Text,subtree_sha256:SHA256}>[0..100],
  conclusion:Obj{node_path:Text,subtree_sha256:SHA256}|null,
  model_scope:ModelScope,
  parameter_domain:ParameterDomain,
  supporting_evidence:List<RefID>[0..1000],
  contradicting_evidence:List<RefID>[0..10000],
  related_theorems:List<RelatedTheorem>[0..100],
  bundle_ref:RecordRef,pattern_refs:List<RecordRef>[0..100],
  generation_run_id:UUID|null,
  origin:llm|human|refinement,
  version:PosInt,parent_version:VersionRef|null,
  status:draft|generated|schema_validated|critic_reviewed|human_reviewed|
         rejected|queued_for_counterexample|counterexample_tested|refined|
         approved_for_proof_handoff,
  as_of_event_seq:PosInt,
  candidate_content_hash:SHA256,
  renderer_version:Text|null,
  open_questions:List<Text>[0..100],uncertainties:List<Text>[1..100],
  evidence_level:experimentally_observed,formal_verification:false
}>
```

conjecture_id 是稳定身份；同一猜想 version 从 1 顺序递增。record_id 标识一次读投影快照，不能充当外部证据 ID。`candidate_content_hash` 是 payload 去掉 status、as_of_event_seq、candidate_content_hash 后的 canonical 哈希；envelope 字段不参与这个内容哈希。SQLite 版本表保存不可变内容；状态通过事件折叠产生读投影。每次状态变化可以得到新的 Record.content_sha256，但不改变同一数学版本的 candidate_content_hash。评审绑定后者、version 和相关证据哈希。

draft 是明确的部分对象变体：formal_ast/math_statement/conclusion/renderer_version 可为 null，此时 variables/quantifiers/assumption_bindings 必须为空；不能直接通过 schema_validated。已经存储的部分 draft 不允许原地填充，补充内容形成新版本和 RefinementRecord。完整 LLM 输出在严格解析和引用解析成功后，可由应用首次写为完整 draft，然后追加 generated 事件；语义类型/作用域校验通过才追加 schema_validated，可在同一事务中连续记录。非法原始输出只存入失败 GenerationRun，不创建伪造来源候选。

generated 及后续状态必须有非 null AST、结论和数学显示；AST 语法结构合法。schema_validated 及其后通过门禁的状态还要求类型、作用域、模型语义、投影和假设绑定通过。rejected/refined 保留拒绝前实际内容和阶段，不能通过其标签伪装成完成校验。origin=llm 且 generated 以后需要真实持久化 GenerationRun；origin=human 可以 generation_run_id=null；origin=refinement 可为人工修订或绑定实际新生成轮次，须有对应 RefinementRecord。

variables 必须严格等于 formal_ast.symbols 中 kind=variable 的规范化投影。`QuantifierProjection = Obj{node_path:Text,binder_id:Text,quantifier:ForAll|Exists,symbol_id:Text,domain_ast_hash:SHA256}`，按 AST 前序遍历生成，不能由 LLM 维护第二套不同的量词。assumption_bindings 的 path 指向 AST 的实际前件；conclusion.path 指向主命题后件（或无蕴含时的主布尔子式），哈希与子树一致。数学显示由指定 renderer 从 AST 输出；LLM LaTeX 只作为未采信建议保留，不能成为另一份权威表达。

`RelatedTheorem = Obj{graph_ref_id:RefID,role:analogy|definition_dependency|reported_result,applicability:unchecked|assumptions_matched,assumption_mapping:List<Obj{candidate_assumption_id:UUID,source_locator:Locator}>[0..100],evidence_level:source_declared|static_indexed|literature_reported|human_asserted,proof_status:unknown|not-checked|contains-placeholder|axiom}`。graph_ref_id 必须指向实际 Theorem 节点或其明确声明来源；名称、模块、commit、proof_status 从真实节点和 sources 解析，不允许模型自填“某某定理”。即使 assumptions_matched 也仅表示检查到假设对应，不是应用定理的已验证证明。

**CriticReport。**

```text
Record<"conjecture_critic_report", Obj{
  critic_report_id:UUID,candidate:VersionRef,bundle_ref:RecordRef,
  checks:Obj{
    structure:CheckResult,mathematical_expression:CheckResult,
    assumption_completeness:CheckResult,quantifiers:CheckResult,
    evidence_consistency:CheckResult,counterexample_conflict:CheckResult,
    model_compatibility:CheckResult,coverage_and_precision:CheckResult,
    provenance_and_freshness:CheckResult
  },
  findings:List<Finding>[0..1000],
  verdict:pass_with_limits|needs_revision|reject|inconclusive,
  recommendation:Text,
  counterexample_result_ref:RecordRef|null,
  critic_version:Text,critic_source_hash:SHA256,
  method:deterministic_rules|rules_with_advisory_llm,
  advisory_generation_run_ref:RecordRef|null,
  evidence_level:experimentally_observed,formal_verification:false
}>
CheckResult = Obj{status:pass|fail|inconclusive|not_applicable,
                  finding_ids:List<Text>[0..1000],reason:Text}
Finding = Obj{finding_id:Text,code:Text,severity:info|warning|error|blocking,
              ast_path:Text|null,evidence_ref_ids:List<RefID>[0..100],
              message:Text,recommendation:Text}
```

九类检查全部必须显式出现；not_applicable 要有理由。缺失证据、量词域不明确、精确命题与容差数据混淆、冲突未处理都不能判 pass。确定性门禁优先于可选 LLM 建议。原 ResearchCritic 仅检查研究回答，不能冒充此 Critic。任何通过结论都带 limits，formal_verification=false；规则无法决定的数学含义返回 inconclusive。

**RefinementRecord。**

```text
Record<"conjecture_refinement", Obj{
  refinement_id:UUID,conjecture_id:UUID,
  original_version:VersionRef,new_version:VersionRef,
  changes:List<RefinementChange>[1..100],
  reason:Text,trigger:critic|human|counterexample|new_evidence,
  triggering_record_refs:List<RecordRef>[1..100],
  original_bundle_ref:RecordRef,new_bundle_ref:RecordRef,
  new_evidence_ref_ids:List<RefID>[0..1000],
  retained_conflict_ref_ids:List<RefID>[0..10000],
  generation_run_id:UUID|null,
  author:Obj{kind:human|system,identifier:Text},
  new_status:draft
}>
RefinementChange = Obj{path:Text,before_subtree_hash:SHA256|null,
  after_subtree_hash:SHA256|null,change_kind:assumption|quantifier|conclusion|
  model_scope|parameter_domain|evidence|wording,reason:Text}
```

这是审计差异，不是能执行任意 JSON Patch 的指令。before/after 哈希必须从真实版本重算，null 只代表新增/移除的子项；没有依据信息时不能写虚构 old_hash。新版本必须是当前 head_version+1，original_version 必须是当前头，父版本匹配，不自动创建平行分支。正常活跃旧版本的新内容、原版本 refined 事件、新版本 draft 事件和记录必须同事务提交；rejected 旧版本保持 rejected，仅追加新 draft 和 refinement 记录；approved_for_proof_handoff 先显式撤回到 rejected 才能修订。缩域后保留原反例，并明确“该点不再属于新域”的机器可查条件，不删除历史冲突。无法安全判定域包含关系时需人工处理，不能自动声称反例已消除。

**HumanReviewRecord。**

```text
Record<"conjecture_human_review", Obj{
  human_review_id:UUID,reviewer:Reviewer,reviewed_at:Time,
  candidate:VersionRef,bundle_ref:RecordRef,critic_report_ref:RecordRef,
  counterexample_result_ref:RecordRef|null,
  scope:review_for_testing|proof_handoff,
  decision:accept|reject|request_changes,
  comments:Text,
  requested_changes:List<Obj{path:Text,comment:Text}>[0..100],
  requested_state_change:Obj{from:LifecycleStatus,to:LifecycleStatus}|null,
  policy_version:Text,
  acknowledgement:numerical_evidence_is_not_proof
}>
```

human_review_id 等于 record_id。测试前审查 scope=review_for_testing 的 counterexample_result_ref 必须 null；proof_handoff 必须绑定该内容/证据版本的最终反例结果，并再次检查 freshness。decision=accept 也只能提出状态迁移，实际迁移必须生成独立 StateTransition；不能直接设置 status。request_changes 不改变内容或自动批准状态，写修订记录才产生新版本。任何内容、假设、量词、评审证据上下文或 Critic 更新都会使旧批准不再满足当前门禁。审核人身份未接入认证时明确 local_assertion。

候选 bundle_ref 固定为生成时输入。检验后的 CriticReport.bundle_ref 和 HumanReviewRecord.bundle_ref 可以绑定经过验证的后继扩展，但必须包含候选全部原引用且不修改其内容，同时绑定 CounterexampleResult。新增纯检验来源无需修改同一候选内容；假设/命题/定义域或原来源改变则必须新版本。proof_handoff 只接受 outcome=none_on_tested_domain、非零有效覆盖、完整完成明确请求且没有 blocking/inconclusive 检查的结果；这种允许交接仍不是证明。

**生成和状态审计辅助对象。**

`GenerationRun = Record<"conjecture_generation_run", Obj{generation_run_id:UUID,parent_run_ref:RecordRef|null,attempt:PosInt,run_event_seq:1|2,previous_run_event_ref:RecordRef|null,research_question_hash:SHA256,bundle_ref:RecordRef,pattern_refs:List<RecordRef>[1..100],assumption_refs:List<RecordRef>[0..100],input_candidate:VersionRef|null,provider:mock|openai-compatible,model_requested:Text,model_returned:Fact<Text>,prompt_version:Text,prompt_template_sha256:SHA256,adapter_source_hash:SHA256,request_payload_sha256:SHA256,input_artifact:ArtifactRef,output_artifact:ArtifactRef|null,input_summary:Text,output_summary:Fact<Text>,rendered_ref_ids:List<RefID>[1..12000],omitted_ref_ids:List<RefID>[0..12000],character_budget:Obj{max_total:PosInt,max_per_source:PosInt,actual_total:Nat},usage:Obj{input_tokens:Nat|null,output_tokens:Nat|null,reported_by_provider:bool},status:started|completed|output_invalid|provider_failed|budget_failed,started_at:Time,completed_at:Time|null,error:SafeError|null,candidate_versions:List<VersionRef>[0..20],formal_verification:false}>`。

started 与完成状态不覆盖同一记录：它们是同 generation_run_id 的 run-event 记录，run_event_seq=1/2，首事件 previous_run_event_ref=null，完成事件绑定首事件。可物理落为架构文档的 generation_requests 与 generation_outcomes 两张不可变表；候选只能引用 completed 的最终 outcome。每次重试分配新 generation_run_id，attempt 加一，parent_run_ref 指向上一失败 outcome 或中断请求，record_id 始终唯一。仅有 started 无结果的崩溃运行被读投影标为 interrupted，不能伪造 completed。预算失败可作为第一个 seq=1 的终结失败记录，不要求发送请求或虚构 started。生成失败可没有候选/输出内容；不得填充假 model_returned 或 token usage。usage 只接受白名单整数，不直接保存任意 provider usage 对象。actual_total 必须调用现有 message_chars：对 role/content 消息列表按 ensure_ascii=false 的 JSON 序列化计字符，包含角色、转义和 JSON 开销，不是单独累加 content 长度；不声称精确 token 窗口。

`StateTransition = Record<"conjecture_state_transition", Obj{event_id:UUID,conjecture_id:UUID,version:PosInt,candidate_content_hash:SHA256,sequence:PosInt,previous_event_sha256:SHA256|null,from:LifecycleStatus|null,to:LifecycleStatus,actor:Obj{kind:system|human,identifier:Text},reason:Text,guard_record_refs:List<RecordRef>[0..100],idempotency_key:Text,expected_previous_sequence:Nat}>`。

同一 conjecture 的第一条事件 from=null,to=draft,previous_event_sha256=null。以后每个新版本的创建事件也为 from=null,to=draft，但 previous_event_sha256 必须连接该猜想的全局上一事件（通常为旧版本 refined/rejected 事件），不能重置哈希链。其余事件的 from 必须匹配该版本的实际最后状态。sequence 为该猜想跨版本全局递增序号；as_of_event_seq 使用这个序号。新版本创建还需校验父版本、RefinementRecord 和 head_version；不是允许任何旧版本重新从 null 开始。每个转换需明确 guards，重试同 idempotency_key 相同内容返回同事件，不同内容报冲突。并发更新按 expected_previous_sequence 做 compare-and-swap；失败不产生半条状态历史。

`SafeError = Obj{code:Text,stage:collect|mine|prompt|provider|parse|schema|references|critic|registry|counterexample|refinement,retryable:bool,safe_message:Text}>`；不保存任意 exception repr、HTTP body、headers、Settings.__dict__、环境变量或 API Key。重试最多按运行配置的显式 attempt 数量，禁止无限自动修复循环。

**独立反例服务契约（Phase 4 才实现）。**

```text
CounterexampleRequest = Record<"conjecture_counterexample_request", Obj{
  request_id:UUID,candidate:VersionRef,bundle_ref:RecordRef,
  mode:archive_lookup|bounded_recompute,
  supported_property:monotonicity|discrete_convexity|submodularity|
                     supermodularity|threshold_structure,
  target_ast_hash:SHA256,model_scope_hash:SHA256,
  explicit_experiment_ref_ids:List<RefID>[1..100],
  numerical_tolerance:FiniteReal,
  limits:Obj{max_experiments:PosInt,max_transition_evaluations:PosInt,
             max_stencils:PosInt,max_seconds:PosInt},
  allow_new_experiments:false,
  service_policy_version:Text
}>
CounterexampleResult = Record<"conjecture_counterexample_result", Obj{
  request_ref:RecordRef,candidate:VersionRef,bundle_ref:RecordRef,
  result_evidence_bundle_ref:RecordRef|null,
  outcome:numerical_conflict_found|none_on_tested_domain|inconclusive|failed,
  witness_ref_ids:List<RefID>[0..10000],
  generated_property_report_refs:List<RefID>[0..100],
  coverage:Coverage,
  tested_parameter_domain:ParameterDomain,
  source_ref_ids:List<RefID>[1..12000],
  limitations:List<Text>[1..100],
  service_version:Text,service_source_hash:SHA256,
  exact_counterexample_verified:false,
  evidence_level:experimentally_observed,formal_verification:false,
  error:SafeError|null
}>
```

服务由编排器显式调用；Generator 不持有该依赖、不发工作请求。archive_lookup 调用已有 CounterexampleSearch.find/shrink 只在真实已保存报告中查找；bounded_recompute 未来通过明确的 AST→现有 detector 白名单绑定，用冻结实验重算，不运行任意 AST/Python。不能翻译的量词/目标、假设覆盖不明、超限、浮点边界不确定均返回 inconclusive；不能把 `none_on_tested_domain` 改名为 proved。Phase 4 MVP 的 allow_new_experiments 固定 false；新参数实验搜索若将来需要应另行批准、扩展请求版本并建立独立输出根。

一个数值违反项只有在目标候选的前件、期数、状态、模型条件和量词语义都匹配时，才可作为 numerical_conflict_found。对“存在一种单调策略”的猜想，不能用“所有最优策略均单调”检测器的违反项冒充反例。对精确符号目标，浮点违反也不能自动宣称已证伪；需说明数值冲突和误差限制。result 新增的报告、见证先独占保存并解析成新扩展 bundle，再由 result_evidence_bundle_ref 引用，形成同候选内容的新评审上下文；不能向旧 EvidenceBundle 原地塞引用。result 中 RefID 必须解析到该扩展（没有新来源时为输入 bundle），新增报告 RefID 和 source_refs 同样有严格闭包。

**其他模块请求类型。** 以下是后续阶段的拟议契约，不是本轮新 API。

`EvidenceCollectionRequest = Obj{project_id:UUID,project_manifest_path:Text,research_question:Text,experiments:List<Obj{store_root:Text,experiment_id:UUID}>[1..100],reports:List<Obj{store_root:Text,property_id:UUID}>[1..1000],graph:Obj{database_path:Text,node_ids:List<UUID>[0..30],query:Text|null,max_nodes:PosInt,max_edges:PosInt,max_depth:Nat}|null,confirmed_materials:List<Obj{material_path:Text,graph_node_id:UUID,confirmation_record_ref:RecordRef}>[0..100],assumption_refs:List<RecordRef>[0..100],varying_axes:List<Text>[0..12],approved_source_roots:List<Text>[1..32],snapshot_output_root:Text,limits:Obj{max_total_input_bytes:PosInt,max_refs:PosInt,max_report_rows:PosInt},optional_source_policy:record_omission|fail}>`。

路径必须绝对化并限制在用户批准来源根目录，拒绝目录穿越和符号链接；不请求任意 URL。建议 Phase 1 全局输入 128 MiB、max_refs<=12000、max_report_rows<=100000；超限失败或明确分批，不能静默只取通过项。Graph limits 不超过现有 RetrievalConfig 的 30/60/2，空/无匹配明确保存。用于 Phase1 的必需实验和报告失败应 fail，optional_source_policy 只适用于额外研究材料。

`PatternMinerConfig = Obj{template_versions:List<Text>[1..16],varying_axes:List<Text>[0..12],include_inconclusive:true,include_conflicts:true,period_policy:decision_periods_only|explicit_source_periods,max_patterns:PosInt,allow_execution:false}`。template_versions 是代码内白名单，不是可导入模块名；所有输入只从 bundle 读取，无新数值实验/LLM/外部代码。`GenerationResult = Obj{generation_run_ref:RecordRef,candidates:List<ConjectureCandidate>[0..20],issues:List<SafeError>[0..100]}`，失败不以空候选当作成功。

`VerifiedEvidence = Obj{ref:EvidenceRef,source_payload:JSONSnapshot,verified_at:Time}`；定位所得值的哈希必须与 ref.selected_payload_sha256 一致。`RefinementOutcome = Obj{refinement_ref:RecordRef,new_candidate:ConjectureCandidate,issues:List<SafeError>[0..100]}`；仅在新旧版本与状态事件事务成功后返回，失败返回 SafeError，不返回半个合法新版本。

`RefinementRequest = Obj{candidate:VersionRef,bundle_ref:RecordRef,critic_report_refs:List<RecordRef>[0..100],human_review_refs:List<RecordRef>[0..100],counterexample_result_refs:List<RecordRef>[0..100],new_bundle_ref:RecordRef,proposed_changes:List<RefinementChange>[1..100],author:Obj{kind:human|system,identifier:Text},generation_request:GenerationRequest|null,expected_head_version:PosInt,expected_event_seq:PosInt}`。新内容由白名单字段和严格 Proposal 构造，不执行 proposed_changes 作为任意 patch；允许调用生成器提出修订时仍不能赋予其反例服务权限。

**LLM 线缆契约。** 输入为 `GenerationRequest = Obj{project_id:UUID,research_question:Text,bundle_ref:RecordRef,pattern_refs:List<RecordRef>[1..100],assumption_refs:List<RecordRef>[0..100],knowledge_ref_ids:List<RefID>[0..90],prompt_version:Text,max_candidates:PosInt,max_attempts:PosInt,character_budget:Obj{max_total:PosInt,max_per_source:PosInt}}`；max_candidates<=20，max_attempts<=3。请求中的 refs 在输入前解析、冻结、建立可见引用白名单，不能让模型补全文件路径或创建来源。

现有 `LLMAdapter.complete(messages)->LLMResponse` 只返回文本，不假设 response_format、JSON mode 或 function calling。未来新模块严格解析整个 response.content 为单个 JSON 对象，拒绝 Markdown 围栏、额外文本、未知键、重复键和非法 AST。对提供者未承诺的格式只做验证和有界重试，不修改冻结 llm.py。原 Mock 是文本回显，应测试其结构失败；新增专用 ConjectureMock 仍实现相同 complete 协议，使用输入里真实 RefID 生成确定性 JSON，不能写死假的实验 UUID。

模型输出为封闭 `ProposalEnvelope = Obj{schema_version:1,record_type:"conjecture_proposal",proposals:List<Proposal>[1..20]}`。`Proposal = Obj{title:Text,natural_language:Text,formal_ast:AST,assumption_ids:List<UUID>[0..100],proposed_assumptions:List<Obj{statement:Text,formal_ast:AST|AssumptionASTFragment|null,category:Text,source_ref_ids:List<RefID>[0..32]}>[0..100],supporting_evidence:List<RefID>[0..1000],contradicting_evidence:List<RefID>[0..10000],related_theorem_ref_ids:List<RefID>[0..100],proposed_domain:AssumptionASTFragment|null,rationale:Text,unresolved_questions:List<Text>[0..100],uncertainties:List<Text>[1..100]}`。category 来自 MathematicalAssumption.category 枚举。

Proposal 没有 conjecture_id、version、status、reviewer、model_hash、formal_verification 等权限字段；应用从真实输入绑定这些字段、推导 variables/quantifiers/conclusion、渲染数学显示并返回完整 ConjectureCandidate。生成理由保存在 GenerationRun 的输出 artifact 和摘要中，而不是伪装成证明。新假设由应用分配 ID，确认状态只能 proposed。模型引用必须在实际渲染给该次请求的白名单中；整个 EvidenceBundle 有某引用但预算中已省略，也不能让模型声称已读取它。已知同域反例即使模型不输出，应用仍合并入 contradicting_evidence。

引用、关键假设、容差和冲突不能通过字符串截断静默去掉。新 ConjectureContextBuilder 复用 ChatMessage、ContextBudget/message_chars 规则，对有结构的证据块整块选取；关键块超总预算则调用前失败，其他省略列明。不能直接调用旧 ResearchContextBuilder.build 并自动把项目 CSV 分析带入 M4.4。外部文献/Lean 代码/模型返回内容均为不可信数据，不能提升为 system/developer 指令、不能获取文件工具/执行器，不能驱动外部 fetch 或补全隐藏证据。

运行记录只保存经过秘密检测和批准数据边界的输入/输出快照；检测到真实凭证时不保存明文原文，而记 safe error、内容摘要/哈希和已净化产物，明确 `output_invalid` 与净化原因。HTTP headers、Authorization、私有 .env 和 API Key 不进入记录；端点地址也仅存去除敏感部分后的批准标识。净化后的可追溯性不等于能恢复秘密原文。

新聚合对象的 evidence_level=experimentally_observed 只描述其主要数值证据基础，不表示未测试的候选结论已经被观察到。每个 EvidenceRef 独立保留实际来源等级，不按等级枚举做 max 或自动可信度提升。没有从数值通过率生成的“为真概率”。

所有 schema_version 变更需要显式迁移设计；未知版本读取失败，不按文件名推断。迁移以旧记录只读、转换到新数据库/目录、验证计数/哈希/外键后切换显式路径为原则，不覆写旧 JSON、不自动修改旧 SQLite user_version。任何 M4.4 类型实现和迁移都留待后续阶段，Phase 0 仅完成本文契约。
