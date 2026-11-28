# Milestone 2：Research Agent 核心能力实施记录

实施日期：2026-11-26（Asia/Shanghai）。工作区：`C:\Users\Administrator\Documents\ChatGPT\吃饭了`。

**已完成此次批准的最小核心闭环：项目上下文 → 恢复会话 → 全部 messages 总预算 → 统一 LLM Adapter → 回答 Critic → 不可变轮次记录。** 支持同一会话多轮研究、跨进程恢复、项目及会话隔离、结构化实验记录和按需 Library Hub 只读检索。

最终完整 unittest：**192 项，190 通过、2 项可选依赖测试跳过、0 失败、0 错误**。另实际执行 **26 条 CLI 命令、48 项检查，全部通过**。旧 CSV ResearchRecord v1、CSV run/show 和 Library Hub 保持兼容。

本次先读取 AGENTS.md、历史审查及源码/测试，再编写验收测试并确认失败，随后实现。历史 [MILESTONE_2_AUDIT.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/MILESTONE_2_AUDIT.md) 保持原样；没有以改写历史结论代替开发证据。

## 1. 实际新增与修改文件

| 变更 | 文件 | 实际职责 |
| --- | --- | --- |
| 新增 | [agent_models.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/agent_models.py) | 独立的 Session、Turn、Context、来源、预算、Critique、Experiment schema；失败与预算异常；消息长度核算 |
| 新增 | [research_context.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/research_context.py) | 项目资料聚合、来源校验、材料/历史选择和最终消息总预算 |
| 新增 | [research_memory.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/research_memory.py) | 会话持久化与恢复、轮次链、实验、项目隔离、独占写入及会话锁 |
| 新增 | [research_agent.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/research_agent.py) | ask 控制器、现有 Adapter 工厂接线、后置 Critic、成功和失败轮次保存 |
| 新增 | [research_critic.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/research_critic.py) | 假设、证据、引用、不确定性、明显越界断言及部分数值冲突的规则检查 |
| 新增 | [agent_cli.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/agent_cli.py) | 创建、提问、继续、历史、会话查询、实验保存/查询的薄 CLI |
| 增量修改 | [cli.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/cli.py) | 导入并挂接 agent 命令组；保留原有命令分支 |
| 新增 | [agent_helpers.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/agent_helpers.py) | 独立临时项目材料和 Spy Adapter 测试辅助 |
| 新增 | [test_agent_context.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_agent_context.py) | 11 项项目上下文、来源及预算测试 |
| 新增 | [test_agent_memory.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_agent_memory.py) | 9 项会话/实验持久化、隔离和冲突测试 |
| 新增 | [test_research_agent.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_agent.py) | 12 项多轮、恢复、Adapter、失败和旧 CSV 兼容测试 |
| 新增 | [test_research_critic.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_critic.py) | 10 项正常/异常回答、引用、统计、越界及 Lean 证明状态测试 |
| 新增 | [test_agent_cli.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_agent_cli.py) | 7 项 CLI 操作、跨进程继续、错误处理和输入只读测试 |
| 新增 | [MILESTONE_2_IMPLEMENTATION.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/MILESTONE_2_IMPLEMENTATION.md) | 本实施记录及操作说明 |

验证文件全部新增于 [validation/milestone-2-implementation](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-implementation)：

- `baseline-files.json`、`original/cli.py`：修改前 943 个文件的 SHA-256 清单及原 CLI 备份。
- `development-checkpoints.json`：开发中实际测试运行的结构化观察汇总，包括实现前失败与边界失败；它不是完整原始日志。
- `unittest-results.log`：最终全量 unittest 原始输出。
- `cli_smoke.py`：真实控制台/模块入口的离线验证脚本；重复运行必须用 `--output` 指定新的目录。
- `cli-demo/`：真实创建的项目会话、实验、关联文档、CSV 研究记录、每条 CLI 输出和 `results.json`。
- `verify_workspace.py`：源码/测试位置清单、已有文件保留核对及差异生成脚本；输出采用独占创建。
- `verification/source-test-inventory.json`：当前定义/测试的位置及哈希；`preservation-check.json`：基线保留核对；`cli.patch`：CLI 可审查差异。
- [verification/file-changes.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-implementation/verification/file-changes.json)：上述新增文件、实际验证产物和修改文件的完整逐文件清单，包含哈希；该清单自身单独列出以避免循环自哈希。

