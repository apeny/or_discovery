# M4.8 — End-to-End Task Ledger & Observability

本次新增独立任务入口与事件账本，保留 M1–M4.7 的数学算法、审批门禁、CLI、配置、依赖和历史结果。任务执行、数学研究、形式化验证分别展示；执行完成不表示数学结论成立。

最终完整回归 796 项：794 通过、2 项可选依赖跳过、0 失败；T01–T14 全部通过。机器权威结果为 [verification.json](validation/m4-8/verification.json)，历史基线为 [baseline.json](validation/m4-8/baseline.json)。

## 1. 实际审查与复用

开发前实际读取源码、接口签名、测试及原有成功/失败记录，运行旧全量测试后才开始新增业务代码。

- [existing-capabilities.md](validation/m4-8/existing-capabilities.md)：区分已实现、仅设计、夹具、人工和尚未实现。
- [audit-findings.json](validation/m4-8/audit-findings.json)：50 份实际源码和测试文件、SHA256、真实接口。
- [audit-real-records.json](validation/m4-8/audit-real-records.json)：三份真实 Dossier 和两份原有证明回收结果的只读核验。
- [integration-map.md](validation/m4-8/integration-map.md)：适配器边界及原服务调用关系。

M4.4 Phase 0 生命周期不是完整生产实现；真实三份 Dossier 均为 `research_only`，readiness 仍 blocked。完整的证明交接审批与 Lean 成功案例存在于明确隔离的测试材料。本次不创建真实数学审批、正式定理或 KG 节点。

```mermaid
flowchart TD
  CLI[独立 task_runs CLI / Python API] --> Runner[TaskRunner 服务边界]
  Runner --> Ledger[SQLite 追加事件 + 原子状态投影]
  Runner --> Existing[原实验 / 检测 / 生成 / Critic 服务]
  Runner --> Handoff[原 ProofPackage / 人工文件交接 / Lean 核验]
  Runner --> Dossier[原 M4.7 Dossier 导出与核验]
  Inspector[RecordInspector 只读来源绑定] --> Existing
  Inspector --> Handoff
  Inspector --> Dossier
  Ledger --> Recovery[进程身份 / 中断 / 孤立产物核对]
  Ledger --> Report[五文件报告 + 发布事件]
  Report --> Verify[重放事件 / 来源门禁 / SHA256 核验]
  Health[默认只读健康检查] --> Environment[环境 / 模块 / SQLite / 固定工具链]
```

没有原生 Danus/Archon 自动调用；dispatch 是既有本地文件交接。新运行生成固定 Mock 输出，不接受任意模型调用参数。

## 2. 数据模型与 SQLite

新数据库默认 `.or-discovery/task-runs.sqlite3`，必须显式 `init`；验收使用单独账本。现有 Registry、Knowledge Graph、ResearchMemory 数据库不迁移、不改写。

| 表 | 字段与职责 |
| --- | --- |
| `schema_migrations` | `version`、`script_sha256`；固定 v1 建表脚本指纹 |
| `task_runs` | `task_run_id`、`project_id`、`creation_key`、`request_sha256`、`last_sequence`、`last_hash`、`projection_json`；项目内创建幂等与可重建投影 |
| `task_events` | `task_run_id`、`sequence`、`event_id`、`event_sha256`、`event_json`；任务内连续序号与前向 SHA256 链 |
| `commands` | `task_run_id`、`idempotency_key`、`request_sha256`、`result_json`；重复请求复用原结果，内容不同则拒绝 |
| `identities` | `identity`、`kind`、`task_run_id`；全局 ID 唯一 |

事件、命令、身份和迁移表有 UPDATE/DELETE 拒绝触发器。写事务使用 `BEGIN IMMEDIATE`，事件与状态投影同一事务提交；读取连接 `mode=ro` + `query_only`。SQLite 完整性、外键、事件哈希和投影重放分别检查。哈希链不是数字签名，不能抵御拥有全部本地写权限的攻击者重写历史。

所有数据对象为闭合 v1 JSON 契约，拒绝额外字段、错误布尔/数值、无时区时间和凭据。包括任务书全部必需字段：

