# Milestone 2：Research Agent 完整审查

审查日期：2026-11-26（Asia/Shanghai）。审查对象为当前工作区 `src/or_discovery/` 与 `tests/` 的实际实现。

**结论：Milestone 2 尚未完成。8 项能力中，3 项已完成、3 项部分完成、2 项未完成。当前可以运行单次 CSV 研究、调用统一 LLM 接口并保存结果，但还不能作为具备项目上下文、多轮会话记忆和回答审查能力的 Research Agent 验收。**

本次仅审查、运行现有测试和离线诊断，未修改生产代码或既有测试。缺失功能的最小修改计划列在后文，尚未执行，等待确认。没有开发 Knowledge Graph。

## 1. 审查方法与范围

- 先读取 AGENTS.md，再核对源码；没有用 README 中的名称或功能描述代替实现证据。
- 扫描全部 24 个 Python 源模块的定义、类和调用边界，建立源代码/测试位置清单；重点逐行检查 workflow、research、records、models、storage、llm、config、ingest、analysis 和 Library Hub 的读取/检索限制。
- 检查现有 16 个测试模块中的 143 项测试，并实际运行完整测试集。
- 对项目上下文、跨轮历史、长上下文、OpenAI-compatible 配置和回答审查做独立离线诊断。诊断结果与现有 unittest 分开记录，不把诊断伪装成已经存在的功能测试。
- 没有调用真实模型服务、使用真实 API Key、安装依赖、执行第三方项目或修改 Library Hub/CSV 工作流。

完整源码与测试定义清单：[source-test-inventory.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-audit/source-test-inventory.json)。未发现 ResearchContextBuilder、ResearchAgent、ResearchCritic 或等价的项目会话控制实现；这一判断同时由实际流程和诊断验证，不仅依据类名搜索。

## 2. 功能状态总表

| # | 能力 | 状态 | 实际实现与主要缺口 |
| --- | --- | --- | --- |
| 1 | ResearchContextBuilder | **部分完成** | 单个 CSV 的统计和问题会被组装进提示词；没有独立 Builder，也没有自动聚合项目说明、其他数据集、论文、历史研究或 Library Hub 材料 |
| 2 | ResearchAgent 多轮研究对话 | **未完成** | 当前每次 run 是一次独立调用；没有 session、ask/chat、历史载入或跨轮状态 |
| 3 | 统一、可替换 LLM Adapter | **已完成** | 有 ChatMessage、LLMResponse、LLMAdapter Protocol、两个实现及工厂；属于同步文本接口层，Agent 接线尚未实现 |
| 4 | OpenAI-compatible 环境变量配置 | **已完成** | Base URL、Model、API Key、超时均可配置，HTTP 行为有离线验证；旧 CSV 研究入口和旧记录模型仍强制 Mock |
| 5 | 默认免 Key 的 Mock Adapter | **已完成** | 默认 mock/mock-v1，无需 Key、不联网；回复为确定性回显，不代表科研推理能力 |
| 6 | Context Management | **部分完成** | 存在行数、片段和源文件的局部限制；没有最终请求总预算、会话裁剪、材料优先级或模型窗口管理 |
| 7 | Research Memory | **部分完成** | 保存单次问题、提示词、回复、统计和来源快照；没有多轮会话记忆、自动回忆、问题库或结构化实验日志 |
| 8 | Research Critic | **未完成** | 只有提示词要求与固定 limitations 文本，没有回答后置检查器、结构化评价或相关功能测试 |

“已完成”仅针对该行所要求的接口或配置能力，不表示整体 Research Agent 已完成，也不表示真实模型服务已联调。

## 3. 逐项源码、测试与诊断证据

### 3.1 ResearchContextBuilder：部分完成

实际流程位于 [workflow.py:23](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/workflow.py:23)。项目在第 47–65 行创建或克隆，单个 CSV 在第 56–67 行导入和分析，提示词在第 69–74 行直接拼接为两条消息。

