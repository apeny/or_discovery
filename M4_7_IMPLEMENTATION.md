# OR-Discovery M4.7：Mathematical Research Dossier & Human-in-the-Loop Handoff

实际完成时间：2026-11-28T22:51:19+08:00。Python 3.12.9；使用当前 `.venv/Scripts/python.exe`。本次只新增独立包、测试和验证产物，M1–M4.6 业务代码、CLI、配置、历史审批和 Attestation 均未改动。

## 1. 已有 ProofPackage 能力审查

先阅读真实源码和测试，再运行 54 项 M4.5/M4.6 定向基线，全部通过。当前既有全项目测试集合为 711 项；本次新增 25 项，最后完整回归实际运行 736 项。没有重新实现审批、AST 翻译、证据闭包、文件传输或 Lean 验证器。

| 检查项 | 既有能力及真实位置 | M4.7 处理 |
| --- | --- | --- |
| 数学猜想及完整 AST | `proof_preparation/obligations.py::ProofObligationBuilder.build` 保存 `formal_ast` 和候选版本绑定 | 原样输出完整 AST 与原记录，不重写表达 |
| 变量、量词和作用域 | `models.py`、`obligations.py`、`conjectures/ast.py::validate_ast` | 复用校验；输出 variables/quantifiers/type_map |
| 模型及参数约束 | IR 保留 `model_scope`、`parameter_domain`；完整数值模型在 ExperimentRecord 中 | 新增模型说明视图、完整实验原件归档；精确定义缺失保留 unresolved |
| 全部数学假设 | IR 已有 assumptions；readiness 校验确认状态及 AST 前件 | 保留引用、bindings、真实记录；缺失或未确认项明确呈现，不补造 |
| 函数及定义绑定 | `symbols.py::MathematicalDefinitionResolver`、IR function/definition bindings | 复用；数值 V 不会变成精确 Lean 定义 |
| 数值实验与反例 | 包中已有 evidence_refs；真实实验、完整差分和搜索材料通过外部路径引用 | 新增完整原始字节副本和研究者索引；保留所有 violated 行及历史冲突 |
| Critic | `registry.py` 可读真实 Critic，包授权绑定其指纹 | 保存完整选中版本审查快照、按原文展示 |
| 人工审批 | registry/readiness/package 已校验真实版本与授权 | 只读保留；不创建新审批、不扩大 review_for_testing 为 proof_handoff |
| EconCSLib 引用 | 既有 resolver 支持项目及 snapshot 隔离、来源哈希和 static_indexed 状态；并非每个包都有此依赖 | 可显式附加同项目已有节点作为阅读材料；不得变成已验证依赖 |
| Lean 声明 | `packages.py` 输出未证明的 Prop 定义和对应 proof-task，并非已证明 theorem | 合法包声明逐字节保留；研究讨论模式仅写 unresolved 注释 |
| 文件和 SHA256 | 既有包为 8 个有效载荷文件加 hashes.json，共 9 文件；校验 live authorization | 新增整个 Dossier 的文件哈希、来源副本、来源清单与复核 |
| 数值与形式证明区分 | `verification.py`、`attestation.py`、M4.6 collect 已落实内核及公理策略 | 全部 Dossier 始终 `formal_verification=false`；证明状态只由原验证服务决定 |

需要补齐的是研究者材料视图和完整来源携带；现有内核核验、回收与审批能力已经存在。

## 2. 新增模块和实际接口

```mermaid
flowchart TD
  R[真实候选 Registry / 已审批 ProofPackage] --> C[复用 M4.5 只读快照及来源校验]
  K[显式选择的同项目 KG 引用] --> C
  C --> D[M4.7 确定性 Research Dossier]
  D --> H[用户人工检查并决定外部证明工具]
  H --> F[人工取回 Lean 文件]
  F --> E[既有 M4.6 receive / collect]
  E --> L[已有 Lean 内核与公理检查]
  L --> A[成功才生成原 FormalVerificationAttestation]
  L --> B[失败保留日志与失败状态]
```

模块路径：`src/or_discovery/research_dossier/`。`sources.py` 复用既有 registry、AST、EvidenceRef、版本及来源检查；`render.py` 生成只读 Markdown/JSON；`service.py` 实现独占导出及核验；`cli.py` 与 `__main__.py` 是独立入口，根 CLI 和 pyproject.toml 保持冻结。

