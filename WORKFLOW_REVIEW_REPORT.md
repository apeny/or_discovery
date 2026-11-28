# OR-Discovery 研究工作流审查与交付报告

日期：2026-11-26（Asia/Shanghai）。已完成原有文件审查、原测试复核、CSV 全量分析、Mock 交互、研究记录保存和端到端验证。

## 原有 28 个文件的审查

| 范围 | 文件数 | 审查结果 |
| --- | --- | --- |
| `src/or_discovery/` | 9 | 已逐一读取。配置、数据模型、CSV 导入、LLM Adapter 与独占创建持久化可直接复用；此前尚无全量统计和完整研究记录 |
| `tests/` | 8 | 已读取全部测试和辅助文件，复核离线性、临时文件隔离、输入保护及测试断言 |
| `.env.example`、`.gitignore`、`pyproject.toml` | 3 | 示例密钥为空；基础运行依赖为空；可选依赖与 editable 安装可支持新增模块 |
| `README.md`、`AGENTS.md`、`INITIALIZATION_REPORT.md` | 3 | 文档与既有初始化结果相符，保留历史内容；新增工作流文档单独交付 |
| `examples/sample.csv` | 1 | 3 行、4 列，示例可被正确导入及分析 |
| `validation/` 中原有 JSON 文件 | 4 | 已读取项目、资产及 CLI 验证记录；数据集 SHA-256、路径、行数和列名一致 |

原有 28 个文件本次均未修改，执行前后 SHA-256 全部相同。逐文件清单及前后哈希保存在 `validation/research-workflow/original-files-audit.json`。原有 `industrial-agent/` 和归档也未改动。

审查后补齐的功能缺口：导入预览不提供全量数据分析；独立的 `llm` 命令不关联项目或分析结果；项目/资产 manifest 不保存研究问题、模型交互和执行过程。新增代码将这些模块顺序连接，并为研究记录建立独立的版本化结构。

## 实际实现

新增 4 个模块，基础运行继续只使用标准库：

- `analysis.py`：统计全部 CSV 行，计算缺失率、列类型、有限数值的和/最小值/最大值/均值/总体标准差。使用 Decimal 在线累计，限制示例数量，处理 NaN、Infinity、数值和溢出，并核对导入预览、行列和分析前后指纹。
- `workflow.py`：导入 → 分析 → Mock LLM → 保存；支持新建项目或克隆原有项目，保持来源文件只读，复用未变更数据集的 ID。
- `records.py`：研究记录模型、完整 JSON 快照、版本与来源校验、读取和独占保存。
- `research.py`：新增 `python -m or_discovery.research run/show` 入口，支持编码、分隔符、研究问题、输入项目和新输出路径。

为遵守已有文件保护约定，旧 CLI 文件未修改。新研究入口通过当前 editable 安装直接运行；原模块和控制台入口仍通过验证。

保存的研究记录包含项目与数据集快照、来源 SHA-256、研究问题、全量统计、完整 system/user 提示词、实际 Mock 回复、模型信息，以及 import/analysis/llm 三个步骤的带时区时间戳。Mock 返回确定性回显，记录中明确标注它不代表独立生成或验证过的研究结论。

## 测试和实际运行

| 阶段 | 结果 |
| --- | --- |
| 开发前复核 | 55 项，53 通过，2 项可选集成测试跳过，0 失败/错误 |
| 新增测试 | 39 项全部通过：分析 13、研究 CLI 8、研究记录 8、工作流 10 |
| 最终完整 unittest | 94 项，92 通过，2 跳过，0 失败/错误；耗时 0.749 秒 |
| 实际 CLI 检查 | 10 项全部通过 |
| 原有文件保护 | 28 项哈希一致，变更数 0 |

两个跳过项仍为未安装 `pypdf` / `pyarrow` 时的真实 PDF / Parquet 集成测试，与新增 CSV 研究流程无关。既有可选导入的替身测试继续通过。所有 LLM 验证使用 Mock，没有调用真实模型服务，也没有保存 API Key。

完整测试命令为 `.venv\Scripts\python.exe -m unittest discover -s tests -v`。沿用此前获准的非沙箱测试方式，避免已确认的 Windows 临时目录权限问题。开发前和最终测试原始输出分别保存在 `baseline-tests.log` 与 `unittest-results.log` 中。

10 项 CLI 检查包括：研究帮助/版本、完整研究运行、记录重开、拒绝覆盖、使用既有项目继续研究、缺失 CSV 时不生成记录、旧模块版本、旧控制台帮助、旧控制台读取项目。详细结果见 `validation/research-workflow/cli-smoke-results.json`。

实际完成并保存了两次研究：

1. `validation/research-workflow/sample-research.json`：新建“供应链需求研究”，研究问题为“需求和单位成本的分布有什么特点？”。
2. `validation/research-workflow/existing-project-research.json`：克隆原有项目，复用其项目 ID 和数据集 ID，核查需求分布；输入项目内容保持不变。

示例分析结果：3 行、4 列；需求合计 360、均值 120、最小值 90、最大值 150、总体标准差约 24.494897；单位成本均值约 4.8333333333。统计由 Python 计算，Mock 交互附在同一研究记录中。

## 本次新增文件

共新增 16 个文件，原有 28 个文件保持原样：

```text
RESEARCH_WORKFLOW.md
WORKFLOW_REVIEW_REPORT.md
src/or_discovery/
  analysis.py
  records.py
  research.py
  workflow.py
tests/
  test_analysis.py
  test_research_cli.py
  test_research_records.py
  test_research_workflow.py
validation/research-workflow/
  baseline-tests.log
  cli-smoke-results.json
  existing-project-research.json
  original-files-audit.json
  sample-research.json
  unittest-results.log
```

操作命令、Python 接口、计算口径和记录结构详见 `RESEARCH_WORKFLOW.md`。当前新增研究流程面向单个 CSV；旧有 PDF / Parquet 可选导入能力保持原状。