当前传给模型的内容是固定 system 指令，以及“本次问题 + 选中 CSV 的全量统计 JSON”。项目快照虽然保存在记录中，但项目名称、描述、其他已有数据集没有自动进入提示词。统计中的 dataset_id 还被显式移除，来源仍可通过统计中的 SHA-256 与保存的记录追踪。

[ResearchProject 的字段，models.py:99](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/models.py:99) 只有 name、description、id、datasets、created_at。PDF 可以作为 DatasetAsset 保存，但项目没有独立的论文/研究记录引用表，当前工作流也不会遍历已有 PDF 预览、论文文本或其他项目材料。Library Hub 已能独立检索资料，但没有被该流程自动调用。

现有测试证据：

- [test_end_to_end_saved_record_contains_data_analysis_and_interaction，test_research_workflow.py:26](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_workflow.py:26)：证明单次统计和问题进入提示词并保存。
- [test_existing_project_is_cloned_and_unchanged_asset_id_is_reused，test_research_workflow.py:39](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_workflow.py:39)：证明项目克隆、ID 复用；没有断言项目全部材料进入模型上下文。
- [test_existing_project_manifest_is_read_without_modification，test_research_cli.py:55](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_cli.py:55)：证明输入项目只读；不等于 ContextBuilder 已实现。

本次诊断：构造含名称、描述标记和另一真实 CSV 数据集的项目，再研究 sample.csv。保存的项目快照有 2 个数据集，但提示词中项目名称、项目描述和另一数据集标记均不存在。

**剩余工作：** 提供可单独测试的项目级 Builder；自动装配项目元数据、选定材料与相关历史；输出材料来源、选取/省略说明和上下文预算，而不是仅在 run_research 内拼接 JSON。

### 3.2 ResearchAgent：未完成

[run_research，workflow.py:23](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/workflow.py:23) 每次只调用一次 `complete()`，没有接收历史、session_id 或前一轮结果的参数。[research.py:19](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/research.py:19) 的 CLI 只提供 run/show，没有 chat、resume 或 session 命令。

底层 LLMAdapter 可以接收多条 ChatMessage，但“调用方能手工传入消息列表”和“Agent 自动维护多轮研究会话”是两件事。

现有测试证据：

- [test_repeated_input_has_same_statistics_and_mock_reply，test_research_workflow.py:93](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_workflow.py:93) 检查两次独立运行的结果一致，且记录 ID 不同；不验证多轮历史。
- [test_installed_module_runs_from_another_directory_and_record_reopens，test_research_cli.py:98](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_cli.py:98) 检查 run 后能 show；重开 JSON 不等于恢复对话。
- [test_mock_is_deterministic_and_uses_last_user_message，test_llm.py:18](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_llm.py:18) 证明 Mock 选取最后的 user 文本，没有验证研究会话状态。

本次诊断：在同一个项目上连续运行两个不同问题，第二次仍只有 system/user 两条输入，没有第一轮问题，也没有 session_id。把 assistant 回复和后续 user 问题加入旧记录后，ResearchRecord.from_dict 拒绝该多轮结构。

**剩余工作：** 增加 ResearchAgent.ask 或等价控制器，绑定项目与会话，调用 Builder、载入历史、调用可替换 Adapter、执行 Critic、持久化当前轮，并能够重启后继续会话。

### 3.3 LLM Adapter：已完成基础同步接口

源码证据：[ChatMessage，llm.py:15](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/llm.py:15)、[LLMResponse，llm.py:27](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/llm.py:27)、[LLMAdapter，llm.py:38](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/llm.py:38)、[create_adapter，llm.py:106](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/llm.py:106)。

统一接口是 `complete(messages: Sequence[ChatMessage]) -> LLMResponse`，两个实现返回 content、model、provider、usage。消息角色与空内容有校验，工厂根据 Settings.provider 选择实现。没有引入大型 SDK。

现有测试：[test_factory_selects_real_adapter，test_llm.py:38](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_llm.py:38)、[test_http_request_and_unified_response，test_llm.py:41](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_llm.py:41)、[test_invalid_messages_are_rejected，test_llm.py:30](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_llm.py:30) 及 Mock 确定性测试均通过。

