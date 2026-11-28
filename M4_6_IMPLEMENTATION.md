# OR-Discovery M4.6：自动文件交接与独立 Lean 核验

日期：2026-11-28。本轮交付为离线文件交接 MVP；Danus / Archon 原生模型调度仍未接通。

## 基线与改动范围

- M4.5 commit：`79bd829add7831c467136a2e272e587b9d51cc58`。
- 稳定标签：`m4.5-proof-preparation-mvp`；标签对象 `5c531129f19a07e3b11943fa20b07bae9d63dd05`。
- 开发分支：`m4.6-proof-execution`；本轮新增文件尚未提交或推送。
- 复核 3257 个基线文件（其中 3254 个已跟踪文件），全部 SHA256 不变。包括本地运行数据库和保留归档的额外保护检查。
- 新增 `src/or_discovery/proof_execution/`，复用 M4.5 的包加载、审批门禁、路径策略、Lean 核验器和 Attestation 校验器；没有修改旧模块、入口、配置、依赖声明、M4.5 验收材料或独立旧项目。
- 基础依赖仍为标准库；没有安装/升级 Danus、Archon 或 Lean，没有调用付费 API。

## 实际上游接口审查

Git 远程引用与官方固定源码分别核实：

| 项目 | 固定版本 | 实际行为与本轮边界 |
| --- | --- | --- |
| Danus | `6d92e8d415933ca2ef52fd1a4da73fdfcd418f1c`，codex | assign 读取任务文本并替换既有 worker 的 TASK.md；start 启动 Codex 轮询进程。CLI 导入 fcntl；未建立 Windows 下零模型调用的原生 Lean 包/返回协议。 |
| Archon | `3fe2618870808d8c20912ab8b5aff80af275a1de`，main | prove 的输入是陈述文本与项目路径。先创建 statement.md、调用 init，再进入 loop；dry-run 只转交给 loop。init/loop 含模型后端和环境预检，不能当作零副作用包接口。 |