```python
from or_discovery.research_dossier.service import ResearchDossierService
service = ResearchDossierService()
source = {"kind": "proof_package", "path": "<已有合法 ProofPackage>"}
service.inspect(source)
service.export(source, "<新的导出根目录>")
service.verify("<Dossier 路径>")
# 仅核对移动后的快照；不代表原来源或授权当前有效
service.verify("<Dossier 路径>", check_current_sources=False)
```

Registry 来源必须显式给定 `kind=registry`、path、project_id、conjecture_id、version、search_run（无搜索文件时为 null）。仅测试来源使用 `kind=test_snapshot`，必须显式 `allow_test_fixture=True`，不能把测试审批转换为真实审批。可选参数 `graph_db` 与 `graph_references=[{"snapshot_id": "...", "node_id": "..."}]` 必须同时提供，最多 20 项，复用现有项目隔离 resolver。

两种导出模式：

- `proof_package_bound`：只接受已有且通过实时授权和哈希检查的包。复制原包全部 9 文件，并保留完整候选、Critic、人工记录及原始来源。测试包继续带 TEST_ONLY/fixture_only，不能验证真实研究。
- `research_only`：允许将已存在、尚未达到证明交接条件的真实猜想导出供数学研究讨论；不生成 ProofPackage，不绕过门禁，不编造 Lean 声明或解析推导。

## 3. 文件、来源与完整性

每个 `<output-root>/<conjecture_id>/<version>/` 包含：

```text
README.md                       conjecture.md
mathematical-model.md            assumptions.md
derivation.md                   numerical-evidence.md
counterexamples.md              related-theorems.md
lean-statement.lean             proof-task.md
symbol-bindings.json            source-references.json
manifest.json                   hashes.json
snapshots/                      sources/
proof-package/                  # 仅绑定已有合法包时存在
```

`snapshots/` 保存候选与审查来源上下文、readiness、诊断 IR、请求、附加阅读引用、来源归档表和原包元数据。`sources/<sha256>.<原类型>` 保存完整原始字节，包括 V_t(x)、全部最优策略、实验参数、完整 PropertyReport 和搜索相关材料。共享 SQLite 只保留 SHA256 与本项目选定记录，明确记录原数据库字节省略原因，不复制其他项目数据库内容。

`source-references.json` 保留 RefID、项目、原路径、快照路径、JSON Pointer、原始字节 SHA256、选中 payload hash、全部违反行及 lineage。`hashes.json` 记录所有其他文件的 SHA256、manifest_sha256 和规范 file map 的 dossier_hash，不把自身纳入循环哈希。

核验不仅重算文件哈希，还校验归档与真实记录绑定、原包 IR/任务/声明绑定，并由快照重新生成视图逐字节比对；直接改页面后重写 hashes 也会被拒绝。默认进一步回读当前来源和授权指纹。`--snapshot-only` 只返回 `snapshot_integrity_checked`，明确 `source_check=not_checked`，不授予当前审批或任何证明状态。

目标版本目录使用 `mkdir(exist_ok=False)`，文件使用独占二进制创建。冲突拒绝；中途失败仅保留新的不完整目录供检查，没有 hashes.json 就不算完成，不能覆盖重试。输入/输出重叠、路径穿越、符号链接、未纳入哈希的额外文件、过期来源和被篡改 ProofPackage 均拒绝。

## 4. 真实研究导出案例

来源项目：`85720e4a-767f-4ea2-9688-a336ab0b6e75`，原 Phase 4B refinement registry 与真实 Phase 4A/4B 搜索结果；没有创建新猜想、实验、报告或审批。

| 案例 | 版本 | 完整差分行 | 保留违反行 | Dossier SHA256 |
| --- | --- | --- | --- | --- |
| monotonicity-v1 | 1 | 3 | 1 | `9ef1fcfcc86d8e677fc0c3fe2e7b38d18c40791dc7ac3317012e100129250b33` |
| monotonicity-v2 | 2 | 3 | 1 | `35202afc527831a54cdfc37bcb91cd284044ed8adf0ce407a28d51f60b09ce03` |
| submodularity-v1 | 1 | 1 | 1 | `4f9cd818c11c43b8d63405b7280431d7950179173a0d82f9d59ca79c2f221841` |

- [validation/m4-7/research-dossier/761b04a9-6219-4732-b378-ba15c34abd87/1/README.md](validation/m4-7/research-dossier/761b04a9-6219-4732-b378-ba15c34abd87/1/README.md)
- [validation/m4-7/research-dossier/761b04a9-6219-4732-b378-ba15c34abd87/2/README.md](validation/m4-7/research-dossier/761b04a9-6219-4732-b378-ba15c34abd87/2/README.md)
- [validation/m4-7/research-dossier/2cc93923-92d4-401b-9d6e-7c2195ab54cf/1/README.md](validation/m4-7/research-dossier/2cc93923-92d4-401b-9d6e-7c2195ab54cf/1/README.md)