- `TaskRun`：身份、项目、研究目标、时间、三条状态轴、工作流、输入输出、步骤、候选、Job、Dossier、版本及指纹、事件头；另有 `fixture_only`、`io_policy`、源码文件指纹、只读来源观察、报告引用、未解决问题和归档状态。
- `StepRun`：阶段、真实模块、状态、尝试编号/父尝试、时间/耗时、输入输出及哈希、安全错误、警告、代码/配置、重试与恢复状态；另有操作名、已验证参数、执行类型、保留输出目录、进程租约、完成标记和重试原因。
- `TaskEvent`：唯一事件 ID、任务、序号、类型、步骤、操作者、时间、payload、前事件哈希和自身哈希。
- `ArtifactRef`：身份、任务、产生步骤、类型、完整路径、SHA256、大小、时间、来源、夹具标识、验证状态。

规范序列化固定排序和有限数值，记录大小、文件数和总读取字节数有上限。源码版本同时记录 Git revision 和新包文件 SHA256，避免仅凭旧提交号声称已提交新增实现。

## 3. 工作流与真实服务边界

Profile 为有向无环依赖图。20 个阶段可声明为 `required`、`optional`、`not_applicable`。不适用与可选跳过都生成真实 `step_skipped` 及原因，不能成为虚构的成功。`task_created` 可显式纳入 Profile，由创建事务执行；`finalization` 必需。

执行类型区分 `executed_operation`、`observed_existing_record`、`not_executed`。读取历史性质报告不表示重新运行旧检测器。

| 操作 | 实际复用 |
| --- | --- |
| `experiment.run` | `ExperimentEngine.run`，新独占 ExperimentStore |
| `property.detect` | 原数据提取器与单调性、离散凸、次模、超模检测器 |
| `evidence.collect` | `EvidenceClosureService.collect` |
| `patterns.mine` | `MathematicalPatternMiner.save` |
| `conjecture.generate` | `ConjectureWorkflow.generate`，固定 Mock，新独立生成 Registry |
| `candidate.validate` | 原严格候选结构校验 |
| `critic.evaluate` | 原 Critic；需要额外假设解析器的输入明确拒绝，不猜测假设 |
| `counterexample.search` | 原 v1 搜索服务；后续版本现有结果只读验证 |
| `proof.prepare` | 原 readiness 和审批门禁，blocked 时不创建包 |
| `proof.dispatch/receive/collect` | 原本地交接、回收及独立 Lean 验证服务 |
| `dossier.export/verify` | 原 M4.7 服务及完整来源核验 |
| `records.inspect` | Registry、实验、性质、EvidenceBundle、Pattern、候选、生成记录、Critic、人工审查、状态事件、反例、项目、研究记录、对话、readiness、ProofPackage、Job、receipt、collection、Dossier、KG 节点、Library |

仅可选择闭合操作表，不接受导入路径、shell 命令、native 开关、任意 callable 或外部状态覆盖。receive/collect 仅对**本任务新创建且已登记的 Job**追加；旧 Job 只能只读观察。原模块不插桩，因此通过原 CLI 独立执行的历史操作不会自动获得 TaskRun。

## 4. 三条独立状态轴与安全边界

执行轴有 created/queued/running/waiting_for_human/blocked/interrupted/completed/completed_with_warnings/failed/cancelled。

研究轴来自实际来源：证据、数值结果、schema、Critic、限定域搜索、冲突、readiness。每个来源同时保留原始 `source_status`、候选内容哈希、事件头和授权快照指纹。任务层研究展示不更新原 Registry。

形式化轴有 not_requested/preparation_pending/package_ready/waiting_for_human/proof_received/kernel_verified/proof_failed/unsupported。只有原可信核验服务的 collection、attempt、Attestation、候选、目标、假设、ProofPackage、证明源和工具链完整绑定通过，才能支持真实 `kernel_verified`。多个未核验目标不能合并成任务级已验证。

`fixture_only` 任务的真实 Lean 成功仍不是研究证明，任务 `formal_verification=false`。真实任务拒绝夹具引用。Dossier 一直保留 `formal_verification=false`。外部 JSON 声称 completed 或 proved 没有权威性。

