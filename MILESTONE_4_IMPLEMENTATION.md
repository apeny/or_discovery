# Milestone 4：M4.1 / M4.2 实施记录

日期：2026-11-26（Asia/Shanghai）。工作区：`C:\Users\Administrator\Documents\ChatGPT\吃饭了`。

**已完成统一有限期模型接口、双产品随机库存模型、独立 DP 求解器和批量实验引擎。** 数值由完整枚举和 Bellman 递推实际计算，能保存完整价值函数/策略、重建复现、导出 CSV/JSON，并显式关联 Research Project、旧研究实验摘要和 Knowledge Graph。

最终 unittest：**318 项，316 通过、2 项原有可选依赖跳过，0 失败/错误**。实际 CLI 验收 **30 条命令、54 项检查全部通过**；9 个参数组合全部完成，单次及整批重新求解均匹配。

**本次只实现 M4.1/M4.2，未开发 Conjecture Generator。** 原有 1,124 个登记文件全部哈希不变，M1–M3 源码、测试、根 CLI、历史报告、默认图谱、原始数据和 EconCSLib 参考源码均未覆盖或删除。

## 1. 基线与开发过程

先读取 AGENTS.md、现有实施报告、项目/实验/Memory/KG 源码和测试接口，再运行原 255 项测试：253 通过、2 跳过，31.939 秒。实际基线输出：[baseline-tests.log](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/baseline-tests.log)。

先新增模型/DP 验收并确认缺失模块失败；实现后 21 项通过，实际最小运行得到 2.95。随后按顺序为数值记录、网格批次、桥接/CLI 增加失败测试并实现，再补三个数值边界测试。修复了反复归一化引起的概率/哈希漂移、终端成本溢出，以及完成记录未核对其求解资源上限的问题。

全部失败阶段与模块结果保留在 [validation/milestone-4-implementation](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation)，没有改旧测试来规避回归。没有重新初始化项目、升级环境、安装依赖、执行外部源码或调用付费 API。

设计文档：

- [OPTIMIZATION_ENGINE_DESIGN.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/OPTIMIZATION_ENGINE_DESIGN.md)：模型契约、数学假设、需求分布、Bellman 方程、可达状态和资源上限。
- [EXPERIMENT_ENGINE_DESIGN.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/EXPERIMENT_ENGINE_DESIGN.md)：统一数值记录、批次、持久化、复现、导出及关联。

## 2. 新增文件与冻结核对

本次 **没有修改任何原有文件**。新增核心模块：

| 包 | 新增文件 |
| --- | --- |
| optimization | [__init__.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/optimization/__init__.py)、[base.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/optimization/base.py)、[distributions.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/optimization/distributions.py)、[inventory.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/optimization/inventory.py)、[dp.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/optimization/dp.py) |
| experiments | [__init__.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments/__init__.py)、[models.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments/models.py)、[provenance.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments/provenance.py)、[storage.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments/storage.py)、[engine.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments/engine.py)、[grid.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments/grid.py)、[batch.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments/batch.py)、[integration.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments/integration.py)、[cli.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments/cli.py)、[__main__.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/experiments/__main__.py) |

新增测试：

- [optimization_helpers.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/optimization_helpers.py)。
- [test_optimization_model.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_optimization_model.py)：14 项。
- [test_optimization_dp.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_optimization_dp.py)：9 项。
- [test_experiment_records.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_experiment_records.py)：15 项。
- [test_experiment_batch.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_experiment_batch.py)：10 项。
- [test_experiment_integration.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_experiment_integration.py)：8 项。
- [test_experiment_cli.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/tests/test_experiment_cli.py)：7 项。

新增配置：[two-product-minimal.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/examples/optimization/two-product-minimal.json)、[capacity-demand-base.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/examples/optimization/capacity-demand-base.json)、[capacity-demand-grid.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/examples/optimization/capacity-demand-grid.json)。另新增本报告及两份设计文档。

验证目录保存基线/失败/逐模块/全量日志、model-smoke.json、cli_smoke.py、verify_workspace.py、真实 numerical-runs、完整导出、独立研究会话与图谱、源码/测试位置、冻结与数值核验报告。

完整逐文件清单及哈希：[verification/file-changes.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/verification/file-changes.json)。冻结核对：[preservation-check.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/verification/preservation-check.json)。登记范围涵盖公开工程源码、测试、例子、Registry/KG、第三方参考资料、历史报告及验证文件；不含独立 industrial-agent、归档、私有配置、虚拟环境和字节码，未对这些资产进行开发或升级。

## 3. M4.1 的实际能力

参数与模型在 inventory.py；算法独立位于 dp.py，依赖 FiniteHorizonModel Protocol。已用一维非库存模型验证求解器没有绑定两个产品。

双产品模型采用整数非负库存/订单，需求在产品和期之间独立、平稳，零提前期、先订货后需求、缺货为丢失销售。共享约束是 q1+q2<=Q。目标包含订货、期末持有、丢失销售和可配置终端库存费用。没有隐含仓储截断。