基线核对：**943 个文件中 942 个哈希未变，仅原有 cli.py 按授权增量修改，0 删除**。旧测试、工作流、记录模型、LLM/config、Library Hub、注册表、第三方参考源码、历史报告及历史验证产物均未修改。独立 industrial-agent、既有归档、私有配置、虚拟环境和字节码不在该清单范围内；没有对其实施开发、安装或升级操作。

## 2. 核心接口与实际行为

| 能力 | 实现入口 | 验收证据 |
| --- | --- | --- |
| ResearchContextBuilder | [ResearchContextBuilder.build](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/research_context.py:164) | 自动加入项目名称/描述、全部关联数据集元数据、CSV 全文件统计/有限预览、显式文档、相关记录、实验及选定库的检索结果；11 项 context 测试通过 |
| 多轮 ResearchAgent | [ResearchAgent.ask](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/research_agent.py:25) | 同会话第二轮实际包含第一轮问答；恢复后继续；不同项目/session 不串话；控制台验证跨独立进程运行 |
| 总上下文预算 | [message_chars](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/agent_models.py:62)、ContextBudget 和 Builder | system、问题、材料、历史、角色及 JSON 开销统一核算；长材料+长历史、200 列 CSV、必需内容超限均有测试 |
| Research Memory | [ResearchMemory](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/research_memory.py:24) | Session 项目快照、连续 turn 序号/父引用、失败轮次、跨进程恢复、实验及旧 CSV 记录关联 |
| 可替换 LLM | [ResearchAgent 初始化](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/research_agent.py:15) | 复用 LLMAdapter、create_adapter；可注入 Spy/Fake；默认 Mock 无需 Key、不联网 |
| OpenAI-compatible 接线 | [环境配置及 HTTP 替身集成测试](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_research_agent.py:54) | 五个原有环境变量经 Settings 和工厂进入新 Agent；核对请求 URL、model、认证头和 timeout；新记录保存该 provider 并可恢复 |
| Research Critic | [ResearchCritic.evaluate](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/research_critic.py:34) | 实际读取回复及被选中来源，产生 findings、severity、verdict、recommendation，随轮次保存 |
| 薄 CLI | [agent_cli.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/agent_cli.py:18) | 7 项新 CLI 测试及 26 条实际新旧 CLI 命令全部通过 |

服务层使用示例：

```python
from or_discovery.agent_models import ContextBudget, LibraryReference
from or_discovery.research_agent import ResearchAgent
from or_discovery.research_context import ResearchContextBuilder
from or_discovery.research_memory import ResearchMemory
from or_discovery.storage import read_project

memory = ResearchMemory(".or-discovery/research-memory")
session = memory.create_session(
    read_project("validation/project-with-dataset.json"),
    papers=["validation/milestone-2-implementation/cli-demo/associated-note.md"],
    libraries=[LibraryReference("EconCSLib", "Nash")],
)
agent = ResearchAgent(
    memory,
    context_builder=ResearchContextBuilder(ContextBudget(24000, 6000, 8)),
)
first = agent.ask(session.id, "描述需求数据，并说明来源和不确定性。")
second = agent.ask(session.id, "继续上一轮，列出尚未得到证据支持的假设。")

# 在另一进程中使用相同 memory 路径和 session.id：
resumed_agent = ResearchAgent(ResearchMemory(".or-discovery/research-memory"))
third = resumed_agent.ask(session.id, "接着讨论实验设计。")
```

