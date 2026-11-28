# Windows 用户使用手册

[文档索引](README.md) · [完整 CLI](cli-reference.md) · [配置与安全](configuration-security.md)

所有 PowerShell 示例从项目根目录运行。根目录中的现有 `.venv` 应复用，不要清空或重建。输出采用新的目录或文件；若重复执行返回 FileExistsError，请换新路径。

## 1. 检查环境

```powershell
Set-Location -LiteralPath 'C:\Users\Administrator\Documents\ChatGPT\吃饭了'
& .\.venv\Scripts\python.exe --version
& .\.venv\Scripts\python.exe -m or_discovery --help
& .\.venv\Scripts\or-discovery.exe --version
```

Python 要求 3.11+；本工作区为 3.12.9。无需激活虚拟环境、修改 PowerShell 执行策略或安装大型框架。对于新的克隆，只有 `.venv` 不存在时才执行 `python -m venv .venv`。在已经准备好 setuptools/pip 的环境，可用 `& .\.venv\Scripts\python.exe -m pip install -e .` 安装本项目入口；这是安装说明，本次文档任务不执行安装。

未安装 editable 包时可在当前进程中设置 `$env:PYTHONPATH = Join-Path (Get-Location) 'src'`，再使用 `-m` 入口。控制台 `or-discovery.exe` 只有安装入口后才存在。

## 2. 安全的离线启动

显式使用 Mock 和不存在的 dotenv 路径，避免读取私有配置。以下变量是进程内配置，终端关闭后消失。

```powershell
$env:OR_DISCOVERY_LLM_PROVIDER = 'mock'
$env:OR_DISCOVERY_LLM_MODEL = 'mock-v1'
$env:PYTHONUTF8 = '1'
$run = Join-Path (Get-Location) ('validation/user-guide-' + [guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $run -ErrorAction Stop | Out-Null
$noEnv = Join-Path $run 'absent.env'
& .\.venv\Scripts\python.exe -m or_discovery --env-file $noEnv doctor
```

不要把真实 API Key 写进示例、记录、终端日志或版本库。未配置密钥也可运行下面的流程。PYTHONUTF8 是 Python 自身的运行时开关，使包含中文路径的 JSON 在重定向/管道中使用 UTF-8；不修改工程配置文件。统一配置语义见[配置指南](configuration-security.md)。

## 3. 项目与 CSV

```powershell
$project = Join-Path $run 'project.json'
$withData = Join-Path $run 'project-with-data.json'
& .\.venv\Scripts\python.exe -m or_discovery project create '库存研究' --description '示例数据检查' --output $project
& .\.venv\Scripts\python.exe -m or_discovery import .\examples\sample.csv --project $project --output $withData
& .\.venv\Scripts\python.exe -m or_discovery project show $withData
```

输入 manifest 保留，关联数据写到新的输出 manifest。DatasetAsset 记录源绝对路径和 SHA256，不复制整个原始文件；移动或修改源文件后应重新导入并创建新会话。

CSV 默认 `utf-8-sig`、逗号分隔。可指定 `--encoding gb18030 --delimiter ';'`。首行是非空且唯一的列名；字段数错误和损坏引号会失败。PDF/Parquet 依赖可选，缺失时按 CLI 提示选择是否安装，不影响 CSV。PDF 只做文本提取/预览，没有 OCR。

## 4. 保留的单次 CSV 工作流

```powershell
$single = Join-Path $run 'csv-research.json'
& .\.venv\Scripts\python.exe -m or_discovery.research --env-file $noEnv run `
  .\examples\sample.csv --question '描述数值分布及局限' --project $withData --output $single
& .\.venv\Scripts\python.exe -m or_discovery.research show $single
```

该入口只支持 Mock 和 ResearchRecord v1，不提供多轮恢复。统计使用全部 CSV 数据行，LLM 输入是受限摘要而非任意完整原文件。Mock 是确定性测试回复，不是研究专家意见。

## 5. 多轮研究会话

```powershell
$memory = Join-Path $run 'memory'
$created = & .\.venv\Scripts\python.exe -m or_discovery agent --memory $memory create --project $withData
$session = $created | ConvertFrom-Json
& .\.venv\Scripts\python.exe -m or_discovery --env-file $noEnv agent --memory $memory ask `
  $session.id --question '数据能够支持什么研究问题？'
& .\.venv\Scripts\python.exe -m or_discovery --env-file $noEnv agent --memory $memory continue `
  $session.id --question '请补充上一轮的假设和不确定性' --max-context-chars 24000
