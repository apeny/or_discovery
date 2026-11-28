# Milestone 3：Research Knowledge Graph 实施记录

日期：2026-11-26（Asia/Shanghai）。工作区：`C:\Users\Administrator\Documents\ChatGPT\吃饭了`。

**已在现有工程上完成 SQLite 知识图谱核心、Library Hub/EconCSLib 接入、版本快照与 stale 检查、有界检索、可选 ResearchAgent 集成及 CLI。** 没有重新初始化项目。Milestone 2 核心源码和旧测试保持冻结，根 CLI 仅增加命令组接线，已有备份和 patch。

最终 unittest：**255 项，253 通过、2 项原有可选依赖跳过、0 失败/错误**。实际核心 CLI 验收 **47 条命令、74 项检查全部通过**；最终代码另做 5 条只读 CLI 复核。原 CSV、ResearchRecord v1、多轮会话恢复及 Library Hub 均无回归。

系统架构、完整设计、Schema、证据类别、检索上限和接口详见 [KNOWLEDGE_GRAPH_DESIGN.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/KNOWLEDGE_GRAPH_DESIGN.md)。

## 1. 开发前审查与基线

读取 AGENTS.md、MILESTONE_2_IMPLEMENTATION.md、LIBRARY_HUB_DESIGN.md、ECONCSLIB_REVIEW.md，并检查 ResearchAgent、ContextBuilder、Memory、Critic、LLM/配置、Library Registry/Adapters 及测试接口。测试方法/断言与源码定义的完整位置清单由源码 AST 生成，见后文验证目录。

开发前实际执行：

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

结果：192 项，190 通过、2 跳过，3.185 秒。原始输出：[baseline-tests.log](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/baseline-tests.log)。基线通过后才开始功能修改。

开发前对公开工程源码、测试、Registry、第三方参考材料、历史报告和验证文件建立 1,004 个文件的 SHA-256 基线，备份原 CLI。最终核对：**1,003 个文件未变，仅 src/or_discovery/cli.py 按授权增量修改，0 删除**。未改动原数据、第三方源码、Milestone 2 核心模块、旧测试或历史报告。industrial-agent、既有归档、私有配置、虚拟环境和字节码不在哈希清单范围内，未对其执行开发、安装或升级。

## 2. 实际新增与修改文件

| 变更 | 文件 | 职责 |
| --- | --- | --- |
| 新增 | [knowledge_graph/__init__.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/knowledge_graph/__init__.py) | 图谱包 |
| 新增 | [models.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/knowledge_graph/models.py) | 9 种节点、7 种关系、来源、显式证据类别及防止伪验证的模型约束 |
| 新增 | [store.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/knowledge_graph/store.py) | SQLite 新建、事务、不可变存储、项目隔离、类型/领域/关键词及有限路径查询 |
| 新增 | [library_import.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/knowledge_graph/library_import.py) | 真实 Lean 索引校验、库/模块/声明入图、资源版本快照、stale 检查 |
| 新增 | [retrieval.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/knowledge_graph/retrieval.py) | 确定性主题提取、类型配额、有界邻域检索和 stale 排除 |
| 新增 | [integration.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/knowledge_graph/integration.py) | 通过冻结的注入接口扩展 ContextBuilder 与 Critic，保留最终总字符预算 |
| 新增 | [graph CLI](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/knowledge_graph/cli.py) | 所有 graph 命令及显式可选图谱 Agent 入口 |
| 增量修改 | [根 cli.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/cli.py) | 导入、注册和执行 graph 命令组；原有命令保留 |
| 新增 | [graph_helpers.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/graph_helpers.py) | 临时项目、显式来源和本地 Lean 文本夹具 |
| 新增 | [test_graph_store.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_graph_store.py) | 19 项模型/SQLite/隔离/路径测试 |
| 新增 | [test_graph_library.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_graph_library.py) | 13 项来源导入、真实 EconCSLib、版本、stale、许可及回滚测试 |
| 新增 | [test_graph_retrieval.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_graph_retrieval.py) | 8 项主题、类型公平配额、上限、项目隔离与只读检索测试 |
| 新增 | [test_graph_agent.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_graph_agent.py) | 12 项上下文、预算、恢复、Critic 和离线 Agent 集成测试 |
| 新增 | [test_graph_cli.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_graph_cli.py) | 11 项全部 CLI 功能、错误、冲突及控制台/模块入口测试 |
| 新增 | [KNOWLEDGE_GRAPH_DESIGN.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/KNOWLEDGE_GRAPH_DESIGN.md) | 系统架构、SQLite Schema、数据和接口设计 |
| 新增 | [MILESTONE_3_IMPLEMENTATION.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/MILESTONE_3_IMPLEMENTATION.md) | 本实施记录 |
| 新增 | [.or-discovery/knowledge.sqlite3](C:/Users/Administrator/Documents/ChatGPT/吃饭了/.or-discovery/knowledge.sqlite3) | 已导入真实声明的默认数据库，以及逻辑隔离的验收项目 |