ask 返回 ResearchTurn，包含 session/project/turn ID、sequence、parent_turn_id、回答、provider/model、上下文 messages、来源及选取状态、预算、Critic、状态和实际保存路径。失败时写入 failed 轮次再抛出 AgentTurnFailed 或 ContextBudgetExceeded；CLI 返回 2。失败只记录阶段、异常类型及固定安全说明，不保存任意服务端错误文本、traceback 或配置密钥。

资料关联属于 session 的不可变项目快照：创建时显式指定论文、研究记录与库；不会扫描工作区的未授权文档，也不会把其他会话历史自动混入当前会话。旧记录与其他新 Agent 轮次可显式关联，但必须属于相同项目。

## 3. CLI 使用方法

在 PowerShell 中：

```powershell
Set-Location -LiteralPath 'C:\Users\Administrator\Documents\ChatGPT\吃饭了'
$env:OR_DISCOVERY_LLM_PROVIDER = 'mock'
$env:OR_DISCOVERY_LLM_API_KEY = ''
$memory = '.or-discovery/research-memory'

# 每次 create 产生一个新会话，不改写输入项目。
$created = (& .\.venv\Scripts\or-discovery.exe agent --memory $memory create `
  --project .\validation\project-with-dataset.json `
  --paper .\validation\milestone-2-implementation\cli-demo\associated-note.md `
  --library EconCSLib --library-query Nash) | ConvertFrom-Json
$sessionId = $created.id

& .\.venv\Scripts\or-discovery.exe agent --memory $memory ask $sessionId `
  --question '概括 demand 的统计、来源和限制。'
& .\.venv\Scripts\or-discovery.exe agent --memory $memory continue $sessionId `
  --question '继续上一轮，哪些结论还需要检验？' `
  --max-context-chars 12000 --max-source-chars 3000 --max-history-turns 4

# history/show 包含每轮回复、来源、预算、Critic 和失败状态。
& .\.venv\Scripts\or-discovery.exe agent --memory $memory history $sessionId
& .\.venv\Scripts\or-discovery.exe agent --memory $memory sessions

# 实验 JSON 的必需字段：hypothesis, method, parameters, metrics, result, limitations。
# 可选字段：seed, research_record（路径）, experiment_id（UUID）。
& .\.venv\Scripts\or-discovery.exe agent --memory $memory experiment-add $sessionId `
  --file .\validation\milestone-2-implementation\cli-demo\experiment-input.json