路径检查先验证批准根目录及原始语法，再解析和拒绝链接、私有配置、密钥、越界与输入输出重叠。Windows 长短路径别名统一规范化。项目不一致在原服务调用之前拒绝。源文件不覆盖，输出独占创建；异常只存固定安全错误码，不记录未脱敏堆栈、响应和环境。

嵌套证据请求不能扩大任务的读取范围：实验/报告根目录先按任务权限核对，Collector 的有效批准根目录由宿主任务设置，Windows 别名统一后再传给原接口。反例产物路径也先检查，再调用旧验证器。既有步骤目录冲突时不写失败文件、不冒领该目录的既有文件。

## 5. 中断、重试和人工操作

开始事件先提交，随后保留输出目录、固定输入哈希、调用原模块、写结果和 `COMPLETE.json`，验证真实引用后提交完成事件。文件系统与 SQLite 无全局事务，未登记文件始终作为孤立产物处理。

进程身份包括主机哈希、PID 和进程创建 token。活进程即使租约到期也不会判定中断；未知权限/身份要求人工核查。确认进程死亡后，中断步骤结束时间及耗时为 unknown/null，检测时间不冒充真实停止时间。

恢复不自动执行研究。已有正确完成标记可核对登记；dispatch 即使在 Job 发布后、完成标记前被终止，也先核对原请求和绑定，复用原 Job，不调用 dispatch。多个 Job 或未发布副作用要求人工检查。其他部分输出登记为 `orphan_partial_output`，不能成为成功证据。

原生验收发现 Windows 原生进程路径限制：首次驱动路径 271 字符，保留了真实失败 attempt 和 Job。新步骤目录采用 UUID 的前 16 位十六进制，完整 UUID 仍写入数据库和完成标记；独占创建处理路径冲突。dispatch 前估算驱动路径，过长时要求选择更短的新输出根目录，不发布不可用 Job。原失败任务另行失败归档，不移动、不覆盖原 Job，也不改变原 Lean 策略。

重试创建新 StepRun，保留失败和父链，要求原因。safe_retry 必须保持参数、代码和输入哈希；inspect_before_retry/manual_only 需要绑定原失败对象哈希的人工检查声明。没有自动无限重试。执行中的步骤不能被 completed、failed 或 cancelled 归档提前关闭。

人工事件记录本地身份声明、操作时间、任务、对应步骤、对象哈希、结果和意见。身份认证固定 `local_assertion`，不冒充原数学审批。人工提交进入 waiting_for_human；回收原服务验收通过后才成为 proof_received。

## 6. 最终报告协议

最终报告包含 `task-report.json`、`task-report.md`、`events.jsonl`、`artifacts.json`、`task-manifest.json`。完整保存输入、步骤、尝试、跳过、来源状态、人工事件、数学限制、输出 SHA256、三个状态轴和版本指纹。

终态与报告发布在同一个 SQLite 事务：先形成终态事件前缀，独占写五文件，再追加 `report_published`，引用 manifest 哈希和产生步骤后提交。写失败回滚终态事件，保留部分文件并登记失败，不能出现已成功但无报告的事务结果。

报告明确 `as_of_event_seq`。manifest 哈希由后续发布事件绑定，避免自身哈希循环；发布事件不在报告自身前缀内，五个视图产物由当前账本列出。`verify` 检查事件链、源文件、原权威门禁、必需阶段、完成标记、投影和报告发布绑定。中间报告不结束任务。对篡改输入可保存 failed 报告，但当前来源校验仍返回失败，不用报告掩盖完整性问题。

## 7. Windows CLI 与 Python 使用

```powershell
$py = '.\.venv\Scripts\python.exe'
$ledger = '.\validation\my-task-ledger.sqlite3'
& $py -m or_discovery.task_runs --ledger $ledger init
& $py -m or_discovery.task_runs --ledger $ledger create `
  --project-id '<existing-project-uuid>' --title '核对研究材料' `
  --question '核对明确选择的研究来源' --profile '.\workflow.json' `
  --source-root (Get-Location).Path --output-root '.\validation\my-tasks' --key 'create-001'
# 从 create 的 JSON 结果取得 task_run_id，再替换下列占位符。
& $py -m or_discovery.task_runs --ledger $ledger run `
  --project-id '<existing-project-uuid>' --task-id '<task-uuid>' `
  --step input_validation --params '.\input-parameters.json' --key 'validate-001'
