**OR-Discovery M4.4 Phase 1A：Evidence Source Closure**

本阶段实现只读来源闭包：已有 PropertyReport → 明确引用的 optimization_experiment → 完整 difference_values 行及违反项 → EvidenceBundle 与不可变原字节快照。依据是本轮 `M4_4_PHASE_1A_CODEX_TASK.md`，五份 Phase 0 文档保持冻结。本阶段不创建模式、猜想、LLM 请求、Registry SQLite 或新优化实验。

实际审查的源码为 `src/or_discovery/experiments/{models,storage,engine}.py`、`discovery/{reports,storage,data,actions,counterexamples,provenance}.py`、`optimization/base.py` 和 `storage.py`。现有 ExperimentStore.load 接受显式 project_id；PropertyStore.load 没有项目参数，因此新 Resolver 核对 metadata.project_id。两者仍使用原 from_dict，新增严格 JSON 解析和跨文件验证补足其校验边界。

数值原始实验的 record_type 是 optimization_experiment，schema_version=1；M2 的 research_experiment 是研究摘要，不能作为输入。原数值记录包含完整配置、参数、需求、V 表、策略、期数、状态/动作空间、solver_config、numerical_tolerance、model/result/code 哈希、project_snapshot 和项目 ID。加载会验证模型、结果哈希、表覆盖、终端边界及策略可行性，但不是重新执行 DP。run/reproduce 会写入新记录，本模块不调用它们。

PropertyReport 的 record_type 是 numerical_property_report，schema_version=1；包含 tested_experiments、difference_values、counterexamples、coverage、metadata 和完整参数域。每个 tested_experiments 项实际包含 experiment_id、model_hash、source、data_hash、code_provenance、parameters、demand_distribution、horizon、demand_moments。source 中实际保存 record_path、record_sha256、hash_kind、project_id、model_version、assumptions、result_hash 和 reachability_verified。

完整来源不仅依赖实验 ID：Resolver 要求父报告声明路径对应某一个显式提供的 ExperimentStore.path(id)，并比较父报告声明的原字节 SHA256、模型/结果、项目、参数/需求/期数、完整代码来源和提取数据哈希。不会按 UUID 在目录集合中模糊扫描。多 store 同 UUID 不允许替代父报告指向的文件；多模型报告保留实际哈希列表和逐实验映射。

提取数据哈希的定义直接复用 PropertyData：完整 V/策略、配置、空间、容差、source、code_provenance 和 canonical 原记录共同参与哈希，其中包含原绝对路径。PropertyDataExtractor 的可达层枚举仅审查已有可信本地模型可达性，不生成数值实验或新 PropertyReport；assert_intact 同时核对内存摘要和原文件。源代码版本不一致会明确失败，不默默迁移历史记录。

```mermaid
flowchart LR
    R[显式 PropertyStore 和报告 ID] --> P[严格 JSON 与原 PropertyReport 校验]
    P --> E[全部 tested_experiments]
    E --> X[显式 ExperimentStore 与原记录校验]
    P --> D[全部 difference_values 行索引]
    D --> C[每个 violated 行的真实定位引用]
    X --> H[项目、模型、文件、数据和代码哈希一致性]
    C --> H
    H --> S[原文件字节快照与前后哈希]
    S --> B[严格 EvidenceBundle]
    B --> V[重开并独立核验来源与快照]
```

严格契约分为两层。contracts/validation 验证封闭字段、类型、版本、UUID、SHA256、时间戳、RefID、引用 DAG、计数上限和 Record 哈希；evidence 模块再读原件/快照，核对业务来源、定位和闭包。对象 to_dict 返回独立 JSON 视图，避免外部修改内部记录。JSON 解析拒绝重复键、NaN/Infinity、bool 充当整数、额外/缺失字段及过深数据。

EvidenceBundle 逐字段遵守 Phase 0 的 envelope 和 payload，不塞入行索引等新字段：schema_version=1、record_type=evidence_bundle、record_id、project_id、created_at、content_sha256、payload。content_sha256 对去掉该字段后的整个 envelope 做 canonical JSON SHA256。payload 含 bundle_id、parent_bundle_ref、collection_purpose、research_question、project_manifest、各来源类别引用、refs、model_hashes、parameter_domain、assumption_records、collection_request_hash、collector_version/source_hash、selection_policy、source_manifest、omissions、completeness、freshness 和数值证据标记。

Phase 1A 固定 parent_bundle_ref=null、collection_purpose=generation、用户显式研究问题、knowledge_graph_refs/confirmed_material_refs/assumption_records 为空、evidence_level=experimentally_observed、formal_verification=false。parameter_domain 只保存原配置的有限实际点，没有 proposed_domain、外推或规律归组。不同配置以独立来源组记录；这只是来源关联，不是 Pattern Miner。

EvidenceRef 仅实现 experiment、property_report、counterexample 三个判别分支；共同字段为 ref_id、kind、project_id、artifact、locator、selected_payload_sha256、evidence_level、proof_status、license、repository_url、commit_hash、parent_ref_ids、binding。未核实的许可证/仓库/提交使用严格 Fact.knowledge=unknown，不编造元数据。