边界：这是同步、非流式、文本 Chat Completions 接口；没有工具调用、任务规划或 Agent 生命周期。它可以复用，不需要为补齐 Research Agent 再重写一套 LLM 接口。

### 3.4 OpenAI-compatible Adapter：配置与传输已完成，研究链路未接通

配置位于 [Settings，config.py:43](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/config.py:43)、[Settings.from_env，config.py:79](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/config.py:79)。进程环境变量优先于 dotenv。

| 环境变量 | 已实现行为 |
| --- | --- |
| OR_DISCOVERY_LLM_PROVIDER | mock / openai-compatible |
| OR_DISCOVERY_LLM_BASE_URL | 拼接 `/chat/completions` 前的 Base URL，去掉末尾斜杠并校验 URL |
| OR_DISCOVERY_LLM_MODEL | 请求的模型名称；真实 provider 必须显式指定 |
| OR_DISCOVERY_LLM_API_KEY | 构造 Bearer 认证；真实 provider 必填；repr 和安全诊断隐藏实际值 |
| OR_DISCOVERY_LLM_TIMEOUT_SECONDS | 有限正数超时 |

[OpenAICompatibleAdapter.complete，llm.py:76](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/llm.py:76) 实际构造 HTTP POST，请求包含 model/messages 和认证头；处理 HTTP/连接错误、异常响应和响应体大小，并拒绝转发认证重定向。

测试证据包括 [test_dotenv_supports_bom_quotes_and_environment_precedence，test_config.py:15](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_config.py:15)、[test_real_provider_requires_explicit_model_and_key，test_config.py:45](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_config.py:45)、[test_key_is_hidden_from_repr_and_safe_configuration，test_config.py:55](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_config.py:55)，以及 llm.py 对应的工厂、HTTP、错误与重定向测试。

本次额外离线诊断把环境变量设置为自定义 Base URL、模型和随机生成的测试凭证，用传输替身确认三者都进入请求，且安全配置不泄漏凭证。没有调用真实服务，所以具体服务/模型的在线兼容性仍未验证。

**必须区分的集成缺口：** [workflow.py:41](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/workflow.py:41) 主动拒绝非 Mock；[records.py:72](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/records.py:72) 也拒绝保存非 Mock 回复。[test_real_provider_is_rejected_before_model_or_import，test_research_workflow.py:79](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_workflow.py:79) 和 [test_real_provider_configuration_does_not_trigger_network，test_research_cli.py:88](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_cli.py:88) 明确测试了这一限制。现有独立 llm 命令可以使用该 Adapter，但它不管理项目或多轮研究。

**剩余工作：** 新 ResearchAgent 支持注入/选择现有 Adapter，并使用 provider-neutral 的会话记录；不能只解除旧流程的 Mock 判断，就声称 Agent 已完成。

### 3.5 Mock Adapter：已完成

[Settings 默认值，config.py:44](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/config.py:44) 为 mock/mock-v1，api_key 默认空；[MockLLMAdapter，llm.py:50](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/llm.py:50) 仅做确定性回显，不使用网络或认证。

证据：[test_defaults_are_mock_without_credentials，test_config.py:11](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_config.py:11)、[test_mock_is_deterministic_and_uses_last_user_message，test_llm.py:18](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_llm.py:18)、[test_mock_llm_from_cli，test_cli.py:49](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_cli.py:49) 和 CSV 端到端测试均通过。

其作用是验证接口与流程。回显历史中最后一个 user 文本不代表能够理解论文、基于多轮内容推理或完成研究任务。后续多轮测试应使用 Spy/Fake Adapter 检查历史是否正确传入，而不是把 Mock 的回显当成科研质量证据。

### 3.6 Context Management：部分完成

已存在的局部限制：