支持 deterministic、uniform、binomial、categorical 有限离散需求。DP 从配置初始状态枚举所有可行策略能到达的各期状态，再反向递推；保存所有这些状态的 Vt 和非终端策略。不存在只保存最优轨迹或隐式裁剪状态后仍声称完整最优的行为。计算使用浮点，最优性表述限定于记录的有限离散模型及其数值精度。

实际最小案例：Q=1、T=2、x0=(0,0)，两产品 Bernoulli(0.5)，c=(0.1,0.1)、h=(1,1)、p=(4,2)、终端费用为零。

- 初始最优期望成本：**2.95**。
- 首期订货：**(1,0)**。
- 保存 **10 行价值函数**（包含终端层）、**4 行策略**。
- 手算末期 V1(0,0)=1.6、V1(1,0)=V1(0,1)=1.1，初期 V0=2.95，与实际结果一致。
- 另有一期间确定性需求案例与手算成本 **5** 对照，以及独立的小规模递归枚举对照。

实际记录 ID：`c7d9c889-b12b-4f76-ad7d-9970e7b82947`。

model_hash：`7d5440c5e0be7e31927fe56bacc4b2c49c4c02a414d8605c333f1347b704385f`。

代码 source_tree_hash：`7824ab7f1dedae6898589e6e547c2ecfa9537371fc037d2dd95ca8657e1d9b04`。code_revision 实际为 **unknown**；random_seed 为 null，算法不抽样。完整参数、假设、有效 PMF、源码 SHA-256、容差和环境均已保存。

## 4. M4.2 批量运行与真实对比

统一数值 ExperimentRecord 包含用户要求的全部 17 个字段，另保留输入/解析配置、模型描述、代码清单、项目快照、结果哈希、批次/复现引用和非形式验证标志。旧 M2 ExperimentRecord 和 CSV ResearchRecord v1 没有改写。

主批次 ID：`0a7c6307-acfc-4b4c-a3eb-6c9c0e5936c1`。实际运行 Q∈{0,1,2} × 产品 1 的三种需求分布，共 **9 个案例，9 完成、0 失败**。

固定 T=3、x0=(0,0)、c=(0.1,0.1)、h=(1,1)、p=(4,2)、终端费用为零；产品 2 固定 Binomial(2,0.5)。产品 1 使用 Deterministic(1)、Binomial(2,0.5)、Uniform{0,1,2}，三者均值均为 1。

| Q | D1=固定 1 | D1=Binomial(2,0.5) | D1=Uniform{0,1,2} |
| --- | --- | --- | --- |
| 0 | 18 | 18 | 18 |
| 1 | 6.3 | 9.3625 | 10.378704 |
| 2 | 2.8 | 6.311328 | 7.0625 |

表格为便于阅读最多显示 6 位小数；完整未取整的浮点结果、每个 Vt 和策略都在 JSON/CSV。这里只报告这批明确配置的数值结果，没有据此生成普遍规律、数学定理或猜想。

单次 reproduce 创建新记录，全部状态/价值/策略匹配，最大绝对差 **0**。主批次也重新求解了全部 9 个案例，完整 result_hash 全部匹配。原输入文件不是复现的依赖，保存的请求和完整配置足以重建。

另外实际运行了 max_actions_per_state=1 的限制批次：Q=0 完成、Q=1 失败，status=partial，CLI 退出 2，失败例没有伪造目标值/策略。其 ID 为 `52097c02-b087-4bf5-b1e4-34323a4b1872`；失败事件和完整请求均保留。

所有实际 CLI 输出和断言：[cli-demo/results.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/cli-demo/results.json)。

## 5. 运行与复现命令

新 CLI 使用独立模块入口，原 or-discovery 控制台和 pyproject.toml 完全冻结：

```powershell
Set-Location -LiteralPath 'C:\Users\Administrator\Documents\ChatGPT\吃饭了'
& .\.venv\Scripts\python.exe -m or_discovery.experiments --help

# 新运行默认分配 UUID，新记录不会覆盖旧记录。
$root = '.or-discovery/optimization-experiments'
$project = '.\validation\milestone-4-implementation\cli-demo\project.json'
$single = (& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root run `
  --config .\examples\optimization\two-product-minimal.json --project $project) | ConvertFrom-Json

& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root show $single.experiment_id
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root reproduce $single.experiment_id

$batch = (& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root batch `
  --base .\examples\optimization\capacity-demand-base.json `
  --grid .\examples\optimization\capacity-demand-grid.json --project $project) | ConvertFrom-Json
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root batch-show $batch.batch_id
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root reproduce-batch $batch.batch_id
```

读取此次已经生成的真实实验：

```powershell
$root = '.\validation\milestone-4-implementation\cli-demo\numerical-runs'
$id = 'c7d9c889-b12b-4f76-ad7d-9970e7b82947'
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root show $id
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root reproduce $id