全部本次验证产物新增于 [validation/milestone-3-implementation](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation)：

- `baseline-files.json`、`original/cli.py`、`baseline-tests.log`：修改前文件基线、原 CLI 和测试。
- `tdd-*-before.log`、`tdd-category-fairness.log`、`tdd-metadata-policy.log`、`tdd-source-set-stale.log`：实现前或边界修复前实际失败证据。
- `core-*.log`、`library-tests*.log`、`retrieval-tests*.log`、`agent-tests.log`、`cli-tests.log`、`stale-integration-tests.log`：逐模块运行结果，保留中间发现的问题，不覆盖日志。
- `full-tests-first.log`、`unittest-results.log`、`unittest-results-final.log`：阶段性和最终全量输出；**最终以 unittest-results-final.log 为准**。
- `cli_smoke.py`、`cli-demo/`：实际 47 条 CLI 命令、74 项检查、5 轮会话、CSV 记录、显式图节点/关系输入、两个本地版本夹具、schema.sql 和 results.json。
- `verify_workspace.py`、`verification/`：冻结保留检查、源码/测试/断言位置、数据库完整性、最终 5 条 CLI 及上下文检查、CLI patch 和完整文件清单。

完整逐文件路径及哈希：[verification/file-changes.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/verification/file-changes.json)。CLI 差异：[verification/cli.patch](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/verification/cli.patch)。

## 3. 图谱和 Schema 的实际行为

默认路径 `.or-discovery/knowledge.sqlite3`，Python **3.12.9**、SQLite **3.45.3**；继续使用工作区 `.venv`，基础运行依赖仍只有标准库。

SQLite 包含 snapshots、nodes、node_domains、edges 四张表，项目复合外键、类型/领域/关系索引、正式定理隔离视图和 8 个拒绝 UPDATE/DELETE 的触发器。记录 payload 保存完整版本化 JSON。实际 DDL：[schema.sql](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/cli-demo/schema.sql)。初始化使用独占创建，不重置已有文件；普通读查询使用只读连接，缺失数据库不会静默创建。资源导入单事务保存快照和全部节点/关系，外键失败测试验证整体回滚。

ResearchQuestion、MathematicalModel、Definition、Theorem、Algorithm、Paper、Library、Experiment、Conjecture 均可显式保存。每个节点和关系都有 project_id、来源列表、evidence_level、时间与元数据，关系不能连接另一个项目的节点。普通查询必须提供 project_id。

source_declared、static_indexed、experimentally_observed、literature_reported、human_asserted、formally_verified 是显式类别。当前没有可信形式验证器，formally_verified 预留但禁止写入，proof_status=verified 也被拒绝；普通 Theorem 是来源声明，正式视图当前为空。supports、related_to 或新关系不会升级节点，metadata 也不能绕过证据字段或声称关系就是证明。

## 4. EconCSLib 的真实接入结果

关联的是原有示例项目 `ef028c81-ad7b-4b54-b272-dbede1be089a`，没有修改其 manifest。

| 指标 | 实际值 |
| --- | --- |
| Library ID | library:c5b11bbdc588227e80da5c2646663a4ad12bbc2b5a358e1db3b873f119960586 |
| 资源快照 | 151e4e00-7a9e-5003-837f-1044d7626044 |
| 实际声明 | 2,175 |
| Theorem（theorem/lemma 来源声明） | 1,263 |
| Definition（其他声明及源级结构） | 912 |
| 库版本 + 本地模块节点 | 1 + 120 |
| 项目节点总数 | 2,296 |
| contains / imports / references | 2,295 / 257 / 3,229 |
| 关系总数 | 5,781 |
| 节点 evidence_level | 全部 static_indexed |
| formally_verified | 0 |
| 快照状态 | current（本地摘要与文件集合一致；不是证明验证或远端最新认证） |

真实示例节点：`0741c2ec-ff05-501e-9cf1-7bf9e4a1dae7`，名称 `ExtensiveGame.IsBehaviorNashEq.restrictSubgame_init`，模块 `EconCSLib.GameTheory.ExtensiveGame.BehaviorStrategy`，文件 `EconCSLib/GameTheory/ExtensiveGame/BehaviorStrategy.lean`，行 709–721。

