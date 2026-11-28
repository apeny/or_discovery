# OR-Discovery Research Knowledge Graph 设计与已实现接口

日期：2026-11-26（Asia/Shanghai）。本文件描述已经实现并测试的 Milestone 3；实际运行、文件清单和验收证据见 [MILESTONE_3_IMPLEMENTATION.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/MILESTONE_3_IMPLEMENTATION.md)。

## 1. 架构与冻结边界

使用 Python 标准库 sqlite3、JSON、dataclasses、hashlib、collections 和 argparse。未安装 Neo4j、Lean 或大型依赖。新增包为 [knowledge_graph](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/knowledge_graph)。

```mermaid
flowchart TD
  Registry[Library Hub 元数据与 LeanAdapter 静态索引] --> Importer[LibraryGraphImporter 校验与版本快照]
  Importer --> DB[(SQLite 项目知识图谱)]
  Question[研究问题] --> Topics[确定性主题分析]
  Topics --> Retrieval[GraphRetriever 有界检索与 stale 检查]
  DB --> Retrieval
  Retrieval --> Context[GraphContextBuilder 来源与总字符预算]
  Context --> Agent[现有 ResearchAgent 与 LLMAdapter]
  Agent --> Critic[GraphResearchCritic]
  Critic --> Memory[现有会话和研究轮次 JSON]
```

Milestone 2 的 ResearchAgent、ResearchContextBuilder、ResearchCritic、Memory、数据模型、Adapter 和 agent CLI 源码均保持冻结。图谱接入通过其已有的 `context_builder` / `critic` 注入参数实现；只在根 CLI 中增加 graph 命令组接线，原版已备份并生成 patch。

`agent ask/continue` 继续使用原流程；显式使用 `graph ask` 才启用图谱扩展，也可在该入口指定 `--no-graph`。`ask` 只读图谱，不把模型回答自动写成定理或提高证据等级。

## 2. 节点、关系和项目归属

| 节点类型 | 含义 |
| --- | --- |
| ResearchQuestion | 具有来源的研究问题 |
| MathematicalModel | 显式记录的模型及其条件 |
| Definition | 定义或静态源级结构/类/实例等声明；具体 kind 保留在 metadata |
| Theorem | 定理/引理的**来源声明**；不代表系统已验证其正确性 |
| Algorithm | 有明确来源和技术性质的算法描述，不自动获得执行权限 |
| Paper | 论文、教材或技术文档，保留来源性质 |
| Library | 外部资源版本，或 entity_kind=module 的源模块 |
| Experiment | 有来源的实验记录、统计观察或相关引用 |
| Conjecture | 未经证明的猜想，不能由关系连接自动变成定理 |

Lean 的 theorem/lemma 导入为 Theorem；其他声明导入为 Definition，同时完整保留原 kind。不会把名称中含 Algorithm 的 Lean 定义自动解释成 Python 求解器。模块使用 Library 的 module 子类元数据表示，没有增加用户要求以外的 Module 节点类型。默认稳定入口的库版本节点和模块节点可以通过 metadata.entity_kind 区分。

关系类型为 contains、imports、references、cites、related_to、tested_by、supports。contains 表示来源中的包含/位置，imports 表示实际本地 import，references 可表示带出处的显式引用或标注为词法候选的声明引用，cites 表示有出处的文献关联。related_to、tested_by 和 supports 保存相关性、测试或支持证据，**都不表示数学证明**。

GraphNode 和 GraphEdge 都必须提供规范 project UUID、不可变记录 ID、来源列表、显式 evidence_level、时间戳及 JSON metadata。节点另含 node_type、title、content、domain、proof_status、snapshot_id；关系含 source_id、target_id、relation。

每个 Provenance 保留 source_id、path、sha256、repository_url、commit_hash、locator、license 和 source_url。未知字符串为 unknown；来源至少有一个可定位的路径、引用或 locator。模型校验形状与状态，不能代替对人工录入内容真实性的审查。