& $py -m or_discovery.task_runs --ledger $ledger finish `
  --project-id '<existing-project-uuid>' --task-id '<task-uuid>' --key 'finish-001'
```

最小 `workflow.json`：

```json
{"profile_id":"selected-material-v1","steps":[{"step_name":"input_validation","requirement":"required","depends_on":[],"operation":"inputs.validate","skip_reason":null},{"step_name":"finalization","requirement":"required","depends_on":["input_validation"],"operation":"task.finalize","skip_reason":null}]}
```

`input-parameters.json` 为 `{"paths":["C:\\absolute\\approved\\material.json"]}`，替换为批准根目录内实际文件。示例文件与数据库必须使用新路径。

监控命令 `list/show/timeline/steps/artifacts/report/verify/resume/health`，管理命令 `init/create/run/skip/human/finish`；全部结果为 JSON。除 list/health/init/create 外，命令要求 `--project-id` 和 `--task-id`。list 可按项目过滤；health 默认只读；resume 默认仅检查，`--apply` 才登记安全恢复。report 可 `--output-root` 导出新 as-of 视图。verify 可 `--report` 核验指定视图。每条 `--help` 给出真实选项。

`run` 重试参数：`--retry-of <step-id> --retry-reason <reason>`，必要时先 `human --action acknowledge_retry --object-ref <step-id> --actor <local-name> --result <inspection> --key <key>`，再 `--retry-policy inspect_before_retry`。human 可自动取当前已登记对象哈希，但该声明没有数学批准权。

退出码：0 表示命令正常处理，2 表示输入或完整性被拒绝，run 的 3 表示步骤 failed/blocked；必须结合三条状态轴判断结果。显式归档失败任务的命令本身可返回 0，任务仍为 failed。

Python 核心接口：`TaskLedger.initialize/get/list/events/steps/artifacts/replay/verify`、`TaskRunner.run`、`RecordInspector.inspect/verify`、`Recovery.inspect/resume`、`TaskReporter.finalize/export_view`、`verify_report`、`check_health`。数据库/文件的新建均显式，不隐式重建旧项目。

## 8. 验证结果与验收记录

旧基线：736 项，734 通过，2 项可选依赖跳过，0 失败。[原始日志](validation/m4-8/baseline-tests.log)。

最终全量：796 项，794 通过、2 跳过、0 失败、0 错误，耗时 1367.409 秒，新增 60 项测试。[最终完整日志](validation/m4-8/final-tests-02.log)。新旧 CLI 实际执行 26 条命令均达到预期退出码，JSON 结果成功解析；包括新监控入口和原模块、控制台、proof_execution、research_dossier 入口。[CLI 记录](validation/m4-8/cli-results.json)。

冻结核验通过：3923 份清单内既有文件 SHA256 全部一致，修改 0、缺失 0；M1–M4.7 业务代码、历史结果和原配置未改动。[冻结记录](validation/m4-8/freeze-check.json)。本次没有提交或推送 Git。

最终核验将每个已完整检查来源的验收结果绑定到当前相同事件头，再重放事件与报告，并对当前全部 ArtifactRef/SourceObservation 文件去重核对字节 SHA256；原始权威门禁已在实际操作和验收结束时调用，避免重复解析相同大型 Dossier。T11 的故意篡改副本保持无效，不因为事件链和失败报告有效就声称来源完整性恢复。范围和每项结果见 [最终核验](validation/m4-8/verification.json)。

端到端验收现已实际通过，原始记录见 [acceptance.json](validation/m4-8/acceptance/run-01/acceptance.json)：