三个案例均为 `research_only`、readiness=`blocked`。v1/v2 分目录独立保存；单调性 v2 继续保留原报告的历史违反行，明确该历史冲突是否反驳缩域版本应依据原作用域与搜索结果判断，没有删除反例。真实数据未具备精确 V 定义、有效 proof_handoff 批准与确认解析推导；相关内容保持 unresolved。

现有 EconCSLib 实际只读引用样本属于另一个项目，不能自动拼接到上述候选。真实导出中相关定理缺失明确写 unresolved；新增测试使用同项目临时 Lean 只读节点验证真实 resolver、unknown license、static_indexed/not-checked 保留与跨项目拒绝，不执行仓库代码。

## 5. Windows PowerShell 使用与人工交接

在工程根目录执行。以下检查命令已实际运行：

```powershell
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier --help
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier inspect `
  --registry .\validation\m4-4-phase-4b\registry `
  --project-id 85720e4a-767f-4ea2-9688-a336ab0b6e75 `
  --conjecture-id 761b04a9-6219-4732-b378-ba15c34abd87 --version 2 `
  --search-run .\validation\m4-4-phase-4b\real-cases\monotonicity\iteration-01\regression\search-runs\4201f283-18f5-470a-aa37-ca80083ebdb0.json
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier verify `
  --dossier .\validation\m4-7\research-dossier\761b04a9-6219-4732-b378-ba15c34abd87\2
```

重新导出应先选择新目录，避免覆盖已验收文件：

```powershell
$dossierOutput = Join-Path $PWD ('research-dossier-' + [guid]::NewGuid())
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier export `
  --registry .\validation\m4-4-phase-4b\registry `
  --project-id 85720e4a-767f-4ea2-9688-a336ab0b6e75 `
  --conjecture-id 761b04a9-6219-4732-b378-ba15c34abd87 --version 2 `
  --search-run .\validation\m4-4-phase-4b\real-cases\monotonicity\iteration-01\regression\search-runs\4201f283-18f5-470a-aa37-ca80083ebdb0.json `
  --output-root $dossierOutput
```

CLI `inspect`/`export` 支持互斥的 `--package`、`--registry`、`--test-snapshot`；`--package` 身份已经绑定，不能额外覆盖 project/candidate/version。可选 `--graph-db` 与可重复的 `--related SNAPSHOT_UUID:NODE_UUID` 仅附加原有同项目阅读材料。`verify` 使用 `--dossier`，可显式 `--snapshot-only`；仅测试记录需要 `--allow-test-fixture`。成功退出 0，冲突、非法或过期输入退出 2，错误不回显秘密。

用户阅读 proof-task.md、模型、完整假设、相关结果、全部反例及数值限制，自行决定是否交给 Danus/Archon 等工具。材料中的命令只是人工说明，不会执行。用户应返回符合原 proof-task 目标和契约的 Lean 文件，外部“证明成功”文本不被接受为内核结果。

已经合法绑定 ProofPackage 的材料继续使用原 M4.6 `dispatch → receive → collect`。`--backend archon` 只选择既有本地文件交接描述，不启动 Archon；也可选择 danus。下面是本次真实跑通的**隔离测试夹具**的可重复操作示例，不能用来声称库存猜想获得证明：

```powershell
$jobOutput = Join-Path $PWD ('manual-proof-' + [guid]::NewGuid())
$job = & .\.venv\Scripts\python.exe -m or_discovery.proof_execution dispatch `
  --package .\validation\m4-7\TEST_ONLY-dossier\fbe53078-2f7d-4e31-992d-f81077169a14\1\proof-package `
  --backend archon --output-root $jobOutput --allow-test-fixture | ConvertFrom-Json
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution receive `
  --job $job.job_path --proof .\validation\m4-7\TEST_ONLY-returned.lean --allow-test-fixture
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution collect `
  --job $job.job_path --environment .\validation\m4-5\lean-environment-final\environment.json --allow-test-fixture
```

未提供 `--native`。真实研究必须先满足实际假设、定义和审批条件，由原 M4.5 prepare 产生合法包；不得去掉 fixture 标记冒充真实批准。接收不等于核验；只有原 collect 调用 Lean 内核并检查依赖、公理、声明及文件绑定后才可能产生 Attestation。