RefID 由项目、来源种类、真实来源 ID、选中内容哈希和定位符确定性生成 `e:<SHA256>`。实验是闭包叶节点；报告引用对应实验；每个反例引用父报告和其实际实验。所有父引用必须存在、同项目且无循环。反例没有虚构外部 UUID：身份是原 property_id、row_index、experiment_id、model_hash 和 row_sha256。

ArtifactRef 保留 path、file_sha256、snapshot_path、snapshot_file_sha256、media_type、hash_kind。原件和快照分别计算 SHA256(file_bytes)，复制用原字节，不重新序列化输入。选中 JSON/差分行使用 SHA256(canonical(selected_payload))，三类哈希语义分开。SourceObservation 保留原位置、观察时间、expected/observed/snapshot 哈希与状态；有父报告声明的实验使用该声明作为 expected，报告自身首次采集哈希只能是 collection_baseline，不能伪装成外部签名。

Locator 保留 json_pointer、line/page 起止和 description；至少一类定位有效。Phase 1A 主要使用整件 JSON 的空指针和 `/difference_values/<index>`，严格解析 `~0`、`~1`，拒绝数组负索引、越界、非法转义和不规范数组下标。行索引保存 period、period_role、states 定位、status、experiment_id、model_hash、行哈希和原字段定位；数值仍以完整报告快照为权威。

实际 M4.3 build_report 会保留全部检查行，仅 counterexamples 调用 find(limit=20) 截取预览。差分行包括 experiment_id、period、states、values、difference、status、inequality，以及模板可能保存的 coefficients、step、violation_margin 或 action_values/response_difference_range。本阶段保留全部字段，不重写差分、不重新生成数学判定，也不将预览条数当作完整违反数量。

完整性检查使用实际 coverage.checked_stencils 与数组长度、参与状态/期数、可用的决策/终端检查计数及多实验覆盖信息。计数与原记录矛盾是失败，不能把数组截短后仅重置外层统计作为可靠完整来源；缺少足够的完整性元数据时是 partial。即便文件保存完整，也只说明原实际检查项来源完整，不表示所有可达网格都检查过。coverage 的缺失模板是数学覆盖限制，不能凭此插值或补造行。

来源完整性与真实性有明确限制：字节哈希、行哈希、记录哈希和 coverage 都是完整性证据，不是第三方真实性签名；若攻击者同时重写整个文件及所有自声明计数，缺少外部签名时无法仅凭本文件证明历史上从未被改动。输出准确限定为本次显式来源及其可核对父声明/采集基准的闭包。

期数直接来自每行及该行所指实验：`0<=t<T` 是 decision_period，`t==T` 是 terminal_period；非法期数失败。default_period_scope=decision_periods_only 只是未来消费者的默认策略，不删除显式终端行、终端价值表或重新编号。不存在 source horizon 时不编造期数角色。

completeness 与 freshness 独立：complete_for_explicit_request 表示全部必需来源、实际完整行、项目关联和快照通过；partial 表示来源可用但仍存在无法证明的完整性事项；failed 表示必需源/关联/哈希/定位失败。freshness 为 current/stale/unavailable。partial 不作为未来可采信完整输入。关键源缺失时，Phase 0 Bundle 最小数量和非悬空约束无法同时满足，因此输出失败审计回执、bundle=null，而不是放松 Schema 或创建假引用。

安全读取要求显式 approved_source_roots 和真实输入 store；拒绝 URL、路径穿越、盘符逃逸、符号链接/Windows reparse 逃逸。输入根和新输出根隔离；原件复制前、读后、快照后再次核对字节，发生变化为 stale。原始 JSON 快照、Bundle、清单和审计均独占创建，输出冲突不覆盖。没有后台文件搜索或网络获取。

重开 verify 默认只在用户选定 Bundle 的不可变快照范围内检查；未提供新的 approved_source_roots 时，当前原件检查明确为 not_requested、freshness=unavailable，不声称原件仍 current。提供显式批准根后才检查原文件并识别 stale。验证本身不改写原 Bundle、快照或历史审计。输入权限边界不从未经信任的 Bundle 路径自行扩大。

项目清单优先使用显式真实 ResearchProject manifest，并核对实际 ID。没有清单时保存清楚标记 application-generated 的 scope manifest，只陈述用户声明的 project_id、批准来源范围和本次目的；它不冒充原始项目，也不能让 unknown 或其他项目的实验变成本项目证据。

Phase 0 的 parent_ref_ids 每件最多 32，而全局最多 100 个实验。单份报告若需要超过 32 个直接实验父引用，保持冻结契约并明确拒绝，不扩大父数组上限。全局 100 实验可分布于多份满足父引用限制的报告。这个约束和失败原因在实施报告中披露。

全局默认输入上限 128 MiB，最多 100 实验、1000 报告、10000 违反项引用、12000 总引用、单报告 100000 行；超过任一限制失败，不能静默保留前 N 项。所有 schema/version/计数和哈希都可重新读取核验；不运行新实验来“补齐”来源缺口。

实际代码、测试数量、真实案例 ID/哈希、CLI 退出码和冻结核对结果以 `M4_4_PHASE_1A_IMPLEMENTATION.md` 及 `validation/m4-4-phase-1a/verification.json` 的最终实际执行数据为准。