保留提交 `7cf3a05abbad108bdda61e018444aa58995e47cc`、Apache-2.0、proof_status=not-checked、source hash `0783d2d6253c6a1249ad8010244222263a835292f6a5d7ecde42b1cb12973b24`、实际仓库 URL 和来源引用位置。完整条目、相关定义及运行输出：[theorem-with-definitions.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/cli-demo/commands/theorem-with-definitions.json)。

查询返回的定义包括 ExtensiveGame 与 ExtensiveGame.IsBehaviorNashEq。连接它们的 references 明确标记为词法候选，**不声称是经 Lean 解析或验证的证明依赖**。未知许可证在本地版本夹具中仍为 unknown，reuse_permission 仍为 unknown。

导出索引在导入时与 Registry 和重新读取的真实源码索引比较，不能注入伪造的 verified 状态。版本快照保存 source manifest、index hash、Registry 元数据摘要和可选索引文件哈希；stale 检查覆盖改变/缺失文件、元数据变化、读取失败、索引变化以及本地 import 闭包文件集合变化。旧版本保留，新版本追加。

## 5. 可直接运行的 CLI

以下 PowerShell 命令在工作区根目录执行。默认数据库已经创建，**不需要再次 init**。

```powershell
Set-Location -LiteralPath 'C:\Users\Administrator\Documents\ChatGPT\吃饭了'
$projectId = 'ef028c81-ad7b-4b54-b272-dbede1be089a'
$theoremId = '0741c2ec-ff05-501e-9cf1-7bf9e4a1dae7'
$definitionId = '84e98d33-73f7-5659-99fb-a9ee23084883'
$snapshotId = '151e4e00-7a9e-5003-837f-1044d7626044'

& .\.venv\Scripts\or-discovery.exe graph stats --project-id $projectId
& .\.venv\Scripts\or-discovery.exe graph list --project-id $projectId --type Definition --limit 5
& .\.venv\Scripts\or-discovery.exe graph search --project-id $projectId --keyword Nash --type Theorem --domain game-theory --limit 5
& .\.venv\Scripts\or-discovery.exe graph show $theoremId --project-id $projectId --related definitions
& .\.venv\Scripts\or-discovery.exe graph neighbors $theoremId --project-id $projectId --relation references --limit 5
& .\.venv\Scripts\or-discovery.exe graph path $theoremId $definitionId --project-id $projectId --direction out --max-depth 1 --limit 1
& .\.venv\Scripts\or-discovery.exe graph snapshots --project-id $projectId
& .\.venv\Scripts\or-discovery.exe graph check-snapshot $snapshotId --project-id $projectId

# 同版本重复导入返回 already_present=true，不替换已有记录。
& .\.venv\Scripts\or-discovery.exe graph import-library EconCSLib `
  --project .\validation\project-with-dataset.json `
  --index-file .\validation\library-hub\econcslib-index.json
```

--db 可指定另一个数据库；新数据库可 graph --db <新路径> init，或由 import-library 首次创建。其他支持的薄入口：

```powershell
# JSON 必须包含明确 project_id、来源、evidence_level 等完整模型字段。
# 完整可审查输入位于本次 cli-demo/inputs/，可用新 ID/项目准备自己的记录。
& .\.venv\Scripts\or-discovery.exe graph add-node --help
& .\.venv\Scripts\or-discovery.exe graph add-edge --help
# Algorithm → Paper、ResearchQuestion → Conjecture 的查询：
# graph show <algorithm UUID> --project-id <project UUID> --related papers
# graph show <question UUID> --project-id <project UUID> --related conjectures
```

模块入口 `& .\.venv\Scripts\python.exe -m or_discovery graph ...` 参数一致。list/search/typed 查询的 limit 最多 100；path 深度最多 6，状态数量上限 2,000，返回 truncated；不会无界展开整个知识库。

## 6. Research Agent 实际检索示例

在显式图谱入口中，流程为：确定性主题分析 → 项目内分类型检索 → 有界关联定义/论文/算法邻域 → stale 排除 → 保留节点 ID/来源/证据级别的 Context → 原 LLMAdapter → GraphResearchCritic → 原 Research Memory。

实际会话 ID：`14109777-6fef-4c60-83a7-3fb5f6251a2c`。保存根目录：[cli-demo/memory](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/cli-demo/memory)。

