# M4.8.1：现有能力审查

本审查依据实际源码、恢复/事务测试和 M4.7 原始验收记录。Phase 0 文档中的状态枚举不是生产实现清单。全量基线结果由本目录 baseline.json 和 baseline-tests.log 记录，冻结基准是提交 97ec1e46247a35d6d700b6a1c6d7c8fd35749886。

## 已经实际实现

| 能力 | 实际接口与存储 | 现有限制 |
| --- | --- | --- |
| 项目与 CSV 研究 | storage.read_project、workflow.run_research；ResearchRecord v1 JSON | 单次 Mock 工作流，不存在全局 task_run_id |
| 多轮研究记忆 | ResearchMemory.create_session/load_session/turns/save_turn；独占 JSON | 有 session 文件锁；中断遗留锁需要人工检查，没有全局租约恢复 |
| 数值实验 | ExperimentEngine.run/reproduce/export；ExperimentStore；完整 optimization_experiment JSON | 与 M2 同名实验摘要不同；未知项目不能编造归属；失败不一定有完成记录 |
| 数学性质与反例 | PropertyStore.read、PropertyReport.from_dict、CounterexampleSearch.find/shrink | 证据为 experimentally_observed；报告反例预览只保存前 20 项，完整违反行仍在 difference_values |
| Library Hub 与 KG | LibraryRegistry.get/search；GraphStore 的项目限定只读查询 | 图关系和静态 Lean 索引不构成证明；不允许正式定理自动升级 |
| 来源闭包、模式与生成 | EvidenceClosureService.revalidate/collect、MathematicalPatternMiner.save、ConjectureWorkflow.generate | 真实传输被阻止，Mock/离线替身可用；生成最高 schema_validated |
| 猜想 Registry | ConjectureRegistry.events/get_candidate/get_run；独立 SQLite schema v1 | 生产事件边仅 draft/generated/schema_validated；无 outcome 的生成返回 interrupted 是局部推断，不是进程死亡检测 |
| Critic 与人工测试审查 | ReviewRegistry schema v2、ReviewService.critic/decide；事务、幂等与事件链 | 人工接受仅 review_for_testing；没有完整 Phase 0 proof_handoff 人工批准写入工作流 |
| 修订版本 | RefinementRegistry 的独占 JSON overlay、commit/history/current | 保留旧版本和全局事件 lineage，不自动继承批准 |
| Proof readiness 与包核验 | ProofReadinessValidator、load_package、authorization_snapshot；9 文件包 | 需要真实完整授权；真实研究样例仍 blocked；不把 Prop 声明当证明 |
| 本地证明交接 | ProofExecutionService.dispatch/receive/collect；request、READY、response、collection、attempt 文件 | transport=local_file_spool_v1；不执行原生 Danus/Archon；没有跨任务统一恢复账本 |
| 固定 Lean 核验 | ProofVerifier.verify、check_attestation、show_attestation | 既有可信内核、精确目标、公理和哈希绑定；受限 core tactic 白名单，不接受任意代码 |
| Research Dossier | ResearchDossierService.inspect/export/verify；manifest、hashes、快照和字节归档 | current 与 snapshot-only 不同；研究讨论模式不授予 handoff 批准；formal_verification=false |

## 仅有设计文档

CONJECTURE_LIFECYCLE.md 和 CONJECTURE_DATA_CONTRACT.md 规定了完整目标状态机、量词与审查契约。实际代码按阶段实现：不能把 Phase 0 的 queued_for_counterexample、counterexample_tested、approved_for_proof_handoff 等设计边直接声称为当前生产 Registry 的通用可写状态。M4.5 能校验完整授权快照，不表示已有生产界面可以创造该授权。

## 仅在测试夹具中实现

完整 proof_handoff 审批链使用 SnapshotRegistry 明确标记 fixture_only 的隔离快照。M4.7 acceptance.json 的内核成功为 isolated_test_fixture，research_formal_verification=false；错误证明为 proof_compile_failed。现有测试覆盖真实内核调用，不是伪造 success 字段，但其结果不能提升真实研究任务。

## 依赖人工操作

研究者选择外部工具、提交材料、取回 Lean 文件及原有审查决定依赖人工。原 ReviewService 中身份为 local_assertion；并非身份认证或数字签名。M4.6 的本地 dispatch 只发布文件请求，不能记录成“已执行 Danus/Archon”。M4.7 的三个真实 Dossier 没有精确定义/交接批准，仍为 research_only。

## 尚未实现

- 跨 M1–M4.7 的唯一 TaskRun、步骤级尝试、全局事件链及三个独立状态轴。
- 基于实际进程身份/租约的中断确认、孤立文件核对、恢复完成协议及 dispatch 去重恢复。
- 任务级可独立核验的最终报告与统一 CLI/健康检查。
- 原生 Danus/Archon 自动执行、真实研究候选的已验证证明：不属于 M4.8 新增能力。

## 已核对的真实记录与测试

- M4.7 acceptance.json：单调性 v1、v2、次模性 v1；同项目 85720e4a-767f-4ea2-9688-a336ab0b6e75；三个 Dossier 均 current、research_only、未证明。
- M4.7 manual-return-jobs：内核成功与编译失败的原 request、receipt/response、collection、attempt、Attestation，不修改原件。
- test_conjecture_generation：重启恢复及 KeyboardInterrupt 后局部 interrupted。
- test_conjecture_review_guards：并发审查、事务回滚、最新审批和跨项目拒绝。
- test_proof_execution_native、test_research_dossier_native：原 Lean 内核成功/失败与 fixture 隔离。
- test_research_dossier、test_research_dossier_materials：当前授权与离线快照区分、篡改、全部反例、版本隔离。

审查结论：可以新增独立追踪包装层，不需要修改冻结数学逻辑、根 CLI、配置或依赖。
