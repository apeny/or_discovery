# M4.8.1：集成边界

## 权威来源

独立 Task Ledger 只负责运行事件和执行投影。数学状态仍来自原 Registry；正式核验仍来自原 M4.5/M4.6 服务及完整绑定的 Attestation。JSON/Markdown 报告是账本视图，不是新的权威数据库。

| 阶段 | 读取/调用的真实接口 | 必须保留的绑定 |
| --- | --- | --- |
| 输入与来源 | storage.read_project、SourcePolicy | 项目、原路径、字节 SHA256、大小、独占输出位置 |
| 实验与检测 | ExperimentRecord.from_dict、ExperimentEngine.run；PropertyStore.read、PropertyDataExtractor、现有 detector | experiment_id、model_hash、完整配置、报告及实际源实验 |
| 证据与模式 | EvidenceClosureService.revalidate/collect；MathematicalPatternMiner.save | bundle、原文件及快照哈希、有限测试域、规则版本 |
| 生成与结构校验 | ConjectureWorkflow.generate；ConjectureRegistry.get_run/events/get_candidate | 原 GenerationRun、候选版本/内容哈希、原状态事件；仅离线 Mock |
| Critic/反例/修订 | ConjectureCritic.evaluate；ExistingRegistry.snapshot；refinement.analysis.verify_search | 最新 Critic、原版本、真实搜索结果、完整反例及原 lineage |
| 人工审查 | 原 human_review 记录只读引用；任务级 human_action 独立审计 | 任务本地身份声明、对象哈希、操作类型/结果；不制造原审批 |
| 证明准备 | ProofReadinessValidator、ProofPreparationService.prepare、load_package | 原授权指纹、readiness、包哈希、精确 AST 和假设 |
| 本地交接/返回 | ProofExecutionService.dispatch/receive、load_job/read_response | Job ID、request hash、package/candidate/project 绑定、READY 协议 |
| Lean 核验 | ProofExecutionService.collect、check_attestation、show_attestation | 原 attempt/log/proof/driver、包/候选/假设/环境绑定；fixture 不升级真实任务 |
| Dossier | ResearchDossierService.inspect/export/verify | manifest、hashes、source_fingerprint、原来源、当前授权检查状态 |

## 新增运行边界

使用 `python -m or_discovery.task_runs` 创建受管任务和运行已审查操作，所有任务必须声明 workflow profile。包装器先提交步骤/输入/输出预留位置，再调用现有服务，独占写入完成标记，最后在账本事务内追加结果和产物引用。原 CLI 保留，直接使用旧入口不会被事后冒称为本次 TaskRun 执行；已有历史记录以 `observed_existing_record` 标记关联，不伪造原执行时间或持续时间。

SQLite 使用独立账本，显式初始化，不打开原 Registry 进行迁移。事件追加与状态投影在同一事务中提交；幂等请求由唯一键保护；投影可重放核对。记录 config/environment 指纹，不导出进程环境、密钥或原始异常。

工作流采用有界依赖图：必需/可选/不适用步骤显式声明；分支通过独立依赖与明确跳过表示。可选跳过要有原因和事件；未执行的数学阶段不会自动补成成功。

## 中断和文件一致性

- 记录本机/进程创建身份及租约。运行中或身份无法确认时不得因心跳过期就直接判定中断。
- 完成标记在文件独占写入和哈希后发布；恢复重新核对原输入、产物及服务权威，不执行文件内命令。
- 崩溃留下的未登记文件列为孤立产物，不自动当作成功。
- dispatch 恢复必须先检查该尝试的预留目录和原 Job/请求绑定；不会自动再 dispatch。存在不完整或多个 Job 时转人工。
- 重试产生新的 StepRun 和输出目录，保留旧失败。safe_retry、inspect_before_retry、manual_only、never_retry 分开处理。
- 最终报告使用明确的账本序号/事件哈希快照与文件清单，避免“报告哈希包含事件、事件又包含报告”的自引用循环。

最终归档协议：先持久化 finalization 尝试与新目录预留，再在短 SQLite 写事务内构建完成事件和终态投影，独占写入五份报告文件，最后追加 report_published 及文件引用，与投影一起提交。报告明确绑定 publication 之前的 as_of 序号/事件哈希；publication 事件绑定报告文件哈希，不进入被它自己哈希的报告前缀。数据库提交前进程终止会保留可识别的孤立文件，而不会把任务记成 completed。只读导出的中间报告是明确的 as_of 视图，不能替代终态与归档登记。

## 冻结边界

不修改任何 M1–M4.7 文件、根 CLI、配置和依赖声明，不新增原生 Agent 或付费调用。若包装无法安全实现某项调用，明确记录 unsupported/blocked，不突破原数学门禁。