# 导出目录必须是新目录；若名字已存在则报错。
# & .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root export $id --output .\my-new-export
# & .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root export-batch <batch UUID> --output .\my-new-batch-export
```

## 6. 实际保存位置与旧接口关联

本次数值数据：[cli-demo/numerical-runs](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/cli-demo/numerical-runs)。records/ 保存独立数值 ExperimentRecord，batches/ 保存请求/事件/manifest，reproductions/ 保存复现收据，links/ 保存关联收据。

- [single-export](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/cli-demo/single-export)：完整 record.json、values.csv、policy.csv。
- [batch-export](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/cli-demo/batch-export)：batch.json、comparison.json/csv 和 9 个案例的完整表。
- [comparison-export/comparison.csv](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/cli-demo/comparison-export/comparison.csv)：容量、分布、期数、目标值及完整哈希的对比表。

专用 Research Project ID 为 `85720e4a-767f-4ea2-9688-a336ab0b6e75`，实际会话 ID 为 `5ddbe298-108d-4420-b086-30418f0747a3`。数值需求由配置给定，**没有从兼容性 CSV 拟合或推断**。

本次显式 link 新增旧 M2 格式实验摘要，并写入独立 [numerical-knowledge.sqlite3](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/cli-demo/numerical-knowledge.sqlite3)：1 个 MathematicalModel、1 个 Algorithm、1 个 Experiment，2 条 tested_by，实验为 experimentally_observed，其他两个为 source_declared，formally_verified=0，没有 Theorem 或 Conjecture。

实际原 Agent 首轮读取该研究实验摘要；graph ask 第二轮读取数值节点证据并恢复第一轮历史。两轮均为原 Mock，用于验证关联和会话兼容，**DP 数值本身由优化引擎真实计算**。默认 M3 图谱文件哈希保持不变。

```powershell
$memory = '.\validation\milestone-4-implementation\cli-demo\research-memory'
$session = '5ddbe298-108d-4420-b086-30418f0747a3'
$graph = '.\validation\milestone-4-implementation\cli-demo\numerical-knowledge.sqlite3'
& .\.venv\Scripts\or-discovery.exe agent --memory $memory history $session
& .\.venv\Scripts\or-discovery.exe graph --db $graph stats --project-id '85720e4a-767f-4ea2-9688-a336ab0b6e75'

# 重复关联是幂等操作，已有数值记录不被改写。
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $root link $id `
  --memory $memory --session-id $session --graph-db $graph
```

## 7. 测试与验证结果

实际最终命令：

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

完整原始输出：[unittest-results.log](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/unittest-results.log)。

```text
Ran 318 tests in 35.276s
OK (skipped=2)
```

| 范围 | 数量 | 结果 |
| --- | --- | --- |
| 冻结的旧测试 | 255 | 253 通过、2 跳过 |
| 新模型/需求/哈希 | 14 | 全部通过 |
| 新 DP/手算/独立枚举 | 9 | 全部通过 |
| 新实验记录/导出/复现 | 15 | 全部通过 |
| 新网格/批次/失败事件 | 10 | 全部通过 |
| 新 Memory/KG 桥接 | 8 | 全部通过 |
| 新独立 CLI | 7 | 全部通过 |
| 合计 | 318 | 316 通过、2 跳过 |

跳过的仍是原有真实 PDF/Parquet 可选依赖测试，未安装 pypdf/pyarrow 来改变结果。测试沿用已确认的 Windows 临时目录执行方式，未调用真实模型服务。

实际 CLI 验收 30 条、54 项检查覆盖：运行/重开/列表、单次和批次复现、CSV/JSON 全表导出、碰撞保留、9 案例对比、部分失败、同项目关联/重复关联、原 Agent 与 graph Agent 多轮、旧 CSV run/show、Library Hub list/show/retrieve、原图谱读取和原文件哈希。

交付核验脚本还逐记录重新核对数学模型哈希、终端边界、所有可行状态动作的 Bellman 数值等式与策略成本，检查所有主批次 JSON/values.csv 与原记录一致，检查新图谱完整性与外键，并确认实际实验的代码指纹对应交付源码。结果见 [verification/numerical-integrity-check.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/verification/numerical-integrity-check.json) 与同目录图谱报告。这是数值核验，不是形式化证明。

环境继续为 Python **3.12.9**、工作区 **`.venv`**、SQLite **3.45.3**。全部基础运行依赖保持标准库。

## 8. 当前限制与阶段边界

1. 首批模型仅为整数、独立平稳有限需求、零提前期、丢失销售模型；没有积压、替代、相关需求、连续状态/分布、无限尾部积分或 MC。
2. 价值函数覆盖配置初始状态的全部可达层，不是任意初始库存的全局矩形表；其他初始库存可由参数网格显式运行。
3. 使用浮点完整枚举，规模由显式配置限制。超限失败不裁剪；未实现近似 DP、加速、并行或自动恢复中断批次。
4. 数值记录加载核对结构/来源/哈希/边界及可行性，复现才重新求解；哈希不是可信签名。默认代码指纹不同会拒绝复现，跨实现比较必须显式允许并保留新来源。
5. M2/KG 关联为显式追加，不是跨存储事务；未知项目保持 unknown。模型与算法没有获得外部代码自动执行权限，Lean 仍只读。
6. **没有 Conjecture Generator、自动猜想生成、数值到定理的提升或后续发现流水线。** 下一阶段可在另行确认范围后设计结构性检验与候选发现；本次到 M4.1/M4.2 为止。
