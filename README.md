# OR-Discovery

本地运筹优化研究系统：项目与材料管理、多轮 Research Agent、Library Hub、项目隔离 Knowledge Graph、双产品库存动态规划、可复现实验、数值性质检测、受约束猜想迭代，以及 Lean 证明准备和文件交接核验。基础运行依赖保持 Python 标准库，默认 LLM 为离线 Mock，PDF / Parquet 依赖可选。

**实际交付进度：M4.6 离线文件交接 MVP 已完成。** Danus / Archon 原生模型调度仍未接通；已保留的内核成功记录属于隔离算术测试样例，没有把数值库存性质升级为正式研究定理。软件包元数据版本仍为 `0.1.0`。

## 文档导航

| 主题 | 文档 |
| --- | --- |
| 全部文档 | [docs 索引](docs/README.md) |
| 结构与实现 | [总体架构](docs/architecture.md) · [核心模块](docs/core-modules.md) · [M1–M4.5 技术设计与 M4.6 现状](docs/milestones.md) |
| 使用与接口 | [Windows 用户手册](docs/windows-user-guide.md) · [完整 CLI 参考](docs/cli-reference.md) · [Python API](docs/python-api.md) |
| 契约与维护 | [数据结构与契约](docs/data-contracts.md) · [开发维护](docs/development-maintenance.md) · [配置与安全](docs/configuration-security.md) |
| 后续与验收 | [路线图](docs/roadmap.md) · [文档审计](DOCUMENTATION_AUDIT.md) · [M4.6 实施结果](M4_6_IMPLEMENTATION.md) |

11 个模块入口的 106 个命令路径（含父命令和别名）均列入 CLI 参考。根 `or-discovery` 仅包含 project/import/llm/doctor/library/agent/graph；实验、性质、猜想与证明阶段使用独立 `python -m` 入口，不要把阶段名当作未经实现的根子命令。

## 研究能力与证据边界

| 阶段 | 当前能力 |
| --- | --- |
| M1 / M2 | CSV 单次研究兼容入口；独立多轮会话、总上下文预算、失败保存、规则 Critic |
| Library Hub / M3 | 外部资源登记与类型隔离、Lean 只读索引、项目 KG 快照与有界检索 |
| M4.1–M4.3 | 共享容量双产品库存 DP、完整价值函数/策略、网格实验/复现、实际 stencil 数值性质 |
| M4.4 | 数值来源闭包、确定性 Pattern、Mock 结构化猜想、Critic、人工测试审核、反例与受约束新版本 |
| M4.5 | 真实交接门禁、精确 AST/ProofObligation、受限 Lean 命题包、独立核验 Attestation |
| M4.6 | 自动本地文件 dispatch/receive/collect，复用 M4.5 核验；原生 Agent 调用明确 unsupported |

历史 M4.6 完整验收为 **711 项：709 通过、2 项原有可选跳过、0 失败**，见[机器记录](validation/m4-6/verification.json)。本次文档检查与重新运行结果见[文档审计](DOCUMENTATION_AUDIT.md)。`static_indexed`、`supports`、有限域数值成立、Critic 通过和人工同意测试都不等于数学证明。

## 环境与安装

需要 Python 3.11+，当前工作区已验证 Python 3.12.9 / Windows。已有 `industrial-agent/` 和归档是独立资产，保留原样。复用工作区 `.venv`，不要重建或清空已有环境。本次文档任务没有安装依赖。

在 PowerShell 中运行：

```powershell
# 仅在 .venv 不存在时创建，避免改写已有环境。
if (-not (Test-Path -LiteralPath .venv)) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -e .
& .\.venv\Scripts\python.exe -m or_discovery --help
& .\.venv\Scripts\or-discovery.exe doctor
```

无需激活虚拟环境，也无需修改 PowerShell 执行策略。安装时 setuptools 是构建依赖；基础运行没有第三方依赖。无网络且环境中尚无构建依赖时，可以先直接运行源码：

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
& .\.venv\Scripts\python.exe -m or_discovery --help
```

## 基础层：一次完整运行

下面的输出路径必须尚不存在。命令返回 JSON；`--output` 会额外保存 UTF-8 JSON 文件。

```powershell
& .\.venv\Scripts\python.exe -m or_discovery project create "供应链研究" --description "初始数据检查" --output projects/demo.json
& .\.venv\Scripts\python.exe -m or_discovery import examples/sample.csv --project projects/demo.json --output projects/demo-with-data.json
& .\.venv\Scripts\python.exe -m or_discovery project show projects/demo-with-data.json
& .\.venv\Scripts\python.exe -m or_discovery llm --prompt "为供应链研究列出三个待验证问题"
```

Mock 返回确定性的 `[mock] ...` 文本，用于验证接口与流程；不会产生真正的研究结论。CLI 不会自动将导入的数据发给 LLM。`llm` 只发送显式提供的提示词。

更新项目时，使用旧项目作为 `--project` 输入、用新路径作为 `--output`。输出文件以独占创建模式打开；已有文件、同名输入文件都不会被覆盖。源数据只读，导入结果记录绝对路径、文件大小和 SHA-256，不复制完整数据。若移动源文件，需要重新导入。

## 配置

默认读取当前目录的 `.env`；进程环境变量优先。可以在子命令前指定 `--env-file PATH`。不创建 `.env` 也能完成所有 Mock 和 CSV 操作。`.env.example` 只包含空白密钥字段。

| 变量 | 默认值 / 用途 |
| --- | --- |
| `OR_DISCOVERY_LLM_PROVIDER` | `mock`；也支持 `openai-compatible` |
| `OR_DISCOVERY_LLM_MODEL` | Mock 为 `mock-v1`；真实服务必须显式指定模型 |
| `OR_DISCOVERY_LLM_BASE_URL` | `https://api.openai.com/v1`，不包含 `/chat/completions` |
| `OR_DISCOVERY_LLM_TIMEOUT_SECONDS` | `30`，必须为有限正数 |
| `OR_DISCOVERY_LLM_API_KEY` | 空；真实服务必须设置，禁止写入代码或版本库 |

