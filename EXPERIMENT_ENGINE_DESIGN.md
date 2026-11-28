# M4.2 Experiment Engine：设计与实现

日期：2026-11-26（Asia/Shanghai）。模型和 Bellman 递推见 [OPTIMIZATION_ENGINE_DESIGN.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/OPTIMIZATION_ENGINE_DESIGN.md)。本引擎运行真实 DP，不依赖 LLM 或 Mock 生成数值。

## 1. 架构与独立数据契约

新增 [experiments 包](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments)，复用优化模型和冻结接口，不修改 M1–M3：

```mermaid
flowchart TD
  Config[完整模型配置与参数网格] --> Grid[验证全部组合]
  Grid --> Run[ExperimentEngine.run]
  Run --> DP[FiniteHorizonDP]
  DP --> Record[统一数值 ExperimentRecord]
  Record --> JSON[独占创建 JSON]
  JSON --> Replay[重新求解并比较]
  JSON --> Export[完整价值函数与策略 CSV/JSON]
  JSON --> Link[显式关联 Project / Research Memory / KG]
```

`experiments.models.ExperimentRecord` 是本阶段统一的**数值实验**契约。冻结的 M2 人工研究实验摘要、ResearchTurn 和 CSV ResearchRecord v1 保持原样，通过 integration.py 桥接，没有强行改写旧 schema。

模块职责：models.py 定义完整记录和校验；provenance.py 读取实际代码来源；storage.py 负责新文件持久化；engine.py 运行/导出/比较/复现；grid.py 生成组合；batch.py 保存请求、事件和最终批次；integration.py 显式关联；cli.py 与 __main__.py 提供独立数值入口。

## 2. ExperimentRecord 字段

JSON 使用 schema_version=1、record_type=optimization_experiment、status=completed。失败的求解不伪装成此类记录，批次失败另存事件。

| 必需字段 | 实际内容 |
| --- | --- |
| experiment_id | 新 UUID，重复 ID 拒绝覆盖 |
| model_id | two-product-stochastic-inventory |
| model_version | 当前数学契约版本 1.0.0 |
| parameter_set | 全部解析后成本、容量、初始库存、期数和终端费用 |
| demand_distribution | 两产品的声明分布、实际 PMF，以及产品/期之间独立的假设 |
| horizon | 正整数期数，与配置一致 |
| state_space | exact_reachable_under_all_feasible_policies、初始状态和各期完整可达状态列表 |
| action_space | 两个整数订货变量、q1+q2<=capacity、容量和动作数量 |
| solver_config | 算法/版本、严格最小的字典序平局规则、全部计算上限、概率舍入规则及容差 |
| objective_values | 初始期望总成本、包含终端层的完整 value_function、实际转移计算数量 |
| optimal_policy | 每个非终端可达状态的最优动作，不包含终端虚假动作 |
| model_hash | 完整数学描述/配置/需求 SHA-256 |
| code_revision | 实际 Git HEAD，无法核实时为 unknown |
| random_seed | 用户提供的整数或 null；当前不抽样，明确标记不使用 |
| numerical_tolerance | 复现与边界核验的绝对容差，默认 1e-9，不影响严格择优 |
| created_at | 带时区的完成记录时间 |

额外保存 configuration、input_configuration、model_description、code_provenance、result_hash、project_id/project_snapshot、batch_id、grid_parameters、reproduction_of、evidence_level 和 formal_verification。

input_configuration 保存原输入；configuration 保存可重建的完整解析参数。categorical 的原始规范权重与实际归一化 PMF 分开，因此同一输入重建不会漂移。project_id 未提供时是 unknown，project_snapshot 为 null，不能伪造项目归属；需要关联时应在 run/batch 指定项目。

code_provenance 保存所有 M4 Python 模块和直接复用的四个公共模块的逐文件 SHA-256、source_tree_hash、Python/平台/浮点精度及 Git 工作树状态。本工作区没有可核实的 Git HEAD，实际结果为 **code_revision=unknown**，由真实源码指纹提供可核验的实现版本记录，没有初始化 Git 或编造提交号。

result_hash 覆盖模型哈希、状态/动作空间、求解配置、价值函数和策略。加载会核对模型描述、参数一致性、有限数值、重复/缺失行、终端边界、策略可行性、求解上限、代码清单摘要和结果摘要。它是完整性检查，不是防伪签名或数学证明；数值复现会重新运行 DP。

## 3. 参数网格与批次

generate_grid 使用有界 Cartesian product，键按字典序处理，轴内顺序保留。支持：

- capacity、horizon。
- initial_inventory、order_cost、holding_cost、lost_sales_cost、terminal_inventory_cost 整个向量或 `.0` / `.1` 分量。
- demand.0、demand.1：替换一个产品的完整需求分布对象，可对比不同 family。

空网格生成一个基础案例；空轴、重复轴值、未知路径、父字段与分量重叠以及超出 max_runs 都报错。默认最多 100 案例，可显式配置为 1–1,000。**全部组合的模型参数先验证，再创建批次文件**。

每个批次先独占创建目录和 request.json，记录基础配置、全部网格、全部生成配置、solver_config、项目、来源、seed 与时间。随后顺序求解，每个案例独立保存数值记录和不可变 event。最后新增 manifest.json，包含 completed_count、failed_count、每例配置/来源和状态。

```text
<root>/
  records/<experiment UUID>.json
  batches/<batch UUID>/
    request.json
    events/000000.json
    events/000001.json
    ...
    manifest.json
    reproduction.json             # 若此批次是显式重跑
  reproductions/<new experiment UUID>.json
  links/<experiment UUID>/research-<target hash>.json
  links/<experiment UUID>/graph-<target hash>.json
```