## 6. 实际测试与核验结果

| 检查 | 实际结果 | 证据 |
| --- | --- | --- |
| 冻结功能定向基线 | 54 通过 | [focused-baseline.log](validation/m4-7/focused-baseline.log) |
| TDD 初始失败 | 新包未实现时 ModuleNotFoundError，随后实现 | [tdd-red.log](validation/m4-7/tdd-red.log) |
| 新增定向验收 | 25 通过、0 跳过 | [targeted-all.log](validation/m4-7/targeted-all.log) |
| 全项目 unittest | 736 项：734 通过，2 可选依赖跳过，0 失败/错误；988.678 秒 | [final-tests.log](validation/m4-7/final-tests.log) |
| 实际 CLI | 14 项通过，包含新入口、冲突、快照模式、旧根入口、控制台版本、M4.6 帮助 | [cli-results.json](validation/m4-7/cli-results.json) |
| 真实研究案例 | 3 个完整 Dossier；均保留数值/未证明标记 | [acceptance.json](validation/m4-7/acceptance.json) |
| 人工返回正确 Lean 文件 | 原内核返回 proof_kernel_verified；scope=isolated_test_fixture | [本次 Attestation](validation/m4-7/manual-return-jobs/b7ab729b-d97c-40de-88b1-6ff4f46a9c58/kernel/8c45a148-c159-4dcb-903d-1340e4145fc8/attestations/9e725583-c86d-405c-a181-8e6ace442016.json) |
| 人工返回错误 Lean 文件 | proof_compile_failed，无 Attestation | [失败 collection](validation/m4-7/manual-return-jobs/3c344a66-6c29-4aff-b1e6-4f01cbf12739/collections/e8ac4ca2-4563-4083-8720-f5827ae3c213/collection.json) |
| 来源冻结 | 3627 文件 SHA256 一致，0 修改/缺失；Git 无已跟踪差异 | [baseline-files.json](validation/m4-7/baseline-files.json) |
| 机器汇总 | 来源/输出哈希、链接、测试与限制 | [verification.json](validation/m4-7/verification.json) |

25 个新增测试覆盖完整 AST、数学假设缺失、定义未解析、原 Lean 声明一致、全部反例（含第 21 项以后）、源文件与归档/ProofPackage 篡改、重新写哈希后的视图修改、不同版本隔离、冲突不覆盖、共享库跨项目隔离、unknown 许可证、current/snapshot-only 区分、返回 Lean 成功/失败及无 LLM/Agent 调用。手工路径适配中修复了一项 Windows 临时目录短路径/长路径断言；未修改既有代码来规避失败。

沿用现有固定 Lean 环境，未安装工具链。成功记录的 proof SHA256=`fe1177114f7ca621dde1480cef60b726bb35fb646c82f18262fdbc3b86552b4c`，Attestation content hash=`7c5590e843a04fd76ab0b92452c743ef03fdf11c6faef1317d70267ef4b3906c`。成功夹具核验的 formal_verification 只适用于 isolated_test_fixture；`research_formal_verification=false`，三个真实研究候选及其 Dossier 始终未证明。

## 7. 新增文件清单

- [src/or_discovery/research_dossier/__init__.py](src/or_discovery/research_dossier/__init__.py)
- [src/or_discovery/research_dossier/__main__.py](src/or_discovery/research_dossier/__main__.py)
- [src/or_discovery/research_dossier/cli.py](src/or_discovery/research_dossier/cli.py)
- [src/or_discovery/research_dossier/render.py](src/or_discovery/research_dossier/render.py)
- [src/or_discovery/research_dossier/service.py](src/or_discovery/research_dossier/service.py)
- [src/or_discovery/research_dossier/sources.py](src/or_discovery/research_dossier/sources.py)
- [tests/test_research_dossier.py](tests/test_research_dossier.py)
- [tests/test_research_dossier_materials.py](tests/test_research_dossier_materials.py)
- [tests/test_research_dossier_native.py](tests/test_research_dossier_native.py)