需要 `.env` 时，仅在目标不存在时从示例复制：

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

`.env` 支持 `KEY=value`、整行注释、可选的 `export ` 前缀，以及成对的单/双引号。不执行 shell、不展开变量、不处理行尾注释。`.env` 已被 `.gitignore` 排除。`doctor` 仅报告密钥是否配置，`Settings` 的 repr 隐藏密钥；HTTP 错误也不回显服务响应或认证头。

真实服务适配器通过标准库 HTTP 请求调用 [Chat Completions 接口](https://developers.openai.com/api/reference/resources/chat)，统一为 `complete(messages) -> LLMResponse`。当前提供非流式文本调用、超时与错误处理；不自动重试、不支持工具调用。真实凭证从用户的私有环境加载，默认测试不访问外部模型服务。

## 数据导入

```powershell
# 默认 UTF-8（兼容 BOM），逗号分隔。
& .\.venv\Scripts\python.exe -m or_discovery import examples/sample.csv
# GBK / GB18030 或其他分隔符。
& .\.venv\Scripts\python.exe -m or_discovery import path/to/input.csv --encoding gb18030 --delimiter ";"
# 保存独立的 DatasetAsset manifest。
& .\.venv\Scripts\python.exe -m or_discovery import examples/sample.csv --output assets/sample.json
```

CSV 首行必须是非空且唯一的列名；列名会去除首尾空格。保留单元格字符串，不推断类型；支持引号、逗号和字段内换行。跳过真正的空行，拒绝字段数不一致或引号损坏的记录。流式统计全部数据行，只保存前 5 行预览；只有表头时行数为 0。

按需安装可选依赖：

```powershell
& .\.venv\Scripts\python.exe -m pip install -e ".[pdf]"
& .\.venv\Scripts\python.exe -m pip install -e ".[parquet]"
# 或一次安装两者：python -m pip install -e ".[all]"
& .\.venv\Scripts\python.exe -m or_discovery import path/to/paper.pdf
& .\.venv\Scripts\python.exe -m or_discovery import path/to/table.parquet
```

PDF 使用 `pypdf` 记录页数，并抽取前 3 页中最多约 2000 字符的文本预览；不处理加密 PDF，不提供 OCR。Parquet 使用 `pyarrow` 读取行数、列名和最多前 5 行，不整表加载；日期、Decimal 等非 JSON 类型的预览值转为字符串，NaN / Infinity 转为 null。未安装依赖时，CLI 返回清晰的安装提示，CSV 与 Mock 仍可独立运行。

## 数据模型与工程结构

下面列出 M1 基础层。后续模块为 `research_agent.py`、`research_context.py`、`research_memory.py`、`research_critic.py`，以及 `libraries/`、`knowledge_graph/`、`optimization/`、`experiments/`、`discovery/`、`conjectures/`、`proof_preparation/`、`proof_execution/`。完整依赖图见[架构文档](docs/architecture.md)，实际接口见[Python API](docs/python-api.md)。

`ResearchProject` 包含 ID、名称、描述、带时区的创建时间以及 `DatasetAsset` 列表。`DatasetAsset` 包含来源路径、格式、SHA-256、字节大小、行数、列名和预览元数据。两个模型支持 `to_dict()` / `from_dict()`，manifest 使用 `schema_version=1`；同一项目拒绝重复 ID 或来源路径。

```text
src/or_discovery/
  __init__.py / __main__.py
  config.py       环境变量、dotenv 与配置校验
  errors.py       可由 CLI 展示的异常
  models.py       项目和数据集模型
  ingest.py       CSV 与可选 PDF / Parquet 导入
  llm.py          LLMAdapter、Mock、OpenAI 兼容 HTTP
  storage.py      只创建新文件的 JSON 持久化
  cli.py          argparse 命令入口
tests/            unittest 测试
examples/         可直接导入的示例 CSV
```

## 测试

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe -m or_discovery --help
& .\.venv\Scripts\or-discovery.exe --version
& .\.venv\Scripts\python.exe -m or_discovery doctor
```

测试使用临时目录和模拟的 HTTP 传输，不使用真实 API Key，不调用真实 LLM。可选依赖的成功与缺失分支通过替身验证；若本地已安装可选库，还会运行真实 PDF / Parquet 文件测试。未安装的可选库对应的真实文件测试会明确跳过。

Windows 受限沙箱可能阻止 `tempfile` 创建目录后的访问。遇到 `PermissionError` 时，先确认虚拟环境和当前目录，再在获得授权的非沙箱进程中重试安装或测试。无需清空已有环境。

当前系统使用本地 JSON、SQLite、多个独立 CLI 和受限研究工作流。没有引入 LangGraph、复杂多 Agent 或 Web 服务。它不提供任意 CSV 自动数学定理发现；M4.5/M4.6 核验仍受真实审批、精确定义、固定环境和安全执行边界约束。