所有读接口都要求 project_id，SQL 使用参数绑定。关系端点通过 `(project_id, node_id)` 复合外键限制在同一项目。其他项目的节点不会出现在 search、neighbors、path、typed queries 或 Agent 上下文中。资源关联存于项目作用域的 snapshots 与 Library 节点，未修改冻结的 ResearchProject manifest schema。

## 3. 证据类别与正式定理隔离

这些类别是来源/验证方式，不是可自动升级的数值排名：

| evidence_level | 记录的事实 | 不代表什么 |
| --- | --- | --- |
| source_declared | 来源明确声明了该内容 | 系统认可该声明为真 |
| static_indexed | 静态索引确实提取了该声明/关联 | Lean elaboration 或证明检查成功 |
| experimentally_observed | 有实验或统计观察记录 | 对所有模型/样本的普遍证明 |
| literature_reported | 文献报告该论断 | 系统独立验证了论断 |
| human_asserted | 显式录入的人类断言 | 自动获得数学证明地位 |
| formally_verified | 为未来可信形式验证结果预留 | 当前已实现验证器或可人工随意勾选 |

本阶段没有受信任的形式验证器，因此应用入口拒绝写入 formally_verified 或 proof_status=verified。SQLite CHECK 再次阻止这两个值；正式定理视图 formal_theorems 仅选择同时具备二者的 Theorem，因此当前为空。Theorem 来源声明保留在普通图谱中，导入时 knowledge_status=unverified-source-declaration。

证据类别必须显式给出，不会从邻接节点、supports、related_to、许可状态、无 sorry 的源码或 LLM 回答推导。不可变行不提供升级操作；metadata 也不能覆盖显式 evidence/proof_status，或把关系标成 proof。未来引入形式验证需要新增可信验证协议及存储变更，当前没有隐藏的晋升入口。

## 4. SQLite Schema

默认数据库：[.or-discovery/knowledge.sqlite3](C:/Users/Administrator/Documents/ChatGPT/吃饭了/.or-discovery/knowledge.sqlite3)。schema_version/user_version=1，application_id=0x4F524B47。初始化使用独占创建，已有文件一律拒绝，不会把其他 SQLite 文件重新初始化。

核心 DDL 与实际实现一致：

```sql
CREATE TABLE snapshots (
 project_id TEXT NOT NULL, id TEXT NOT NULL, library_id TEXT NOT NULL,
 created_at TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(project_id,id)
);
CREATE TABLE nodes (
 project_id TEXT NOT NULL, id TEXT NOT NULL, node_type TEXT NOT NULL,
 title TEXT NOT NULL, evidence_level TEXT NOT NULL
   CHECK(evidence_level <> 'formally_verified'),
 proof_status TEXT NOT NULL CHECK(proof_status <> 'verified'), snapshot_id TEXT,
 search_text TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(project_id,id),
 FOREIGN KEY(project_id,snapshot_id) REFERENCES snapshots(project_id,id)
);
CREATE TABLE node_domains (
 project_id TEXT NOT NULL, node_id TEXT NOT NULL, domain TEXT NOT NULL,
 PRIMARY KEY(project_id,node_id,domain),
 FOREIGN KEY(project_id,node_id) REFERENCES nodes(project_id,id)
);
CREATE TABLE edges (
 project_id TEXT NOT NULL, id TEXT NOT NULL,
 source_id TEXT NOT NULL, target_id TEXT NOT NULL,
 relation TEXT NOT NULL, evidence_level TEXT NOT NULL
   CHECK(evidence_level <> 'formally_verified'),
 payload TEXT NOT NULL, PRIMARY KEY(project_id,id),
 FOREIGN KEY(project_id,source_id) REFERENCES nodes(project_id,id),
 FOREIGN KEY(project_id,target_id) REFERENCES nodes(project_id,id)
);
CREATE INDEX node_type_lookup ON nodes(project_id,node_type);
CREATE INDEX domain_lookup ON node_domains(project_id,domain,node_id);
CREATE INDEX edge_source_lookup ON edges(project_id,source_id,relation);
CREATE INDEX edge_target_lookup ON edges(project_id,target_id,relation);
CREATE INDEX snapshot_library_lookup ON snapshots(project_id,library_id);
CREATE VIEW formal_theorems AS SELECT * FROM nodes
 WHERE node_type='Theorem'
 AND evidence_level='formally_verified' AND proof_status='verified';
```