默认 root 为 `.or-discovery/optimization-experiments`，与旧会话/CSV/图谱目录分离。记录和输出使用独占创建，不提供覆盖/更新/删除。导出目录也必须是新目录。异常中断可能留下 request/events 或部分导出文件；没有 manifest 不视为完成，恢复/重试应选择新 ID/目录，不静默清理旧输出。

求解规模上限或数值错误会成为 failed event，不生成假的 objective_values。全部成功时 status=completed；部分成功是 partial；全部失败是 failed。CLI 对 partial/failed 返回 2，同时输出并保留可审查 manifest。

## 4. 复现

ExperimentEngine.reproduce：

1. 从记录重建完整模型与求解配置，不依赖原输入 JSON 文件。
2. 比较当前真实代码指纹；不同则默认拒绝，显式 --allow-code-change 才允许在新代码下对比。
3. 重新运行 DP，产生新的 experiment_id 和文件，保存 reproduction_of。
4. 比较全部可达状态、全部价值函数值、策略和模型哈希；值采用原 numerical_tolerance 的绝对差，策略要求相同。
5. 保存复现收据，含 matches、max_absolute_value_difference、same_policy、same_code_fingerprint 等。

reproduce_batch 从保存的 request 重建整个参数网格，另建批次。完成案例比较完整 result_hash（比容差值相等更严格），失败案例核对状态和错误类型；保留逐案例结果，不把“失败可复现”解释成已求得解。

Git HEAD 若存在也不替代工作文件指纹；dirty 状态单独记录。当前完整枚举不调用随机数生成器，random_seed=null 是“不适用/未使用”，不是漏记的抽样种子。浮点实现、Python/平台均在新旧记录中保留；不承诺跨实现的位级一致性。

## 5. 对比与导出

compare 显式接收实验 ID，返回容量、期数、初始库存、两产品 family、完整需求分布、初始期望成本、模型与代码哈希。comparison_group 固定项目、模型版本、初始库存、期数和成本参数，允许容量/需求变化；不同期数/初始条件不会悄悄混成一个组。

单次 export 新建：

```text
record.json       完整 ExperimentRecord
values.csv        period, inventory_1, inventory_2, value；包括终端层
policy.csv        period, inventory_1, inventory_2, q1, q2；非终端层
```

export_batch 新建 batch.json、comparison.json/csv 和每个成功实验的完整三文件子目录；失败案例仍在 batch.json 中。CSV 用 UTF-8 BOM 和标准 CSV 引号规则，保留 Python 浮点可往返表示，未只导出一列初始目标值来冒充价值函数。

## 6. Project、Research Experiment 和 KG 关联

run/batch --project 读取现有 ResearchProject manifest，并在数值记录内保存快照，不修改输入文件。没有项目的记录保持 unknown；link 不为其猜测项目。

link_research_memory 要求同项目 session，新增旧 M2 schema 可读的研究实验摘要。parameters 保存数值 experiment_id、完整配置、solver_config、artifact_path/SHA-256、model_hash 和代码摘要；metrics 保存期望成本与状态行数，limitations 明确有限模型和非证明性质。原 ResearchContextBuilder 自动读取该摘要，数值完整表留在引用的原文件中。

link_graph 仅显式追加三个节点：

| 类型 | 证据类别 |
| --- | --- |
| MathematicalModel | source_declared |
| Algorithm | source_declared |
| Experiment | experimentally_observed |

用 tested_by 记录模型/算法与数值实验的关联，来源为实际记录文件和哈希，relationship_is_proof=false。没有 Theorem、Conjecture 或 formally_verified 的自动生成。关联 ID 确定，重复关联复用原记录，不覆盖。数值记录本身保持不变，另有不可变关联收据。

JSON、Research Memory 与 SQLite 关联分别持久化，不构成跨存储事务；一个目标失败不会删除已经成功的关联。实际验收使用独立 M4 图谱和新 session，默认 M3 图谱及旧记录保持字节不变。用户显式指定现有图谱时走原追加 API，不更新其既有节点/关系。

## 7. 服务层与独立 CLI

```python
from or_discovery.experiments.engine import ExperimentEngine
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.storage import read_project

engine = ExperimentEngine(ExperimentStore(".or-discovery/optimization-experiments"))
record = engine.run(configuration, project=read_project(project_path))
batch = engine.run_grid(configuration, {"capacity": [0, 1, 2]})
replay = engine.reproduce(record.experiment_id)
engine.export(record.experiment_id, new_output_directory)
```

为保持冻结，**未修改原 or-discovery 控制台入口或 pyproject.toml**。新入口：

```powershell
& .\.venv\Scripts\python.exe -m or_discovery.experiments --help
```

命令包括 run、batch、show、list、batch-show、reproduce、reproduce-batch、export、export-batch、compare、link。--root 指定独立存储；--solver-config 指定 JSON 求解配置；run/batch 可选 --project 和 --seed。具体可运行命令与实际 ID 见实施报告。

## 8. 当前限制

- 自动模型重建目前只支持双产品库存模型版本 1.0.0，通用 Protocol 的其他模型尚未加入实验工厂。
- 需求仅有限、离散、独立、平稳；没有 MC、Poisson 隐式截尾、连续积分、相关需求或大规模并行批处理。
- 持久化格式、哈希和 Bellman 数值核验不是数学证明或可信代码执行证明；数值结论必须保留模型条件、精度和来源。
- 批次中断没有自动续跑/修补旧目录，导出也不是跨多文件的原子事务；旧文件不会被静默覆盖。
- Research Memory/KG 关联为显式追加，没有自动发现定理、自动总结结构规律或 Conjecture Generator。