| 场景 | 实际结果 |
| --- | --- |
| T01 / T13 | 三份真实研究 Dossier 新导出、原服务核验、完整任务归档；数值证据和 readiness blocked 保留 |
| T02 | 缺失输入定位为 input_validation / input_missing，任务失败报告完整 |
| T03 | 读取并核验真实 violated 报告，执行正常完成，研究轴保留 numerical_conflict |
| T04 | 原 Registry 的 Critic reject 被保留，原 readiness 拒绝生成 ProofPackage，无新数学审批 |
| T05 | 本地人工声明进入 waiting_for_human，返回文件后继续，身份仅 local_assertion |
| T06 | 原 Lean 验证器实际成功，Attestation 精确绑定候选和包，scope 为 isolated_test_fixture，任务 formal_verification=false |
| T07 | 实际 Lean 编译失败，保存 proof_compile_failed 与日志，不生成成功 Attestation |
| T08 | 强制终止已核对创建标记的工作进程 7572；启动器 PID 为 5856，退出码 79；新 CLI 重开账本，保留中断和孤立文件，新 StepRun 重试成功 |
| T09 | 三个不同 StepRun：failed、failed、completed，输入变化有人工检查和父链 |
| T10 | 三个并发重复请求复用同一步骤，事件数不增加 |
| T11 | 只篡改本次新建副本；当前 verify 明确失败，保存 failed 报告，不伪装完整性恢复 |
| T12 | 跨项目 Registry 引用在原服务调用前拒绝，不附加其他项目的候选引用 |
| T14 | 真实任务拒绝测试夹具成功记录；隔离证明不能成为真实研究证明 |

已保存 16 个任务：14 项验收所用任务，加上两份独立保留的失败诊断任务；不是 16 份数学成果。数据库 integrity_check 为 ok，foreign_key_check 无错误。人工回收只使用已有测试 Lean 文件，无外部 Agent 执行。

可直接查看 [真实单调性 v1 的任务报告](validation/m4-8/acceptance/run-01/tasks/b50b820a-e7e8-4f3b-9c90-6dee17b75545/steps/3da846a7-ceeb-4aec-8798-8295743df40a/report/task-report.md)，以及 [真实中断恢复机器记录](validation/m4-8/acceptance/run-01/T08.json)。本地人工操作入口与原数学审批保持分离。

相关测试按模块保留 TDD 红灯及通过日志。首次原生回收测试暴露目录只读引用与子目录追加的隔离冲突，已仅在新适配器修复；首次验收脚本启动缺少仓库测试辅助路径，保留失败日志后修复。第一轮完整回归为 793 项、791 通过、2 跳过；真实验收暴露路径限制后又增加三项边界测试并再次运行完整回归，第一轮日志保留在 `final-tests.log`，最终结果使用新的 `final-tests-02.log`，不覆盖历史日志。

## 9. 新增文件与限制

新增 `src/or_discovery/task_runs/` 13 文件：`__init__.py`、`__main__.py`、`models.py`、`events.py`、`ledger.py`、`steps.py`、`artifacts.py`、`adapters.py`、`operations.py`、`recovery.py`、`report.py`、`health.py`、`cli.py`。

新增测试：`task_run_fixtures.py`、`task_run_worker.py` 及 `test_task_runs_{ledger,adapters,recovery,report_cli,health,services,native}.py`。新增本报告与 `validation/m4-8/` 审计、验收脚本、日志、账本、任务和机器记录。完整新增文件及哈希由最终 verification 清单记录；旧文件修改数由 freeze-check 实测。

限制：

- 新入口是显式服务边界追踪，不是自动监控任意旧 CLI、外部 Agent 或用户桌面。
- 阈值、参数敏感性等原检测结果可只读关联，新运行包装仅覆盖四种简单检测器。后续猜想版本搜索只读复用原结果，不绕过原版本约束。
- 无可安全复用的显式假设解析器时，不运行 Critic 包装。未实现的原服务能力不伪造为新能力。
- 健康检查的写权限仅为 advisory，默认不写探针；工具链检查固定清单和当前二进制哈希，实际版本命令由原验证器运行。
- 租约没有后台守护服务；显式心跳和实际进程身份用于判断。跨主机、权限未知和无法解释的副作用必须人工检查。
- Profile 追踪显式声明的阶段；需要完整 20 阶段审计时应声明完整 Profile，未声明阶段不会被视为成功。
- 共享 SQLite 原来源采用保守哈希观察；无关写入也可能使历史引用 stale，不复制私有数据库内容或自动更改来源。
- 本次不生成真实研究证明，不创建真实批准或定理，不执行外部 Agent，不调用外部付费/LLM API，不新增依赖，不提交或推送 Git。

完成后停止于 M4.8，等待人工验收。
