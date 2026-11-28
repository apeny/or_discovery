**OR-Discovery M4.3：数学性质发现引擎设计**

交付日期：2026-11-27（Asia/Shanghai）。实现位于独立的 `src/or_discovery/discovery/`。M1–M4.2 源码、根 CLI、既有实验格式、Library Hub 与 Knowledge Graph 格式保持原样。本阶段产生可追溯的数值证据；Conjecture Generator 等待后续阶段确认。

输入是已保存的完整 `optimization_experiment` v1。引擎保留原价值表及字典序策略，另外计算动作集合、差分、反例与有限参数点上的性质状态。

```mermaid
flowchart LR
    R[完整 ExperimentRecord，只读] --> E[PropertyDataExtractor]
    E --> Q[全部动作 Q-value 与最优集合]
    E --> D[价值函数差分检测]
    Q --> S[集合策略与区域检测]
    D --> P[PropertyReport]
    S --> P
    E --> A[显式参数轴兼容性检查]
    A --> B[ParameterSensitivityAnalyzer]
    B --> P
    P --> C[CounterexampleSearch]
    P --> F[独占创建 JSON]
    F --> M[显式关联 Research Memory]
    M --> L[现有 ResearchAgent / Mock 解释]
    F --> H[人工审查，绑定实际文件 SHA256]
    H --> G[KG Experiment 与 references]
```

核心模块和接口如下。

| 文件 | 职责和主要接口 |
| --- | --- |
| `discovery/data.py` | `PropertyDataExtractor.from_file/from_record`；`check_compatible(datasets, varying=...)`；完整表、实际可达层、配置及来源 |
| `discovery/actions.py` | `OptimalActionSetAnalyzer.analyze(data)`；`ActionSetAnalysis.at(t, state)`；全部可行动作、严格浮点最小集及容差集 |
| `discovery/detectors.py` | 单调性、坐标离散凸性、次模性、超模性四个独立检测器，统一 `detect(data)` |
| `discovery/structure.py` | `ThresholdStructureDetector.detect(data, analysis=None)`；阈值分类、全部最优选择的单调结构、跨产品响应、连通策略区域 |
| `discovery/sensitivity.py` | `ParameterSensitivityAnalyzer(...).analyze(datasets, varying=...)`；有限参数点、条件核对、失败边界 |
| `discovery/counterexamples.py` | `find(report, limit=...)`；`shrink(reports)`；有限已检查见证集合中的确定性最小化 |
| `discovery/reports.py` | `PropertyReport` v1；聚合状态、实际覆盖计数、来源和数值证据约束 |
| `discovery/storage.py` | `PropertyStore.save/load/read/list/save_analysis`；独立路径、独占创建、冲突报错 |
| `discovery/integration.py` | `link_research_memory`、`explain_report`、`HumanReview`、`link_graph` |
| `discovery/provenance.py` | 本阶段代码文件 SHA256 清单、整体哈希、Python 版本、浮点有效位数 |
| `discovery/cli.py`、`__main__.py` | 独立模块入口；不修改既有根 CLI |
| `discovery/__init__.py` | 独立包标识 |

`PropertyData` 包含 `values[t][state]`、`policy[t][state]`、完整模型参数、两个需求分布的有效 PMF、期数、状态及动作空间、原数值容差、模型哈希、原代码 provenance、完整规范化原记录 JSON 和输入来源。来源保留实验 ID、文件绝对路径、文件 SHA256、哈希种类、项目 ID、模型版本、原结果哈希和模型假设。内存创建的记录明确使用 canonical JSON 哈希，并将文件路径记为 `unknown`。

提取器重新枚举所有可行策略和正概率需求结果可达的状态层，与原记录逐层严格核对，并核对转移数量。这里的“可达”包含所有可行动作，并不限于已保存最优策略的路径。当前实现仅接受原数值模块源码哈希一致的实验；源码不一致时明确拒绝重新认证，不冒用当前模型为历史结果背书。

完整价值表仍包含终端期 `t=T`，供 Bellman 重算及显式查看使用。默认性质发现只检查 `0<=t<T` 的决策期。`--period T` 可明确选择终端期。覆盖信息分别记录决策期和终端期检查数量，避免终端零价值表代替非终端性质证据。

`PropertyData.assert_intact()` 校验完整观测快照哈希，包括参数、需求、表、空间、容差、来源及代码 provenance，并核对原文件哈希。动作分析也有独立完整性哈希。调用者修改内存数据后必须重新提取，不能把修改后的对象继续当作原始观测。

各检测器返回统一 `PropertyReport`，字段语义如下。