& .\.venv\Scripts\python.exe -m or_discovery agent --memory $memory history $session.id
```

重启后继续使用相同 memory 根和 session ID 即可。`create` 可显式重复添加 `--paper`、`--research-record` 和 `--library`；不会自动寻找所有论文。`history` 包含 Critic、来源、预算及失败轮次。`agent experiment-add --file` 保存的是手工实验元数据，不会执行优化代码；数值实验用下一节入口。

## 6. 双产品 DP 实验

```powershell
$experiments = Join-Path $run 'experiments'
$recordJson = & .\.venv\Scripts\python.exe -m or_discovery.experiments --root $experiments run `
  --config .\examples\optimization\two-product-minimal.json --project $withData
$record = $recordJson | ConvertFrom-Json
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $experiments show $record.experiment_id
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $experiments export `
  $record.experiment_id --output (Join-Path $run 'experiment-export')
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $experiments reproduce $record.experiment_id
```

导出含 `record.json`、`values.csv`、`policy.csv`。价值函数包含终端期，策略只包含决策期。默认求解有计算上限；超限应减小显式实验配置，不能把未完成或裁剪结果解释为最优解。

批量实验使用 `batch --base examples/optimization/capacity-demand-base.json --grid examples/optimization/capacity-demand-grid.json --max-runs 100`，再配相同 `--root` 和可选 `--project`。网格配置含义见[技术设计](milestones.md)。

## 7. 数值性质检查

```powershell
$properties = Join-Path $run 'properties'
& .\.venv\Scripts\python.exe -m or_discovery.discovery --root $properties --experiments-root $experiments inspect $record.experiment_id
$propertyJson = & .\.venv\Scripts\python.exe -m or_discovery.discovery --root $properties --experiments-root $experiments `
  monotonicity $record.experiment_id --axis 0 --direction nonincreasing
$property = $propertyJson | ConvertFrom-Json
& .\.venv\Scripts\python.exe -m or_discovery.discovery --root $properties counterexamples $property.property_id
```

`holds_on_tested_domain` 只描述实际检查点；`violated` 应查看具体反例；`inconclusive` 不能算支持。终端期默认不参与检测。显式 `--period` 可改变检查范围；不完整网格不插值。没有任意 CSV 自动数学发现命令。

## 8. Library Hub 和知识图谱

```powershell
& .\.venv\Scripts\python.exe -m or_discovery library list
& .\.venv\Scripts\python.exe -m or_discovery library show EconCSLib
& .\.venv\Scripts\python.exe -m or_discovery library search --type lean
& .\.venv\Scripts\python.exe -m or_discovery library retrieve EconCSLib --query Nash --limit 3
```

以上只读命令依赖本地已登记资源和源文件；若当前部署没有登记记录，不会自行下载或安装。EconCSLib 是 Lean 形式化源码库，不能调用它求解 Python 库存 DP。

新 KG 用显式新路径 `graph --db <new.sqlite3> init`；关联资源用 `graph import-library EconCSLib --project <manifest> --index-file <已审查索引.json>`。这会显式写入图谱，不属于只读浏览。需要已有节点时，用 project_id 查询 `stats/list/search/show/neighbors/path`。普通 `agent ask` 不默认启用图检索；可使用 `graph --db <db> ask <session_id> --memory <memory> --question <text>`。

## 9. 猜想与证明入口

按 `conjectures evidence close → patterns mine → conjectures.generation run` 处理明确材料；Phase 3 的 `review decide` 是人工测试审核，不是证明批准。复杂输入 JSON 的字段和命令见[契约](data-contracts.md)及[CLI 参考](cli-reference.md)，不要用不完整 ID 或编造的实验引用执行。

证明先用 `proof_preparation inspect`。真实案例缺审批或精确定义时应得到 blocked，而不是绕过检查。M4.6 的 TEST_ONLY 重演是可选环境验证，不是用户研究结论：

```powershell
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution capabilities --backend archon
# 只有保留的验收样例和固定 Lean 环境均存在时再执行：
$accepted = Get-Content .\validation\m4-6\acceptance\results.json -Raw -Encoding UTF8 | ConvertFrom-Json
$proofRun = Join-Path $run 'proof-handoff'
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution --env-file $noEnv run `
  --package $accepted.package_path --backend archon `
  --proof .\validation\m4-6\acceptance\TEST_ONLY-returned-valid.lean `
  --output-root $proofRun --environment $accepted.environment --allow-test-fixture
```

M4.6 不安装 Lean、不启动 Archon/Danus、不调用模型。真实环境文件包含本机工具路径和依赖哈希；换机器必须重新核实，不能照抄后声称验证通过。分步接口为 dispatch、receive、collect，详见[完整 CLI](cli-reference.md)。

## 10. 常见问题

| 现象 | 处理 |
| --- | --- |
| `No module named or_discovery` | 检查虚拟环境与 cwd；设置当前进程 PYTHONPATH=src 或按需安装本项目 |
| 输出冲突 | 换全新路径，保留历史文件 |
| CSV 编码错误 | 显式传入实际 encoding / delimiter，不修改原始数据试错 |
| SessionBusy | 先确认写入进程及锁状态；不要自动删锁或强制改轮次 |
| source stale / reproduction mismatch | 对照来源和代码哈希，重新导入/复现，保留旧记录 |
| context budget exceeded | 缩小问题/材料范围或合理调整预算，必需内容超限不会发送请求 |
| native unsupported | 这是当前边界，不是“已在后台求证”；改用已确认的文件交接 |
| proof_compile_failed / attestation_invalid | 查看 attempt 与 Lean 日志；没有有效 Attestation 就不能宣称证明完成 |

完整测试和维护操作见[开发维护指南](development-maintenance.md)。