| 轮次 | 实际入口和行为 | 结果 |
| --- | --- | --- |
| 1 | 原 agent ask 讨论三行 demand 数据 | 保持原流程，写入 Mock 轮次 |
| 2 | 独立进程 graph ask，问题含 Nash equilibrium、definitions、assumptions、uncertainty | 实际请求中包含第一轮问答，3 个被选中的图谱来源进入最终请求，携带节点 ID、static_indexed 和原始来源 |
| 3 | 新进程 graph ask，max_context_chars=3000、max_source_chars=400、max_history_turns=1 | 最终全部 messages 为 **2,676 字符**；省略/裁剪图来源均有原因 |
| 4 | 再用原 agent continue | 原解析器成功恢复图谱增强轮次，sequence=4、父轮次正确 |
| 5 | graph ask --no-graph | 恢复同会话历史，关闭当前图检索，未产生 knowledge-graph 来源 |

全部使用免 Key 的 Mock，没有付费 API。Mock 回显只用于流程测试，不是研究结论。GraphResearchCritic 的反例测试使用 Spy 回答，实际捕获将 supports 当证明、把 static_indexed 当内核验证的断言并保存 review-required findings；formal_verification 始终为 false。

查看或继续此次真实会话：

```powershell
$memory = '.\validation\milestone-3-implementation\cli-demo\memory'
$sessionId = '14109777-6fef-4c60-83a7-3fb5f6251a2c'
& .\.venv\Scripts\or-discovery.exe agent --memory $memory history $sessionId

# 这条继续命令会按授权正常新增一轮，仍不修改已有轮次。
$env:OR_DISCOVERY_LLM_PROVIDER = 'mock'
$env:OR_DISCOVERY_LLM_API_KEY = ''
& .\.venv\Scripts\or-discovery.exe graph ask $sessionId --memory $memory `
  --question 'Nash equilibrium 的相关定义、定理条件和局限是什么？' `
  --snapshot $snapshotId --graph-limit 8 --graph-depth 1 `
  --max-context-chars 12000 --max-source-chars 3000 --max-history-turns 4