| 材料/位置 | 当前限制 | 不是哪种能力 |
| --- | --- | --- |
| [CSV 导入，ingest.py:19](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/ingest.py:19) | 只保留前 5 行预览 | 不限制列数或最终提示词总长度 |
| [统计示例，analysis.py:48](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/analysis.py:48) | 每列最多 5 个、各 120 字符的例值 | 仍为所有列输出统计，列多时总量持续增长 |
| [PDF 预览，ingest.py:55](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/ingest.py:55) | 前 3 页、约 2,000 字符 | 是导入预览，不是项目论文的自动装配与总预算 |
| [Library Hub，adapters/base.py:54](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/libraries/adapters/base.py:54) | 源文件 2 MiB，正文片段 12,000 字符，签名 4,000 字符；检索 limit 为 1–100 | 不是多个片段、历史与问题合并后的 LLM 输入预算 |
| [HTTP 响应限制，llm.py:69](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/llm.py:69) | 最多 8 MiB 响应体 | 不是输入 context window，也不是输出 token 配额 |

此外，[PaperAdapter._read，paper_adapter.py:19](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/libraries/adapters/paper_adapter.py:19) 的 PDF 路径会先提取全文再分段，不能用片段长度限制推断整篇论文的上下文或提取内存已受控。

现有 [test_preview_is_bounded_but_all_rows_are_counted，test_ingest.py:27](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_ingest.py:27)、[test_statistics_use_all_rows_beyond_import_preview，test_analysis.py:17](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_analysis.py:17) 和 [test_empty_queries_and_invalid_limits_are_rejected，test_library_adapters.py:145](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_library_adapters.py:145) 只证明各自局部行为。[test_response_size_limit_is_enforced，test_llm.py:70](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_llm.py:70) 测试的是响应字节数。没有总上下文预算、历史淘汰或长论文/研究记录装配的测试。

本次诊断：2,290 字节、200 列、1 行的合法 CSV，经过现有研究流程生成 **63,852 字符**的两条提示词，没有总预算或裁剪记录。这个数是字符数，不是 token 数；它不证明超出某个具体模型窗口，但证明当前流程没有声明并执行总量上限。

**剩余工作：** 在最终 messages 上执行硬长度预算，包含 system、问题、材料和历史；按来源设置配额、保留引用、明确标记省略与裁剪；对无法容纳的必需内容报错。标准库 MVP 可先提供字符硬上限，token 估计必须标记为近似，不能伪称已精确适配所有模型窗口。

### 3.7 Research Memory：部分完成

[ResearchRecord，records.py:29](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/records.py:29) 已保存研究问题、项目/数据集快照、统计、system/user 消息、单个回复和执行时间。[to_dict，records.py:91](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/records.py:91) 与 [save/read_record，records.py:131](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/records.py:131) 提供版本化 JSON 持久化；[storage.py:12](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/storage.py:12) 独占创建，拒绝覆盖。

但 [records.py:65](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/records.py:65) 要求恰好两条消息且角色只能是 system/user；[records.py:72](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/records.py:72) 要求 provider=mock。没有 session_id、turn_id、历史追加/查找/恢复、按项目回忆或问题状态管理。当前流程失败时不会保存失败研究记录，解析器也只接受 completed。

现有测试：[test_full_record_round_trip，test_research_records.py:17](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_records.py:17)、[test_saved_record_can_be_read_without_the_original_csv，test_research_records.py:25](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_records.py:25)、[test_bad_schemas_and_provenance_are_rejected，test_research_records.py:43](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_records.py:43)、[test_saving_existing_output_preserves_the_original_record，test_research_records.py:81](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_records.py:81) 均通过；[test_llm_failure_leaves_no_completed_record，test_research_workflow.py:72](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_workflow.py:72) 也明确验证了失败时没有完成记录。

CSV 分析可以视作一类简单数据实验结果，但不存在独立的 hypothesis、method、parameters、seed、metrics、outcome 等实验记录结构，也没有执行/查询实验的研究记忆接口。JSON 结果快照只是 Memory 的基础，不等于已经实现多轮 Research Memory。

**剩余工作：** 新增会话与轮次记录及恢复查询；以不可变新文件追加，保留项目/来源关联；研究问题和实验引用持久化，错误保留状态而不假装 completed。保持旧 ResearchRecord v1 可读，不把它强行改成多轮格式。

### 3.8 Research Critic：未完成