payload 是经模型校验、版本化的完整 JSON，保存来源、内容和必要元数据；应用层校验枚举、UUID、有限 JSON 数值及来源形状。node_domains 提供领域筛选，不依赖 JSON1 扩展。每个表的 UPDATE 和 DELETE 都有拒绝触发器，例如：

```sql
CREATE TRIGGER immutable_nodes_update BEFORE UPDATE ON nodes
BEGIN SELECT RAISE(ABORT,'Graph records are append-only'); END;
```

一次 Library 导入的 snapshot、模块、声明、领域和关系在单一事务内插入，外键失败会整体回滚。重复 ID 拒绝替换；同一资源版本的重复导入由确定性 ID 识别并返回已存在的快照。读连接使用 mode=ro 和 query_only，不创建缺失数据库。

包含全部真实索引、视图及 8 个不可变触发器的导出：[cli-demo/schema.sql](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-3-implementation/cli-demo/schema.sql)。实现：[store.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/knowledge_graph/store.py)。

## 5. Library Hub 导入与版本快照

接口：

```python
from or_discovery.knowledge_graph.library_import import LibraryGraphImporter
from or_discovery.knowledge_graph.store import GraphStore
from or_discovery.libraries.registry import LibraryRegistry
from or_discovery.storage import read_project

store = GraphStore(".or-discovery/knowledge.sqlite3")
# 仅新数据库调用 store.initialize()；本工作区默认 DB 已创建，不能重复初始化。
importer = LibraryGraphImporter(store, LibraryRegistry(".or-discovery/library-registry"))
result = importer.import_library(read_project("validation/project-with-dataset.json"), "EconCSLib")
state = importer.check_snapshot(result["project_id"], result["snapshot_id"])
```

当前自动资源导入器支持 LeanAdapter 的默认稳定静态索引。没有把 Python 库或论文强制送入 Lean 解析器；其他节点类型可通过显式 API/JSON 入图，跨语言自动导入属于后续扩展。

导入重新调用冻结的 LeanAdapter.index。提供已导出的 index-file 时，必须与当前真实 Registry 和重新提取的静态条目一致；篡改陈述、proof_status、许可证或提交信息的导出被拒绝。随后核对源哈希，并在入库前再次检查文件。没有运行 Lean、Lake、第三方脚本或 Python 外部库。

Library ID 使用现有 Registry 名称规范化键：NFC + casefold 后 SHA-256，前缀为 library:；它是 OR-Discovery 内部身份，不是伪造的上游项目 ID。声明字段均取自实际条目和 Registry：declaration_name、module_name（源路径派生）、source_file、line_range、repository_url、commit_hash、license、proof_status、evidence_level、source_hash。

快照包含项目 manifest 快照、resource 完整元数据、Registry 路径/元数据摘要、选中源码及许可/工具链文件的 SHA-256 清单、静态 index_hash、可选导出文件路径/原始哈希、声明数量及时间。版本摘要包含 resource、源码清单和真实索引；snapshot UUID 绑定 project_id、Library ID 和版本摘要，节点/关系 ID 进一步绑定该快照及来源位置。

stale 检查比较：

1. Registry 元数据是否改变或不可用。
2. 默认本地 import 闭包及根许可/构建元数据文件集合是否变化，包括原来不存在而后来可解析的本地 import。
3. 逐文件哈希、缺失和读取失败。
4. 可选保存索引文件是否改变或缺失。

