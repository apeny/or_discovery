# M4.8 开发检查点（不是最终验收结论）

已完成 M4.8.1 源码审查，baseline.json：736 项、734 通过、2 跳过；冻结 3923 文件；基准 97ec1e46247a35d6d700b6a1c6d7c8fd35749886。不得提交/推送 Git，不得修改 M1–M4.7。没有使用子 Agent。

已新增 task_runs 包：models.py、events.py、ledger.py、steps.py、artifacts.py、adapters.py、operations.py、recovery.py、__init__.py。TaskLedger.initialize 显式建新 SQLite，事件/命令/identity 只能追加，投影由事件重放；所有操作以 project_id/task_run_id 定位。TaskRunner.run 用白名单操作调用原服务，先记步骤/输入/预留路径，再写独占完成标记，最后事务登记产物与来源观察。Artifact 是文件哈希引用，SourceObservation 保留真实记录及严格绑定。只有 proof_collection 经原 check_attestation/show_attestation 完整绑定才可能表示研究核验；fixture 永不升级真实研究。

阶段 2：13 项账本测试通过（phase-2-tests-02.log）。阶段 3：11 项真实记录适配测试通过（phase-3-tests-01.log）。阶段 4：9 项恢复测试已写，首次有 Windows 短/长路径别名失败，现已在 normalized_parameters 修复，正在跑联合恢复/账本/适配器测试，见 phase-4-tests-02.log。受控子进程 tests/task_run_worker.py 用 read_pause / dispatch_pause 模式；父进程只终止自己的子进程。原 Job 复用测试已通过；不得在恢复中再次调用 dispatch。

仍待完成（必须持续开发至完成）：report.py 的五文件报告与终态原子归档、cli.py / __main__.py 的独立入口、health.py 的默认只读检查、更多服务端口实际数值/Mock/Lean 回归测试、T01–T14 持久化验收（真实三个 M4.7 Dossier、明确 TEST_ONLY 的新 Job 和 Lean 成功/失败、真实 kill/restart/重试/幂等/篡改/隔离）、阶段测试日志/机器记录、最后一次全量 unittest、freeze-check.json、verification.json、M4_8_IMPLEMENTATION.md。不得开始 M4.9。

报告协议见 integration-map.md。建议 Reporter.finalize 先 begin finalization 步骤，再在短数据库事务里追加计划中的 step_completed/task_finished，写五个 as_of 报告，追加 report_published，最后提交；文件失败回滚 DB、保留新文件供人工/恢复核对。TaskLedger.verify 应进一步校验所有完成标记、最终报告 publication 绑定以及终态必需步骤；报告不是权威状态来源。

实现时还应补强：所有阶段（含 task_created）profile 支持、终态强制归档检查、健康只读、safe retry 不能升级 manual_only、部分写入输出的安全错误保留、来源路径在调用旧服务前做批准根目录校验、多证明 Job/不同候选时形式状态不能被单个成功泛化。当前 observations/records.inspect 明确是 observed_existing_record，不是重新运行历史数学计算。直接旧 CLI 不会被伪称已埋点；新受管任务必须走新入口/包装器。