| 字段 | 保存内容 |
| --- | --- |
| `property_id`、`property_type` | UUID 和具体检测类型；参数研究使用 `parameter_sensitivity` |
| `mathematical_expression` | 本次实际检查的公式、方向及量词 |
| `model_id`、`model_hash` | 单实验保存原模型哈希；多实验保存按实验顺序排列的实际模型哈希列表，不虚构公共模型哈希 |
| `tested_experiments` | 每个实际实验的 ID、模型哈希、文件路径和哈希、数据哈希、参数、需求、期数及代码来源 |
| `tested_parameter_domain` | `finite_samples_only`、完整实际点；参数研究还包含显式变化轴及离散取值集合，`continuous_extrapolation=false` |
| `tested_state_count` | 真正参与检查的不同 `(experiment_id, period, state)` 数量，不是文件中的可用状态总数 |
| `tested_periods` | 实际有检查项的期数；请求期数和无检查期数另存在 `coverage` |
| `difference_values` | 全部实际检查项：期数、状态、值、差分、方向、状态；策略项包含动作值及最优集合 |
| `tolerance` | 本次绝对比较容差，默认继承实验，可显式改为更严的值 |
| `status` | `holds_on_tested_domain`、`violated` 或 `inconclusive` |
| `counterexamples` | 最多保存前 20 个排序见证；全部违反项仍保留在 `difference_values`，可继续检索或缩小 |
| `limitations` | 有限点、可达域、缺点、浮点精度、量词和参数变化的实际解释限制 |
| `evidence_level` | 固定为 `experimentally_observed` |
| `formal_verification` | 强制为 `false`，反序列化也拒绝升级 |
| `coverage`、`metadata`、`created_at` | 检查数量、缺失模板及示例、终端期区分、算法配置、项目和本阶段代码哈希、带时区时间 |

状态由实际检查项聚合：存在违反项即为 `violated`；没有有效检查项或存在未决的策略平局分类时为 `inconclusive`；其余为 `holds_on_tested_domain`。参数研究还合并每个实验的未决状态。报告反序列化会核对状态、参与状态计数和期数，拒绝将违反项隐藏为通过，或夸大覆盖数量。

缺失网格不插值。存在有效子集检查时，可以在明确列出的已检查模板上得到 `holds_on_tested_domain`，但该状态不包含缺失区域。`coverage.periods_without_checks`、`missing_stencils` 和具体状态列表是解释报告时必读的信息。

参数兼容性固定模型、项目、未指定变化的配置、模型假设、原代码哈希和原容差。仅显式 `varying` 的轴可以改变。支持 `Q/capacity`、`T/horizon`、初始库存、持有/缺货/订货/终端成本及各产品分量、整个需求分布、需求均值/方差和离散均匀分布支持长度。标量轴使用 `.0` / `.1` 指定产品分量，标量容量和期数本身没有产品分量。

均值和方差从实际有效 PMF 归一化计算。只改变均值时仍要求其他未变条件成立；二项分布均值和方差一起改变时需要同时声明两个轴。离散均匀支持长度与方差存在确定耦合，变化支持长度时保留需求均值并明确保留实际方差观测。固定矩条件按保存的浮点值严格比较，不进行隐式四舍五入。任意 categorical 分布不能仅靠均值和方差认定分布一致，必须显式声明整个需求分布变化。非均匀分布的 uniform 支持长度为 `unknown`。

失败边界只连接其他显式变化坐标相同、在该标量轴上相邻的已测试点。经过未决点不能跳接出确定边界；分布对象和向量本身没有虚构的标量顺序。记录显示如“已测试持有成本 1.0 通过、2.0 失败”，不声称临界值位于某个未经测试的连续区间，也不把所有坐标取值的笛卡尔积当作实际已运行的网格。

默认输出根目录为 `.or-discovery/property-discovery/`，与冻结实验及研究会话目录分开。

```text
property-discovery/
  reports/<property_id>.json
  actions/<analysis_id>.json
  associations/<property_id>/research-<target_hash>.json
  associations/<property_id>/graph-<target_hash>.json
```

写入使用现有 `write_json_new` 的 `open('x')` 行为，已有文件不替换。路径限制在选定输出根目录内，并拒绝子路径符号链接。重复关联可在内容完全一致时返回已有回执；目标内容发生冲突时拒绝替换。

Research Memory 关联复用冻结的结构化研究实验接口。摘要保存报告路径/哈希、原实验 ID/哈希、实际数值状态、测试域、期数、最多三个真实反例预览和限制。可显式使用 `explain_report` 让现有 ResearchAgent 解释；默认固定离线 Mock。实际判定来自计算模块，LLM 只处理已有证据。上下文继续受冻结 M2 的全部 messages 总字符预算和来源裁剪机制约束。

KG 关联要求 `HumanReview`：真实审查者、`decision=approved`、带时区审查时间、报告文件实际 SHA256 和 `scope=numerical_property_only`。绑定失败或未提供审查时在追加节点前拒绝。该接口不验证审查者身份，也不提供密码学签名；实际使用需人工填写真实审查信息。

通过审查后，仅追加数值报告 `Experiment` 节点、对应原数值 `Experiment` 节点及 `references` 关系，证据仍为 `experimentally_observed`，`proof_status=not-applicable`。已有 M4 实验节点通过相同确定性 ID 复用，内容不替换。原 Lean 资源、`proof_status`、2175 条静态声明及正式定理类别都没有改变。本次真实运行未提供人工批准，未发布 KG 节点；成功追加路径由临时数据库中的明确模拟审查单元测试覆盖。

本实现使用标准库，并复用项目内部接口。计算规模按完整可达层、全部动作和有限需求支持增长；所有 Q-value 和差分都会占用内存。边界条件、算法公式和资源上限详见 `PROPERTY_TESTING_DESIGN.md`；真实实验及命令证据见 `MILESTONE_4_3_IMPLEMENTATION.md`。