current 仅表示这些本地来源与快照一致，不表示远端最新、不表示 Git 内容认证，也不表示证明验证。新版本新增快照，不覆盖旧节点。原 Registry 不提供更新操作，可用新的 Registry 目录登记新版本；检查旧版本相对新元数据时显式传 `--registry`。不会把“在另一个目录登记了新版本”偷偷解释成旧版本失效，Agent 可通过 snapshot_ids/--snapshot 明确选取版本。

## 6. EconCSLib 的实际接入

实际项目：`ef028c81-ad7b-4b54-b272-dbede1be089a`。快照：`151e4e00-7a9e-5003-837f-1044d7626044`。

| 字段 | 真实示例 |
| --- | --- |
| Library ID | library:c5b11bbdc588227e80da5c2646663a4ad12bbc2b5a358e1db3b873f119960586 |
| Declaration Name | ExtensiveGame.IsBehaviorNashEq.restrictSubgame_init |
| Graph Node ID | 0741c2ec-ff05-501e-9cf1-7bf9e4a1dae7 |
| Module Name | EconCSLib.GameTheory.ExtensiveGame.BehaviorStrategy |
| Source File / Line Range | EconCSLib/GameTheory/ExtensiveGame/BehaviorStrategy.lean，709–721 |
| Repository URL | https://github.com/gametheoryinlean/EconCSLib |
| Commit Hash | 7cf3a05abbad108bdda61e018444aa58995e47cc |
| License | Apache-2.0，沿用已经核实的 Registry 记录及其条件，不自动扩大复用许可 |
| Proof Status | not-checked |
| Evidence Level | static_indexed |
| Source Hash | 0783d2d6253c6a1249ad8010244222263a835292f6a5d7ecde42b1cb12973b24 |

实际导入 2,175 条声明：1,263 条 theorem/lemma 和 912 条其他定义/结构声明，加上 1 个库版本与 120 个模块，合计 2,296 个节点。关系有 2,295 条 contains、257 条 imports、3,229 条 references，共 5,781 条。所有这些节点的 evidence_level 都是 static_indexed，formally_verified=0。

references 从屏蔽注释/字符串的签名中提取唯一可定位的名字候选，保留 `resolution=lexical-candidate; not Lean elaboration`。这不是 elaborator 依赖分析，不应据此宣称一个定理由另一个定义或关系证明。外部 Mathlib import 仅保留原模块字符串，未捏造缺失源码/节点。库领域标签继承自 Registry，不是逐声明语义分类。

## 7. 查询接口与资源上限

```python
store.search(project_id, node_type="Theorem", domain="game-theory", keyword="Nash", limit=10)
store.get_node(project_id, node_id)
store.neighbors(project_id, node_id, relation="references", limit=10)
store.definitions_for_theorem(project_id, theorem_id, limit=10)
store.papers_for_algorithm(project_id, algorithm_id, limit=10)
store.conjectures_for_question(project_id, question_id, limit=10)
store.find_paths(project_id, start_id, end_id, max_depth=3, limit=3, max_visited=500)
```

类型精确筛选；领域忽略大小写；关键词使用参数化的字面子串，不将 %、引号或 SQL 文本解释成查询指令。普通查询 limit 为 1–100，offset 为 0–1,000,000；不提供无项目作用域的全库内容查询。

neighbors 的 limit 按关系行计，相邻节点去重。路径查询是有界 BFS 简单路径：深度 0–6、返回路径最多 100、默认最多 500 个状态且上限 2,000、每次扩展最多 50 条关系。结果带 max_depth、expanded_states、truncated 和 relationships_are_proofs=false。受限路径搜索可能漏掉分支上限之外的路径，不承诺穷尽整个图。

## 8. Research Agent 图谱检索

GraphRetriever 用少量中英词表和词法分词分析问题，不调用第二个 LLM。最多 6 个关键词 × 9 个类型 × 每类 2 个候选，防止大量定理挤掉论文/算法；再按类型轮转选种子并扩展邻域。输出默认最多 8 个节点、16 条关系、1 跳；可配置上限分别为 30、60、2。库快照在每次检索中按快照缓存检查；stale 节点排除并保留原因。snapshot_ids 可限制版本，domain 可限制领域。

