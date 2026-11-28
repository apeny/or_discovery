# OR-Discovery CSV 研究工作流

研究入口串起 CSV 导入、全量描述统计、Mock LLM 交互和研究记录保存。沿用工作区 `.venv` 和已有 LLM Adapter、项目模型、CSV 导入器、JSON 持久化。基础运行仍只依赖 Python 标准库，没有引入 LangGraph 或多 Agent。

为遵守已有文件保护约定，本次使用新增模块入口，原有 28 个文件保持原样。原 `or-discovery` CLI 继续支持已有命令；研究命令使用 `python -m or_discovery.research`。当前 editable 安装可以直接发现新增模块，无需重新安装。

## 直接运行

在工作区根目录的 PowerShell 中执行，输出路径须尚不存在：

```powershell
& .\.venv\Scripts\python.exe -m or_discovery.research run examples/sample.csv --project-name "供应链需求研究" --question "需求和单位成本的分布有什么特点？" --output projects/research-first.json
& .\.venv\Scripts\python.exe -m or_discovery.research show projects/research-first.json
```

第一条命令完成整条流程并保存研究 JSON，标准输出也是完整记录。`show` 读取并校验保存的记录，读取时无需原始 CSV 或 LLM 配置。再次研究时换一个输出文件名；每次运行都有独立的研究 ID，已有文件始终拒绝覆盖。

已有项目也可以作为输入：

```powershell
& .\.venv\Scripts\python.exe -m or_discovery.research run examples/sample.csv --project validation/project-with-dataset.json --question "检查当前数据的需求分布" --output projects/research-existing.json
```

输入项目保持只读，其内容克隆到研究记录中。同一路径、相同 SHA-256、相同行数和列名的数据集复用原 ID；同一路径内容已变化时，需创建新项目来记录这一版数据。`--project` 与 `--project-name` 互斥。

编码和分隔符支持与原 CSV 导入一致：

```powershell
& .\.venv\Scripts\python.exe -m or_discovery.research run path/to/input.csv --encoding gb18030 --delimiter ";" --question "数据质量如何？" --output projects/research-gbk.json
```

## 分析内容与计算口径

- 遍历 CSV 的全部数据行；导入器的前 5 行预览不参与替代全量统计。
- 保存行数、列数、缺失单元格数，以及每列的缺失数、缺失比例和类型提示。
- 空字符串、纯空白为缺失值；`NA`、`null` 等字面字符串保留为观测值，不自动视为缺失。
- 每列区分 `numeric`、`text`、`mixed`、`empty`。混合列的数值统计仅覆盖其有效数值部分。
- 数值统计包含有效数值个数、和、最小值、最大值、均值、总体标准差；标准差采用总体口径，不是样本标准差。
- NaN、Infinity、超出浮点表示范围的数值单独计数并排除，不写成非标准 JSON 数字。数值和溢出时保存 null 并附警告。
- 使用 50 位精度的 Decimal 在线累计，再以 JSON 浮点数呈现统计，结果属于近似描述统计。每列只保留最多 5 个、各最多 120 字符的示例值，不保存完整数据表。
- 分析前后校验来源 SHA-256，并检查行数、列名和导入预览，检测到变化时中止，避免保存不一致的研究记录。为复用原导入模块和执行一致性检查，会对文件进行多次线性读取。

示例数据 `examples/sample.csv` 的需求列实际结果为：3 行，合计 360，均值 120，最小值 90，最大值 150；单位成本均值约 4.8333333333。描述统计由 Python 计算。

## Mock 与配置

沿用 `config.py` 的配置加载、dotenv 与环境变量优先级；全局 `--env-file` 放在 `run` 前。工作流要求 provider 为 `mock`，默认配置无需密钥。若现有环境已指定其他 provider，可显式设置后运行：

```powershell
$env:OR_DISCOVERY_LLM_PROVIDER = 'mock'
```

流程将研究问题和已经计算的统计放入提示词，调用现有 `LLMAdapter.complete()`，保存实际发送的两条消息及回复。Mock 返回 `[mock] ...` 的确定性回显；同一输入、问题和模型的回复一致。它用于验证完整交互链路，不代表独立生成或验证过的研究结论，不执行优化求解。工作流拒绝调用真实 provider，也不保存配置中的 API Key。

## 研究记录

单个 UTF-8 JSON 文件包含：

| 字段 | 内容 |
| --- | --- |
| `record_type` / `schema_version` | `research_run` / `1` |
| `workflow_version` | `csv-research-v1` |
| `id` / `status` | 唯一研究 ID / `completed` |
| `question` | 本次研究问题 |
| `started_at` / `completed_at` | 包含时区的 UTC 时间 |
| `project` / `dataset_id` | 项目、数据集和导入预览快照，以及本次分析的数据集引用 |
| `analysis` | 全量描述统计与来源 SHA-256 |
| `interaction` | 原始 system/user 消息、Mock 回复、provider、模型及 usage |
| `steps` | import、analysis、llm 三个步骤及完成时间 |
| `limitations` | Mock 和描述统计的解释范围 |

保存前校验记录版本、数据集引用、统计来源、计数、步骤与时间顺序以及 JSON 可序列化性。输出路径冲突时在导入与模型调用前报错，最终保存仍使用独占创建，防止并发覆盖。输入或模型调用失败时不生成完成状态的研究记录。

## Python 接口

```python
from pathlib import Path
from or_discovery.config import Settings
from or_discovery.records import read_record
from or_discovery.workflow import run_research

record = run_research(
    Path("examples/sample.csv"),
    question="需求分布如何？",
    project_name="示例研究",
    output=Path("projects/research-python.json"),
    settings=Settings(),
)
restored = read_record("projects/research-python.json")
assert restored.id == record.id
```

## 验证

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe -m or_discovery.research --help
& .\.venv\Scripts\or-discovery.exe --help
```

当前研究入口支持单个 CSV。PDF / Parquet 仍保持原有可选导入能力；此次没有扩展其研究分析流程。