唯一接近的内容是 [workflow.py:71](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/workflow.py:71) 的 system 提示“说明数据质量限制”，以及 [records.py:18](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/records.py:18) 固定 limitations。它们不会读取回复来检查内容。

流程在 `complete()` 返回后直接构造并保存 ResearchRecord，没有模型假设清单检查、数据/文献引用核对、不确定性评估或复核反馈。统计有效性、来源哈希、JSON 格式校验属于输入/记录校验，不是回答 Critic。也没有正常/错误研究回答对应的 Critic 单元测试。

本次诊断用**审查专用替身**返回“少量数据已经证明所有库存策略在所有需求分布下全局最优”的无依据断言。现有流程原样保存为 completed，没有 critic/critique 字段，步骤仍只有 import、analysis、llm。

此诊断不是 Mock 正常输出，也不是实际研究结论；它只用于证明流水线没有后置 Critic。该记录被隔离保存在本次审查目录。

**剩余工作：** 增加 ResearchCritic，输入回答、研究问题与有来源的上下文，输出假设/证据/不确定性三个方面的结构化检查结果、严重度及复核建议，并随轮次保存。初版可以检查缺失栏目、无效引用和明显越界结论；规则检查不能宣称自动证明数学陈述正确。

## 4. 运行结果与证据文件

完整测试命令：

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

实际结果：

```text
Ran 143 tests in 1.320s
OK (skipped=2)
```

即 141 项通过、2 项跳过、0 失败、0 错误。测试沿用此前授权的非沙箱执行方式，以避免已经确认的 Windows tempfile 权限限制；没有更改测试或通过安装依赖消除跳过。

| 测试范围 | 数量 |
| --- | --- |
| CSV 分析 / 导入 | 13 / 17 |
| 配置 / LLM Adapter | 10 / 8 |
| 通用 CLI / 数据模型 / 持久化 | 10 / 6 / 4 |
| 研究 CLI / 研究记录 / 单次研究流程 | 8 / 8 / 10 |
| Library Hub | 49 |
| 合计 | 143 |

两个跳过项是 `test_real_pdf_when_dependency_is_installed` 和 `test_real_parquet_when_dependency_is_installed`，因为 pypdf、pyarrow 未安装。它们的位置为 [test_ingest.py:137](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_ingest.py:137) 与 [test_ingest.py:148](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_ingest.py:148)。

全部现有测试通过不等于 Milestone 2 通过：当前没有测试项目级 Builder、多轮 Agent、总上下文预算、会话恢复、实验记忆或 Critic。这些不是被跳过的测试，而是尚未实现对应测试与功能。

另做 5 项 CLI 检查：Library Hub list、show EconCSLib、按 lean 类型筛选、读取本次 CSV 研究记录、研究 CLI 帮助，均退出 0。离线诊断均没有真实 API 请求。

审查证据目录：[validation/milestone-2-audit](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-audit)。其中：

- [unittest-results.log](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-audit/unittest-results.log)：本次全部现有测试输出。
- [source-test-inventory.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-audit/source-test-inventory.json)：实际源码定义、测试方法与行号清单。
- [probes.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-audit/probes.json)：上下文、跨轮、长输入、Critic、环境配置与 CLI 的诊断结果。
- probe-run-1.json / probe-run-2.json：同一项目上两次独立运行的审查记录。
- probe-wide-context.json / fixtures/wide.csv：200 列上下文规模诊断。
- probe-critic-injected.json：专用于说明缺少后置 Critic 的注入记录，不作为研究知识使用。
- baseline-files.json / preservation-check.json：审查前哈希和 931 个既有文件不变的核对结果。

## 5. 最小补齐计划：先完成 Agent 核心闭环

以下是**待确认计划，不是已经实现的能力**。不引入 LangGraph、复杂多 Agent、数据库或 Knowledge Graph，不重写现有 Adapter，不把 Lean 检索变成代码执行。

### 第一步：先写会失败的核心验收测试

将本次诊断转为可维护测试，再实现新模块。优先覆盖：