GraphContextBuilder 将检索结果作为 knowledge-graph 来源，保留 src:graph:<node UUID> 引用、node_id、evidence_level、proof_status、来源路径/哈希/提交号/定位以及关联边。每个正文最多展示 4 条相关边，多余关系明确记录 relations_omitted；完整受限关系及检索边界保留在 facts。无匹配、不可读、stale、裁剪和省略均有记录。

它先为新增可信 system 规则预留精确的序列化字符差额，再调用冻结 Builder 选择项目、历史和材料，最后恢复调用者原预算并验证全部 messages。因此 graph 说明也计入硬预算。单来源、历史轮数和必需内容超限仍按 Milestone 2 处理，token 估计仍只是近似。

```python
from or_discovery.agent_models import ContextBudget
from or_discovery.knowledge_graph.integration import GraphContextBuilder, GraphResearchCritic
from or_discovery.knowledge_graph.retrieval import RetrievalConfig
from or_discovery.research_agent import ResearchAgent
from or_discovery.research_memory import ResearchMemory

agent = ResearchAgent(
    ResearchMemory(".or-discovery/research-memory"),
    context_builder=GraphContextBuilder(
        store, ContextBudget(24000, 6000, 8),
        config=RetrievalConfig(max_nodes=8, max_edges=16, max_depth=1),
    ),
    critic=GraphResearchCritic(),
)
turn = agent.ask(session_id, "Nash equilibrium 的相关定义、定理条件和限制是什么？")
```

GraphResearchCritic 复用原假设/证据/不确定性及无效引用检查，并实际检查“supports/related_to/图谱路径证明了结论”和“静态图谱来源已经过内核验证”等错误，产生 error finding 和复核建议，随原 ResearchTurn 保存。它仍是规则检查，不是一般数学证明检查器。

## 9. CLI

全部命令及实际运行见实施报告。图查询必须显式提供 --project-id，例：

```powershell
$projectId = 'ef028c81-ad7b-4b54-b272-dbede1be089a'
& .\.venv\Scripts\or-discovery.exe graph stats --project-id $projectId
& .\.venv\Scripts\or-discovery.exe graph list --project-id $projectId --type Definition --limit 5
& .\.venv\Scripts\or-discovery.exe graph search --project-id $projectId --keyword Nash --type Theorem
```

graph 还提供 init、show、neighbors、path、import-library、snapshots、check-snapshot、add-node、add-edge、ask。--db 可位于 graph 后或具体子命令后；默认 .or-discovery/knowledge.sqlite3。未知项目节点、非法预算/深度、重复写入、未验证的正式状态等均返回清晰错误，CLI 退出 2。

## 10. 已知限制与后续方向

- 当前自动导入聚焦 Lean 稳定静态索引，没有自动抽取任意论文参考文献、知识蓝图依赖或外部 Python 算法；其他节点/关系通过显式、有来源的 API/JSON 保存。
- 词法 references 可能漏检或误连，必须回读完整假设与源码。没有 Lean AST、elaboration、kernel 验证或自动数学知识认证。
- 关键词、类型配额和有限邻域不是语义检索；SQLite 子串匹配会扫描项目索引，适合当前规模，未对大规模图做性能承诺。truncated 表示配额可能截断候选，不等于证明没有其他知识。
- 多版本不会自动选择“最新”；调用者明确选择快照。手工节点的引用内容和实验解释需人工审查，图谱不会自动认可结论。
- SQLite 提供本地事务和追加记录，不包含账号鉴权、远程数据库服务、自动迁移或自动纠正旧记录；修订应新增记录/快照。

下一阶段优先建立人工复核的引用/检索评估集、补充论文与算法的真实来源关联，再设计带可信验证凭据的形式证明接入协议。未启用任何付费模型、Lean 安装或外部代码执行步骤。
