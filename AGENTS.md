# OR-Discovery 工作约定

- 本工作区根目录的新工程是 OR-Discovery；`industrial-agent/` 与已有归档是独立的原有资产，未经用户明确要求不得改动。
- 保留既有文件。新增持久化输出采用独占创建，路径冲突时报错；禁止静默覆盖、清空虚拟环境或删除用户数据。
- 使用 Python 3.11+ 和工作区 `.venv`，优先直接调用 `.venv/Scripts/python.exe`。
- 基础运行依赖保持为标准库。PDF 的 `pypdf` 与 Parquet 的 `pyarrow` 必须维持可选、延迟导入。
- 配置统一从 `config.py` 读取。密钥只通过进程环境或未提交的 `.env` 提供；不得写入源码、日志、测试快照和文档。
- LLM 接口统一为 `LLMAdapter.complete`，默认 Mock。测试必须离线，HTTP 使用替身；不引入 LangGraph 或复杂多 Agent。
- `ResearchProject` / `DatasetAsset` 的 manifest 保持版本化和 JSON 可序列化，时间戳包含时区。
- 新增行为使用 `unittest` 验证。修改后运行 `.venv/Scripts/python.exe -m unittest discover -s tests -v`，并检查模块入口和控制台入口。
- 文档和示例命令应能在 Windows PowerShell 中运行。遇到问题先检查环境、定位并修复，再报告实际结果。