& .\.venv\Scripts\or-discovery.exe agent --memory $memory experiments $sessionId
# 将 experiments 返回的真实 id 传给 experiment-show：
# & .\.venv\Scripts\or-discovery.exe agent --memory $memory experiment-show $sessionId $experimentId
```

以上创建示例是 Mock 离线调用。模块入口 `& .\.venv\Scripts\python.exe -m or_discovery agent ...` 使用相同参数。`continue` 是 ask 别名；关闭终端后重新指定同一个 memory 路径和会话 ID 即可继续，不必再次 create。`--project-id` 可用于 ask/history 额外核对项目归属，或在 sessions 中筛选。

OpenAI-compatible 继续通过现有配置提供，不另建配置系统：

- OR_DISCOVERY_LLM_PROVIDER
- OR_DISCOVERY_LLM_BASE_URL
- OR_DISCOVERY_LLM_MODEL
- OR_DISCOVERY_LLM_API_KEY
- OR_DISCOVERY_LLM_TIMEOUT_SECONDS

配置读取仍由 Settings.from_env 完成；进程环境优先于 dotenv，根 CLI 的 `--env-file` 仍在命令组前使用。只有 ask/continue 需要初始化模型配置，查询会话和保存人工实验不需要 Key。本次 OpenAI-compatible 验证全部通过 HTTP 替身完成，未调用真实付费 API。

## 4. 实际运行的多轮会话

完整命令、退出码、输出及断言记录：[cli-demo/results.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-implementation/cli-demo/results.json)。输入文档明确标为验证材料，未将其冒充真实论文。

- 实际项目：`ef028c81-ad7b-4b54-b272-dbede1be089a`，来自原有示例 manifest；输入文件哈希保持不变。
- 实际会话：`ede4925f-1720-4640-92a7-1d6429844563`。
- 实际实验：`0ebd14cb-bd51-4a17-8abf-5e5a83dfb09d`；假设、方法、参数、指标、结果、限制及旧 CSV 记录哈希均已保存。

| 轮次 | 实际请求/操作 | 实际结果 |
| --- | --- | --- |
| 1 | “第一轮：描述 sample.csv 的 demand 统计，说明来源和有限样本的限制。” | 默认 Mock 回复并保存；上下文包含项目、CSV 的 mean=120、关联文档、旧 CSV 记录和 EconCSLib 来源 |
| 2 | 独立进程 continue：“第二轮：继续第一轮讨论，区分描述统计和普遍最优性证明。” | 实际请求中包含第一轮问题和原回复，parent_turn_id 指向第一轮 |
| 3 | 保存实验后，再用独立进程提问：“第三轮：结合保存的实验记录回顾假设、方法、参数、指标与局限。” | 从磁盘恢复历史；结构化实验作为带哈希的来源进入上下文 |
| 4 | 2,000 字符问题，max_context_chars=900 | 在模型调用前拒绝；保存 context 阶段 failed 轮次和 requested_budget；CLI 退出 2 |
| 5 | continue，max_context_chars=2600、max_source_chars=450、max_history_turns=1 | 恢复失败前的有效历史并继续；最终全部消息共 2,290 字符，裁剪和省略的材料均记录理由 |

4 个 completed 轮次的默认 Mock 都是回显，其 Critic 结果均为 **warn**，没有被伪装成有证据的科研答案。Mock 的用途是离线流程验收。结构完整、有效引用的 Spy 回答可通过基础检查；无效引用、缺少假设、明显越界和统计冲突会产生相应 findings，详见新增 Critic 测试和最终日志。

查看此次已经生成的记录：

```powershell
& .\.venv\Scripts\or-discovery.exe agent `
  --memory .\validation\milestone-2-implementation\cli-demo\memory `
  history ede4925f-1720-4640-92a7-1d6429844563

& .\.venv\Scripts\or-discovery.exe agent `
  --memory .\validation\milestone-2-implementation\cli-demo\memory `
  experiment-show ede4925f-1720-4640-92a7-1d6429844563 0ebd14cb-bd51-4a17-8abf-5e5a83dfb09d
