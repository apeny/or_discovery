# OR-Discovery MVP 初始化报告

执行日期：2026-11-26（Asia/Shanghai）。初始化已完成，工程位于当前工作区根目录。

## 实际环境

- 操作系统：Microsoft Windows 10，版本 10.0.19043，64 位。
- Python：3.12.9，MSC v.1942，AMD64。
- 当前目录：`C:\Users\Administrator\Documents\ChatGPT\吃饭了`。
- 虚拟环境：`C:\Users\Administrator\Documents\ChatGPT\吃饭了\.venv`。
- 虚拟环境解释器：`C:\Users\Administrator\Documents\ChatGPT\吃饭了\.venv\Scripts\python.exe`。
- pip：24.3.1。OR-Discovery 0.1.0 已以 editable 模式安装。
- 控制台入口：`.venv\Scripts\or-discovery.exe`；模块入口：`python -m or_discovery`。

开始时已存在 `.venv/`、`industrial-agent/` 和 `industrial-agent.rar`。虚拟环境解释器有效，但缺少 pip。因此保留并复用现有 `.venv`，通过 `ensurepip` 补齐 pip，没有重建、清空或改写原有虚拟环境配置。原有工程和归档文件没有修改。

## 实际创建的工程文件

以下是本次新增的 28 个工程文件、验证产物及本报告，不包含自动生成的字节码、安装元数据和 pip 自身文件。

```text
.env.example
.gitignore
AGENTS.md
INITIALIZATION_REPORT.md
README.md
pyproject.toml
examples/
  sample.csv
src/or_discovery/
  __init__.py
  __main__.py
  cli.py
  config.py
  errors.py
  ingest.py
  llm.py
  models.py
  storage.py
tests/
  __init__.py
  helpers.py
  test_cli.py
  test_config.py
  test_ingest.py
  test_llm.py
  test_models.py
  test_storage.py
validation/
  cli-smoke-results.json
  dataset.json
  project-with-dataset.json
  project.json
```

安装还生成了 `src/or_discovery.egg-info/`、虚拟环境内的包元数据和控制台入口。未创建含凭证的 `.env`。`.env.example` 的密钥为空，测试凭证在运行时随机生成，不包含真实 API Key。

## 已实现功能

- `Settings`：环境变量、dotenv、环境变量优先级、模型/URL/超时校验，以及隐藏密钥的诊断信息。
- `LLMAdapter`：统一的 `complete(messages)` 协议、确定性的离线 Mock、OpenAI 兼容非流式 HTTP 适配器；处理超时、HTTP 错误、无效响应与响应大小限制，不转发重定向认证头。
- `ResearchProject` / `DatasetAsset`：字段校验、带时区时间戳、JSON 序列化/反序列化、manifest 版本与重复数据集检查。
- CSV：流式统计、UTF-8 BOM、可选编码/分隔符、引号和字段内换行、头部与字段数校验、最多 5 行预览、文件大小和 SHA-256。
- PDF / Parquet：分别通过延迟导入的 `pypdf` / `pyarrow` 支持；缺少依赖时返回安装提示。Parquet 预览的非有限数值转换为 null。
- CLI：启动帮助、版本、doctor、LLM 调用、创建/读取项目、导入独立资产或关联到项目。
- JSON 输出以独占创建模式打开，文件路径冲突时退出码为 2，保留已有输出及源数据。
- 未引入 LangGraph 或复杂多 Agent；基础运行依赖为空。

## 实际验证结果

| 检查 | 实际结果 |
| --- | --- |
| `python -m unittest discover -s tests -v` | 55 项，53 通过，2 跳过，0 失败，0 错误；最终耗时 0.292 秒 |
| 模块入口与控制台入口、CLI 流程 | 14 项检查全部通过 |
| 示例 CSV | 3 行数据、4 列，成功生成 DatasetAsset 并关联到 ResearchProject |
| 拒绝覆盖、缺失源文件 | 按预期返回退出码 2；输入项目和 CSV 内容保留 |
| `python -m pip check` | `No broken requirements found.` |
| 已有文件保护核对 | 初始化前登记的 36 个文件 SHA-256 均相同，变更数为 0 |

哈希清单覆盖初始化前的可读文件，包括虚拟环境原有脚本/配置、原有工程文件、数据和归档；不包含 `.git`、`__pycache__` 和原有 `tests/.tmp` 临时目录。最初枚举时，原工程部分临时目录拒绝访问，调整为排除这些临时目录后完成清单检查，没有修改它们。

CLI 的 14 项检查覆盖：模块无参数启动、两个入口的帮助和版本、doctor、两个入口的 Mock 调用、项目创建、CSV 导入关联、项目读取、独立资产导入、拒绝覆盖、缺失文件错误。详细结果见 `validation/cli-smoke-results.json`。验证产物中的项目和资产 JSON 可直接用 CLI 查看。

两个跳过项是真实 PDF 与真实 Parquet 文件的集成测试，原因是本次没有安装可选的 `pypdf` / `pyarrow`。这些功能的解析替身测试及缺失依赖提示测试均已通过；安装对应 extra 后，再运行同一测试命令即可执行真实文件测试。真实 LLM 请求未联网验证；HTTP 格式、错误处理与隐藏密钥行为已用离线替身测试。

## 遇到并解决的问题

1. 既有 `.venv` 缺少 pip：使用 Python 自带的 `ensurepip` 成功补齐。
2. Windows 沙箱限制了 pip 和 unittest 对临时目录的访问：获得执行授权后，在非沙箱进程中成功安装并完成离线测试。
3. 首次非沙箱测试发现 Windows 文本写入将 LF 转为 CRLF，影响换行断言：修正测试样例写入方式，另增 CRLF 字段保留测试，最终测试通过。

## 直接运行

在工作区根目录执行：

```powershell
& .\.venv\Scripts\python.exe -m or_discovery --help
& .\.venv\Scripts\or-discovery.exe doctor
& .\.venv\Scripts\python.exe -m or_discovery project show validation/project-with-dataset.json
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

使用新输出文件名可以继续创建项目或导入数据；已有输出文件始终拒绝覆盖。配置和可选依赖安装说明见 `README.md`。