1. 同一 session 第二轮的模型请求包含第一轮问答；新 session/不同项目不会串话。
2. 重启进程后能从磁盘恢复同一项目会话；重复写入不会覆盖既有事件。
3. 上下文包含项目名称/描述、明确选择的数据集与论文资料及相关历史，保留来源 ID/路径/哈希；缺少材料有说明。
4. 多论文、多数据集、长历史合并后仍满足总预算；必需问题超限时在调用 LLM 前报错，裁剪材料有明确标记。
5. Fake/Mock 和模拟的 OpenAI-compatible 回复都可经新 Agent 完成保存/重开，不使用真实付费 API。
6. 无效证据引用、缺少关键假设或不确定性、把有限数据外推为普遍证明的回答会产生 Critic finding；诚实说明数据不足的回答不会被机械地当成正确性失败。
7. 模型调用失败有可恢复的失败轮次记录；原有 143 项测试和 Library Hub/CSV CLI 继续通过。

### 第二步：新增五个小模块，保留旧数据契约

| 建议新增模块 | 最小职责 | 复用现有能力 |
| --- | --- | --- |
| `agent_models.py` | ResearchContext、ResearchTurn、Critique、最小实验引用结构 | ChatMessage、LLMResponse、项目/资产 ID |
| `research_memory.py` | 按 project_id/session_id 保存和恢复轮次；保存问题与实验记录/引用 | 独占创建 JSON 持久化、旧 read_record |
| `research_context.py` | ResearchContextBuilder；材料选择、来源清单、总字符预算和局部裁剪 | 项目快照、CSV 分析、论文读取、Library Hub 只读检索 |
| `research_agent.py` | ResearchAgent.ask；载入历史→构建上下文→complete→Critic→保存 | LLMAdapter 注入与 create_adapter |
| `research_critic.py` | 检查假设、证据引用和不确定性，返回结构化 findings | 上下文来源清单与计算出的统计 |

建议单轮返回结构化结果：回答正文、session/turn ID、使用与省略的来源、预算使用情况、Critic 结果和保存位置。Mock 继续作为默认后端；Spy/Fake Adapter 检查控制器传入的实际历史，避免用回显质量验证研究能力。

Memory 使用独立的新记录类型，保存 project/session/turn、前一轮引用、用户问题、模型回复、provider/model、来源和 Critic 结果。实验可先链接旧 CSV ResearchRecord，并记录假设、方法/参数、结果指标与限制；不增加自动执行任意代码的功能。

**兼容性关键点：** 旧 `run_research` 和 ResearchRecord v1 的 Mock-only、两条消息约定及读取行为先保持不变。新 Agent 使用 provider-neutral 的新轮次结构；不要简单删除旧校验，破坏已经稳定的 CSV 数据契约。

### 第三步：接入一个薄 CLI，并完成 Milestone 验收

只在确认后增加会话创建/提问/继续/查看入口，复用新 Agent 服务层。现有 research run/show、library 命令组、环境变量和持久化文件继续兼容。是否以 `research chat` 分支或独立 agent 入口暴露，可在实现时以最小增量确定。

上下文预算第一版以可核验的字符硬上限和每类材料配额为主，覆盖最终所有 messages；token 估计明确标注近似。旧材料采用相关片段/最近轮次和省略说明，不先引入昂贵的自动摘要链路。

Critic 第一版检查结构、引用合法性和已知统计的一致性，给出 pass/warn/review-required 等结果，并保留规则局限；不把“通过规则”当成数学证明或研究结论的真实性保证。

完成条件是上述核心验收场景实际通过，既有测试和 CLI 回归通过，审查表中 Builder、Agent、Memory、预算及 Critic 均有源码和测试证据后，再宣布 Milestone 2 完成。

## 6. 本次变更与停止点

本次仅新增本报告与 `validation/milestone-2-audit/` 中的审查证据、诊断输入/输出；没有修改任何原有源码、测试、Registry、CSV 输入或历史研究记录。931 个审查前登记文件哈希一致；虚拟环境、生成字节码和独立 industrial-agent 不属于该哈希清单，未对其执行开发或升级。

审查已完成，最小补齐计划待确认。**本次到此停止，不开始实现缺失功能，也不开展 Knowledge Graph。**