```

## 5. 上下文预算与来源处理

默认 ContextBudget：`max_chars=24000`、`max_source_chars=6000`、`max_history_turns=8`。

硬预算的精确定义是：最终 `[{'role': ..., 'content': ...}, ...]` 使用 `json.dumps(..., ensure_ascii=False)` 序列化后的字符数。它包含全部 system、当前问题、历史、材料，以及角色、引用头和 JSON 转义开销；不是仅对单来源限制。它不计算 HTTP 外层 model 字段或网络字节数。保存的 used_chars 与实际传给 complete 的 messages 逐项对应，加载时重新校验。

选择顺序为：完整 system 和当前问题必需；项目摘录优先；接着保留最近有效问答（最多配置轮数，历史部分最多分配总预算的一半）；再依次填充数据集、显式文档/研究记录、实验及关联 Library Hub 检索结果。每个来源内容受 max_source_chars 限制，引用头仍计入全局预算；每个历史问题/回答摘录也受该内容上限限制。越早的材料类别优先，当前不使用语义打分。

局部和总量冲突时缩短摘录；来源头和最低内容都放不下时省略。历史按最近优先选取后按时间顺序回放；失败轮次保存在链中但不会作为有效问答回放。裁剪的历史在实际请求中带 `[history excerpt truncated]` 标记。source 清单保留 included/truncated/omitted/missing/unreadable/stale 状态、reason 和 original_chars；即使未进入请求的来源仍能在返回和保存的记录中审查。

来源记录保留 citation ID、路径、SHA-256、提交号（适用时）、locator、license 和 proof_status。项目/实验使用快照或记录 ID 定位，未知字段明确保留 unknown。文件在关联后发生变化会标为 stale，不会静默替换为新版本；读取前后也核对哈希。缺失文件、可选 PDF 依赖缺失、读取异常、库无匹配等都会记录状态及理由。

完整 system 和当前问题本身放不下时，抛 ContextBudgetExceeded，不调用模型；失败轮次仍保存请求预算。`estimated_tokens=ceil(used_chars/4)` 明确标记 `token_estimate_is_approximate=true`，只是启发式估计，不承诺精确匹配任何模型窗口。

## 6. Critic 的实际检查

Critic 是回答后的实际规则处理，不是固定免责声明：

| finding | 触发条件 | 严重度 |
| --- | --- | --- |
| missing-assumptions | 未提供有内容的 Assumptions/假设栏目 | warning |
| missing-uncertainty | 未提供有内容的 Uncertainty/限制栏目 | warning |
| missing-evidence | 缺少证据栏目，或没有引用被选中的实质材料 | warning |
| unknown-citation | 回答引用的 `[src:...]` 不在此次实际选中来源中，包含部分畸形引用 | error |
| overgeneralization | 明显声称所有策略普遍/全局最优，或把有限证据表述为普遍证明 | error |
| unverified-formal-claim | 将被引用且 proof_status 非 verified 的 Lean 材料说成内核验证通过 | error |
| statistic-conflict | 可识别的“列名 mean/sum/min/max = 数值”与被引用的数据集计算事实冲突 | error |

规则识别中英文基本栏目；空标题不算完整说明。明确表示不能据此证明的回答不会仅因提及最优性被错误标为越界；“not just”也不会被当作否定普遍断言。

返回 verdict=pass/warn/review-required、findings（code/severity/message/reference_ids）及复核建议；这些值随每个 completed 轮次保存。**所有 Critique 都固定 formal_verification=false**；pass 仅表示这些基础检查通过，不能作为数学证明或模型正确性的认证。

## 7. 持久化位置与兼容性

默认根目录是 `.or-discovery/research-memory`；本次实际示例隔离保存在 [cli-demo/memory](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-implementation/cli-demo/memory)：

```text
<memory>/sessions/<session UUID>/
  session.json
  turns/00000001.json
  turns/00000002.json
  ...
  experiments/<experiment UUID>.json