- 本报告：`M4_7_IMPLEMENTATION.md`。
- `validation/m4-7/`：独占创建的 baseline-files.json、TDD/定向/全量测试日志、acceptance.py、check_cli.py、finalize.py、acceptance.json、cli-results.json、verification.json。
- 真实材料：`validation/m4-7/research-dossier/` 三个版本目录。
- 隔离夹具与回收日志：`validation/m4-7/TEST_ONLY-dossier/`、`cli/`、`manual-return-jobs/`、`TEST_ONLY-returned.lean`、`TEST_ONLY-wrong.lean`。
- 机器汇总记录本次产物完整文件路径、字节数和 SHA256；自身不纳入自引用哈希。早期定向失败日志也保留，未被覆盖。

没有修改或删除任何既有文件；未修改根 CLI、README、历史报告、EconCSLib、私有配置或既有知识库。未创建新 KG 节点或正式 Theorem，未更改猜想/审批/旧 Attestation。

## 8. 限制与技术决策

- 材料整理是确定性视图，不负责数学证明、缺失解析推导、假设发明或从实验表推导精确 V；未解析项明确阻止形成伪造证明任务。
- 相关定理只接受显式已有、同项目 snapshot/node，不全库扫描；静态索引和 unknown 许可证不被升级。
- 单来源沿用 SourcePolicy 64 MiB、总来源/输出各 128 MiB 上限；超限报错，没有截断反例后声称完整导出。
- live 验证需要原来源路径；移动后的 snapshot-only 保证快照和视图绑定，不验证现时授权。共享 SQLite 原始字节省略且记录原因，选中项目记录仍完整保留。数据库任意变动会保守判为来源变化。
- 哈希是完整性与溯源校验，不是签名或独立的形式证明。Attestation 仍由已存在的可信验证路径产生。
- 现有 M4.6 核验器沿用受审查的 Lean core 封闭 tactic 白名单和文件契约（如 intro、rfl、constructor、decide）；不支持任意 mathlib 工程或外部 Agent 生成的任意代码。本次没有扩大执行边界。
- 本地已安装固定 Lean 环境可用于人工返回文件核验；未安装 Danus/Archon，不调用其 API，不启动外部 Agent，不执行生成命令，不调用付费 LLM。

本次完成后停止，等待人工验收；下一步应由研究者审查真实候选的模型定义、假设与反例，再独立决定证明工具和正式交接。

## 9. 实际检查的既有文件

- [AGENTS.md](AGENTS.md)
- [M4_5_IMPLEMENTATION.md](M4_5_IMPLEMENTATION.md)
- [M4_6_IMPLEMENTATION.md](M4_6_IMPLEMENTATION.md)
- [src/or_discovery/proof_preparation/service.py](src/or_discovery/proof_preparation/service.py)
- [src/or_discovery/proof_preparation/models.py](src/or_discovery/proof_preparation/models.py)
- [src/or_discovery/proof_preparation/packages.py](src/or_discovery/proof_preparation/packages.py)
- [src/or_discovery/proof_preparation/obligations.py](src/or_discovery/proof_preparation/obligations.py)
- [src/or_discovery/proof_preparation/readiness.py](src/or_discovery/proof_preparation/readiness.py)
- [src/or_discovery/proof_preparation/registry.py](src/or_discovery/proof_preparation/registry.py)
- [src/or_discovery/proof_preparation/symbols.py](src/or_discovery/proof_preparation/symbols.py)
- [src/or_discovery/proof_preparation/attestation.py](src/or_discovery/proof_preparation/attestation.py)
- [src/or_discovery/proof_execution/service.py](src/or_discovery/proof_execution/service.py)
- [src/or_discovery/proof_execution/transport.py](src/or_discovery/proof_execution/transport.py)
- [src/or_discovery/proof_execution/backends.py](src/or_discovery/proof_execution/backends.py)
- [src/or_discovery/proof_execution/cli.py](src/or_discovery/proof_execution/cli.py)
- [src/or_discovery/proof_preparation/verification.py](src/or_discovery/proof_preparation/verification.py)
- [src/or_discovery/knowledge_graph/store.py](src/or_discovery/knowledge_graph/store.py)
- [src/or_discovery/conjectures/ast.py](src/or_discovery/conjectures/ast.py)
- [src/or_discovery/conjectures/critic.py](src/or_discovery/conjectures/critic.py)
- [src/or_discovery/conjectures/paths.py](src/or_discovery/conjectures/paths.py)
- [tests/proof_fixtures.py](tests/proof_fixtures.py)
- [tests/test_proof_handoff.py](tests/test_proof_handoff.py)
- [tests/test_proof_obligations.py](tests/test_proof_obligations.py)
- [tests/test_proof_execution.py](tests/test_proof_execution.py)
- [tests/test_proof_execution_native.py](tests/test_proof_execution_native.py)