原生源码：[Danus CLI](https://github.com/frenzymath/Danus/blob/6d92e8d415933ca2ef52fd1a4da73fdfcd418f1c/danus/orchestration/cli.py)、[Archon prove](https://github.com/frenzymath/Archon/blob/3fe2618870808d8c20912ab8b5aff80af275a1de/src/archon/commands/prove.py)。

本地静态审查材料位于 `validation/m4-6/backend-audit/`、`backend-audit-additional/` 和 `backend-audit-orchestration/`，含逐文件官方 URL、commit、SHA256。第一轮探测中的 404 已保留；随后确认 Archon init/loop 是包，补充读取了实际 __init__.py 和 command.py。所有这些源码均未被导入或执行。

## 已实现的闭环

1. `dispatch` 只接收仍通过 M4.5 实时审批与来源检查的 ProofPackage，独占创建新 UUID 任务，按原始字节复制 9 个包文件，并生成 Danus 的 TASK.md 或 Archon 的 statement.md 交接说明。
2. request 绑定项目、候选精确版本、候选/IR/package 哈希、目标后端固定审查版本及所有交接文件。交接说明是本项目的文件桥接契约，不冒充原生 API。
3. `receive` 接收 UTF-8 `.lean` 文件，限制大小并检查精确 theorem/goal 和既有 tactic 白名单。只发布未验证候选；完整文件和 receipt 关闭后，最后独占创建空 READY 标记，避免读到半成品。重复/并发发布只允许一方成功，不覆盖既有文件。
4. `collect` 支持有上限的等待；再次检查源审批、原始包、复制包、请求与返回绑定，调用原有 `ProofVerifier` 和固定 Lean 环境。返回文件自报 success、伪造 Attestation、任意路径及额外文件均不能授予成功。
5. 内核成功后，独立读取并校验真实 Attestation、证明/驱动/日志哈希和原始候选绑定；复查请求、来源与证明未变，再生成独立不可变 collection 记录。每次 collection/Lean attempt 使用新目录。

真实证明约束延续 M4.5：只支持其已审查的 core Lean 闭合证明格式；不能直接执行任意 Archon 工程、导入 Mathlib、使用不受审查的 tactic、sorry 或自定义公理。

## 真实验证结果

- 完整 unittest：711 项，709 通过、2 项原有可选跳过，0 失败，850.219 秒；新增 39 项。
- 首轮定向测试：34 项全部通过；之后补充的 3 项契约检查与 2 项真实 Lean 测试由完整回归验证。
- 18 项实际 CLI 检查全部通过，覆盖旧模块/控制台/doctor、M4.5 入口、新帮助、两后端 capabilities、dispatch、等待、接收、重复拒绝、native 拒绝及非法等待。
- 交付目录保留 1 个 TEST_ONLY 精确算术 ProofPackage、两个目标的成功文件交接、2 份真实 Lean Attestation，以及 1 次真实编译失败且无 Attestation 的负例。
- 两份成功记录证明的是同一隔离算术命题：对任意自然数 n 属于 {0,1}，n=n。计数是两次独立核验记录，不是两个新研究定理；unittest 临时核验不计入交付数量。
- 真实研究审批新增 0、知识图谱写入 0、原生 Agent 执行 0、付费 API 调用 0。所有成功 Attestation 的 scope 为 isolated_test_fixture，collection 的 research_formal_verification 为 false。
- 初次验收脚本因本地 tests 包查找失败退出；修正其入口路径后实际验收通过。原错误日志 `acceptance-01.log` 保留，没有覆盖或将失败解释为成功。

## PowerShell 使用

```powershell
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution --help
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution capabilities --backend archon

# 使用保留的 TEST_ONLY 证明文件，重新执行一次本地文件交接和真实 Lean 核验。
$acceptance = Get-Content -LiteralPath .\validation\m4-6\acceptance\results.json -Raw -Encoding UTF8 | ConvertFrom-Json
$newOutput = Join-Path (Get-Location) ('validation/m4-6/manual-run-' + [guid]::NewGuid().ToString())
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution run `
  --package $acceptance.package_path --backend archon `
  --proof .\validation\m4-6\acceptance\TEST_ONLY-returned-valid.lean `
  --output-root $newOutput --environment $acceptance.environment --allow-test-fixture
```

分步使用 dispatch → receive → collect；dispatch 返回 job_path，receive 指向该任务和实际返回的证明文件，collect 指定相同任务及固定环境，可设置 `--wait-seconds 30`。TEST_ONLY 各边界均需明确 `--allow-test-fixture`。真实研究包不使用此参数，仍须已有真实审批与精确定义。

退出码：0 表示能力查询、候选接收或核验成功；2 为输入/输出冲突；3 为任务已发布但等待证明，或等待超时；4 为原生 Agent 调用不支持；5 为返回拒绝、失效或核验失败。JSON status 和 error 提供具体结果；等待状态不表示已证明。

执行配置集中在新增模块的 config.py，读取既有 dotenv 解析器，进程环境优先：OR_DISCOVERY_PROOF_MAX_BYTES、OR_DISCOVERY_PROOF_PACKAGE_MAX_BYTES、OR_DISCOVERY_PROOF_TIMEOUT_SECONDS、OR_DISCOVERY_PROOF_MAX_WAIT_SECONDS、OR_DISCOVERY_PROOF_POLL_SECONDS。没有新增密钥配置。

## 停止点

本轮实现自动本地文件交接、返回接收和独立核验，没有把文件桥接包装为已运行的 Danus/Archon 原生自动求证。原生调用选项明确返回 unsupported；`--native` 不会初始化外部工程、启动模型或自动安装依赖。

后续若要原生自动求证，仍需单独确认 Windows/隔离运行条件、已安装版本、无付费模型运行方式及与原生返回产物的实际桥接。真实研究还缺 M4.5 已列出的人工批准和精确定义；本轮没有用测试审批代替它们。

哈希只提供完整性记录，不是数字签名；不能抵抗控制本机、源码和审批文件的特权攻击者。外部文件产生者的身份没有被本地文件 receipt 认证。

机器验收以 `validation/m4-6/verification.json`、`freeze-check.json`、`acceptance/results.json`、`final-tests.log` 和 `cli-smoke/results.json` 为准。