```

session.json 包含不可变项目快照和明确关联的文件哈希/库查询；turn 使用独立 `record_type=agent_turn`、`schema_version=1`，包含问题、回复、请求及来源、预算、Critic 和失败状态；实验使用 `record_type=research_experiment`。序号、父轮次、项目/session 身份在恢复时校验。写入使用新文件独占创建；会话锁覆盖构建、模型调用和保存，避免两个 ask 同时竞争下一轮。已有文件冲突报错，不覆盖。

旧 CSV 使用原 ResearchRecord v1、两条 system/user 输入和 Mock-only 校验；相关源码没有修改。新版 session/turn 记录独立支持不同 provider，不通过删除旧限制冒充多轮。旧 CSV 结果可只读关联到同项目 session/实验。

Library Hub 注册、列表、领域/类型筛选及检索模块没有修改。EconCSLib 使用原 LeanAdapter 只读 search；本次真实会话检索到 ExtensiveGame.IsBehaviorNashEq 等声明，保留提交号 `7cf3a05abbad108bdda61e018444aa58995e47cc`、源码 SHA-256、文件与行号及 `proof_status=not-checked`。没有安装 Lean、调用 Lean 构建、执行 EconCSLib 仓库代码或把它当 Python 求解器；can_execute/can_verify 均维持 false。

## 8. 测试与验证结果

实际执行命令：

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

最终原始输出：[unittest-results.log](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-implementation/unittest-results.log)。

```text
Ran 192 tests in 2.808s
OK (skipped=2)
```

| 范围 | 测试数 | 结果 |
| --- | --- | --- |
| 原有基线 | 143 | 141 通过，2 跳过 |
| 新增项目上下文 | 11 | 全部通过 |
| 新增 Memory | 9 | 全部通过 |
| 新增 ResearchAgent | 12 | 全部通过 |
| 新增 Critic | 10 | 全部通过 |
| 新增 Agent CLI | 7 | 全部通过 |
| 合计 | 192 | 190 通过，2 跳过，0 失败/错误 |

跳过的仍是原有真实 PDF/Parquet 可选依赖测试（pypdf、pyarrow 未安装），没有安装依赖来改变该结果。全量测试沿用已确认的非沙箱执行方式，避免 Windows 临时目录权限限制；没有降低断言或改动旧测试。

TDD 开发观察：实现前 148 项发现 5 个新验收模块的导入错误；初版 184 项通过并跳过 2 项；边界扩展后 192 项暴露 3 个失败、2 个错误，已修复历史裁剪标记、失败预算记录、无效实验引用输入、畸形引用及 not-just 断言识别，再运行全部 192 项通过。记录见 [development-checkpoints.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-2-implementation/development-checkpoints.json)。

实际 CLI 26 条：控制台/模块/agent 帮助、doctor、旧 CSV run/show、创建会话、ask、跨进程 continue、第三轮恢复、history、sessions、实验添加/查看/列表/冲突、超预算失败与继续、library list/show/domain/type/retrieve、原 project show、CSV import、旧 CSV 输出冲突。48 项退出码和行为检查全部通过；每条输出独立保存在 cli-demo/commands/，没有覆盖旧产物。

Python：**3.12.9**，Windows 10 build 19043；复用虚拟环境 **`C:\Users\Administrator\Documents\ChatGPT\吃饭了\.venv`**。未增加基础运行依赖，未升级环境，未调用真实付费 API，未保存/打印真实 API Key。

## 9. 当前限制与下一阶段

1. Mock 是确定性回显，只能验证流程；真实模型输出质量尚未通过实际服务联调。本次 OpenAI-compatible 验证覆盖配置、HTTP 替身、保存及恢复。
2. 上下文采用确定性来源顺序、前缀摘录和最近轮次；长论文的关键条件可能在后文，裁剪会明确标记，但没有语义检索、自动摘要或精确 tokenizer。
3. Critic 是栏目、来源和少量断言/数值模式检查，可能漏检或误报，不能验证一般数学推理、定理假设蕴含关系或 Lean 证明。引用存在也不等于引用内容足以支持结论。
4. 基础 CSV 会重新执行全文件统计；Parquet 仅使用已导入元数据/预览，不新增计算执行功能。PDF 沿用可选 PaperAdapter，当前真实 PDF 解析未安装依赖验证，单文件仍受原静态读取器 2 MiB 限制。
5. 会话材料关联与项目快照在创建时固定；新增/变更材料可创建新 session 并显式关联同项目旧记录。尚无会话编辑、分叉或跨会话自动语义回忆。
6. JSON 文件独占追加与会话锁提供本地并发保护，不是事务数据库或断电原子提交。进程被强制终止后可能留下 .write.lock；需先核对写入状态再人工处理，不会自动删除锁或已有记录。
7. 实验接口保存结构化元数据并关联 CSV 研究记录，不执行任意实验脚本、Python 外部库或 Lean 仓库代码。

下一阶段可先人工评估典型研究问题与 Critic 的误报/漏报，再按论文片段定位需求改进检索和摘录，并加强中断写入恢复；本次未开发 Knowledge Graph，也未引入 LangGraph 或复杂多 Agent。