```

原 LLM 环境变量与 create_adapter 保持不变。图谱模式复用 ResearchAgent，服务层需成对注入 GraphContextBuilder 和 GraphResearchCritic；代码示例见设计文档。默认原 Agent 不访问图谱。

上下文硬预算继续按最终 messages 的 UTF-8 可表示 JSON 字符串字符数核算（ensure_ascii=False，包含角色、JSON 开销、完整 system、问题、历史、材料）。新增 graph system 规则先预留实际字符差额，不会在 M2 裁剪后额外塞入预算外指令；必需内容超限在模型调用前失败并保存失败轮次。token 估计仍明确只是启发式近似。

## 7. 数据与验证产物位置

- 默认 SQLite DB：[knowledge.sqlite3](C:/Users/Administrator/Documents/ChatGPT/吃饭了/.or-discovery/knowledge.sqlite3)。EconCSLib 项目与本地夹具项目逻辑隔离。
- 实际库/定理/路径、每条 CLI argv/退出码/JSON 输出及检查：[cli-demo/results.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/cli-demo/results.json) 与 commands/。
- 原研究数据只读；本次新的 CSV ResearchRecord v1：[legacy-csv.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/cli-demo/legacy-csv.json)。
- 本地人工节点、论文关联、猜想/实验关系及版本夹具在独立项目 `4869d9a3-6856-4465-9d93-cc24c6c736bf`，明确标记 validation_fixture。Paper 是本地技术说明，未冒充正式出版物；Conjecture 是验收用候选，不是已建立定理。两个本地 Lean 版本只作为文本读取，未执行，也未修改真实 EconCSLib 来制造 stale。
- 冻结哈希、源码和测试位置：[verification/preservation-check.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/verification/preservation-check.json)、[source-test-inventory.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/verification/source-test-inventory.json)。
- SQLite integrity_check、foreign_key_check、正式视图计数：[database-check.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/verification/database-check.json)。最终只读 CLI 和上下文检查位于同目录。

## 8. 测试与兼容性证据

各模块均先增加验收测试、确认缺失实现或边界失败，再实现/修复并运行对应模块测试。实际发现并修复：SQLite 插入占位符数量、Windows 测试连接释放、Lean 读取器对许可/构建文件的类型限制、定理候选挤掉其他类型、metadata 绕过证据标记、以及新本地 import 文件未触发 stale。中间失败日志保留，未以修改旧断言规避问题。

最终执行：

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

原始完整输出：[unittest-results-final.log](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/unittest-results-final.log)。

```text
Ran 255 tests in 30.991s
OK (skipped=2)
```

| 测试范围 | 数量 | 结果 |
| --- | --- | --- |
| 原有 Milestone 1/2 和 Library Hub | 192 | 190 通过、2 可选依赖跳过 |
| 新增 SQLite/模型/路径 | 19 | 全部通过 |
| 新增 Library 导入/版本 | 13 | 全部通过 |
| 新增主题/邻域检索 | 8 | 全部通过 |
| 新增 Agent/Context/Critic | 12 | 全部通过 |
| 新增 CLI | 11 | 全部通过 |
| 合计 | 255 | 253 通过、2 跳过、0 失败/错误 |

两项跳过仍为原有真实 PDF/Parquet 可选依赖测试，未安装 pypdf/pyarrow 来改变结果。测试沿用已确认的 Windows 非沙箱执行方式解决临时目录权限问题；HTTP 只使用已有离线替身。

| 用户验收项 | 实际测试/运行证据 |
| --- | --- |
| SQLite 节点与关系存储/重开 | test_graph_store：真实 SQLite round-trip、事务及不可变行测试 |
| 节点/关系查询 | 类型、领域、字面关键词、neighbors、3 类 typed queries |
| 项目隔离 | store/retrieval/Agent/CLI 的不同项目测试，实际 CLI 外项目 show 拒绝 |
| EconCSLib 导入 | 真实 2,175 条索引，与冻结源码和 Registry 一致 |
| 未知许可证 | unknown 与 reuse_permission=unknown 持久化；实际版本夹具验证 |
| 未验证 Lean 不晋升 | 模型、metadata、SQLite CHECK、空 formal_theorems 视图及 Critic 反例 |
| 资源版本和 stale | 追加新版本、原快照保持、源哈希/缺失/元数据/文件集合变化 |
| 路径查询 | 深度、方向、环、返回量上限；实际定理到定义的 1 跳路径 |
| Context 引用与证据 | node_id/evidence_level/hash/locator 保留，stale/不可读/省略原因 |
| 最终字符预算 | 长材料+长历史+graph system，总 messages <= 预算，必需内容超限拒绝 |
| ResearchAgent 图检索 | 原 Agent 注入新 Builder/Critic；Mock 免 Key、只读图谱 |
| CLI 全功能 | 11 项测试，47 条真实核心命令与 74 项检查，最终 5 条只读复核 |
| 旧多轮恢复 | 原 Agent → graph ask → 原 Agent continue 的实际 5 轮跨进程链 |
| 旧 CSV | 原 run/show、两条消息与 Mock-only 记录契约、输出冲突保持字节 |
| Library Hub | 原注册/筛选/Adapter 测试及 list/show/filter/retrieve CLI，can_execute/can_verify 继续 false |

## 9. 已知限制与下一阶段建议

1. formally_verified 只是受保护的预留类别，没有真实形式验证实现；当前正式定理知识为空。普通 Theorem 节点仅保留可追溯来源声明。
2. references 是词法候选，主题分析是词法/词表，邻域有限；不是 Lean 语义依赖或语义搜索，也不保证找到所有相关知识/路径。完整源码假设仍需复核。
3. 当前自动 Library 图导入聚焦 Lean；论文引用、blueprint 依赖、Python 算法的自动提取尚未实现。已有 9 种节点及 7 种关系可通过显式带来源 API/JSON 保存和检索。
4. graph ask 只读检索，不自动将答案中的猜想/定理写入正式知识。研究问题、模型、实验和文献的人工关联必须保留来源；验收用说明文档和候选节点已经隔离标记。
5. 资源版本不会自动选择最新；不同 Registry 中的新版本通过显式快照选择和相对该 Registry 的 stale 检查管理。current 表示本地一致，不能当成远端版本或证明认证。
6. Critic 的实际规则可以发现明显误用，但不能验证一般数学推理、引用蕴含关系、文献真伪或复杂语言中的全部越界断言。Mock 是回显，不代表研究质量。
7. SQLite 适合当前本地规模；尚未实现大型图性能优化、账号服务、自动 schema 迁移、记录纠错/废止和可信验证凭据协议。

下一阶段建议先构建人工标注的检索/引用评估集，复核词法边；再接入真实论文与算法来源及显式记录修订；最后设计可信验证凭据与隔离验证流程。没有安装 Lean、执行 EconCSLib、调用付费 API、增加大型依赖或改写历史审查报告。
