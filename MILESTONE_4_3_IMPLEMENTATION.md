**OR-Discovery Milestone 4.3 实施记录**

完成日期：2026-11-27（Asia/Shanghai）。Python 3.12.9，虚拟环境为 `C:\Users\Administrator\Documents\ChatGPT\吃饭了\.venv`。本次在现有工程上新增独立 discovery 包、69 项测试和三个交付文档，既有模块修改数量为 0。

实际先读取 AGENTS.md、M4 实施和模型/实验设计，以及 `optimization/dp.py`、`optimization/inventory.py`、`experiments/models.py`、`experiments/engine.py`。随后运行全部基线：318 项，316 通过、2 项可选依赖跳过。记录在 `validation/milestone-4-3-implementation/baseline-tests.log`。保留原 1,299 个公开工程/验证文件的 SHA256 清单，未读取私有密钥内容。

完成了完整数据提取、全部动作 Q 重算、六个检测器类（包括参数分析）、反例定位/有限缩小、统一报告、独占保存、显式 Research Memory 关联、Mock 解释和人工审查后 KG 数值关联接口。根 CLI 和 M1–M4.2 源码保持冻结；Conjecture Generator 等待下一阶段确认。

新增文件清单如下。所有完整验证产物和哈希另列于 `validation/milestone-4-3-implementation/created-files.json`，自描述清单及最终验证结果文件在清单中明确排除，避免循环哈希。

| 类型 | 实际新增文件 |
| --- | --- |
| 独立入口 | `src/or_discovery/discovery/__init__.py`、`__main__.py`、`cli.py` |
| 数据/动作 | `src/or_discovery/discovery/data.py`、`actions.py`、`provenance.py` |
| 性质/反例 | `src/or_discovery/discovery/detectors.py`、`structure.py`、`sensitivity.py`、`counterexamples.py` |
| 报告/关联 | `src/or_discovery/discovery/reports.py`、`storage.py`、`integration.py` |
| 测试 | `tests/discovery_helpers.py`；`tests/test_discovery_data_actions.py`、`test_discovery_detectors.py`、`test_discovery_structure_sensitivity.py`、`test_discovery_storage_integration.py`、`test_discovery_cli.py`、`test_discovery_safety.py` |
| 文档 | `MATHEMATICAL_DISCOVERY_DESIGN.md`、`PROPERTY_TESTING_DESIGN.md`、本文件 |
| 可执行验收 | `validation/milestone-4-3-implementation/run_discovery_demo.py`、`verify_delivery.py` |
| 原始证据 | 同目录的基线文件清单、TDD/阶段/完整测试日志、三轮独占创建的演示输出、迁移回执和最终交付验证结果 |

最终采用 `validation/milestone-4-3-implementation/cli-demo-accepted/` 的结果。`cli-demo/`、`cli-demo-final/` 保留为早期验证历史。早期数据检查促使默认范围改为决策期：原先小实例的凸性和交叉差分只能在终端零表上检查；最终对这些决策期覆盖不足的项目正确返回 `inconclusive`。

兼容性检查还发现冻结的 `experiments reproduce` 命令会向所选 store 追加新记录。两次早期调用仅新生成的四个文件已逐个核对“不在基线中”和哈希后，移到本轮 `reproduction-relocation/`，回执保存旧位置、新位置及原哈希。最终演示在本轮 `isolated-reproduction/` 的独占副本上执行复现；原 M4 验证目录无新增文件，全部基线文件未改动。

核心使用方式如下；命令可在 Windows PowerShell 运行。

```powershell
Set-Location 'C:\Users\Administrator\Documents\ChatGPT\吃饭了'
$py = '.\.venv\Scripts\python.exe'
$oldRuns = '.\validation\milestone-4-implementation\cli-demo\numerical-runs'
$properties = '.\validation\milestone-4-3-implementation\cli-demo-accepted\properties'
$id = 'c7d9c889-b12b-4f76-ad7d-9970e7b82947'

& $py -m or_discovery.discovery --help
& $py -m or_discovery.discovery --experiments-root $oldRuns inspect $id --tables
& $py -m or_discovery.discovery --experiments-root $oldRuns optimal-actions $id
& $py -m or_discovery.discovery --experiments-root $oldRuns monotonicity $id --axis 0 --direction nonincreasing
& $py -m or_discovery.discovery --experiments-root $oldRuns convexity $id --axis 1
& $py -m or_discovery.discovery --experiments-root $oldRuns submodularity $id
& $py -m or_discovery.discovery --experiments-root $oldRuns supermodularity $id
& $py -m or_discovery.discovery --experiments-root $oldRuns threshold $id --mode own_order
& $py -m or_discovery.discovery --experiments-root $oldRuns threshold $id --mode cross_substitution

# 明确检查终端期；默认命令检查决策期。
& $py -m or_discovery.discovery --experiments-root $oldRuns convexity $id --period 2

# 读取已经保存的真实反例报告。
& $py -m or_discovery.discovery --root $properties report '9e4f4757-0f22-4186-8107-8bfbba92c425'
& $py -m or_discovery.discovery --root $properties counterexamples '9e4f4757-0f22-4186-8107-8bfbba92c425' --shrink
& $py -m or_discovery.discovery --root $properties report

# 从实际批次选择同分布、不同容量的三个原始实验。
$batchPath = Join-Path $oldRuns 'batches\0a7c6307-acfc-4b4c-a3eb-6c9c0e5936c1\manifest.json'
$batch = Get-Content -LiteralPath $batchPath -Raw | ConvertFrom-Json
$binomialIds = @($batch.cases | Where-Object {
    $recordPath = Join-Path $oldRuns ('records\' + $_.experiment_id + '.json')
    $record = Get-Content -LiteralPath $recordPath -Raw | ConvertFrom-Json
    $record.configuration.demand[0].family -eq 'binomial'
} | ForEach-Object { $_.experiment_id })
& $py -m or_discovery.discovery --experiments-root $oldRuns sensitivity @binomialIds --vary Q --property convexity
& $py -m or_discovery.discovery --experiments-root $oldRuns compare @binomialIds --vary capacity --property monotonicity
```

实验参数可以使用已有 JSON 绝对/相对文件路径，也可使用 UUID 配合 `--experiments-root`。新报告默认写入独立 `.or-discovery/property-discovery/`，每次创建新 UUID，不改变读取的旧实验文件。`--root` 指定新的输出 store。`--tolerance`、`--axis`、可重复的 `--period` 和 `--max-checks` 控制本次检查；Q 分析有 `--max-evaluations`。

Python 接口可直接组合：

```python
from or_discovery.discovery.data import PropertyDataExtractor
from or_discovery.discovery.actions import OptimalActionSetAnalyzer
from or_discovery.discovery.detectors import MonotonicityDetector
from or_discovery.discovery.structure import ThresholdStructureDetector
from or_discovery.discovery.storage import PropertyStore

data = PropertyDataExtractor().from_file("existing-experiment.json")
actions = OptimalActionSetAnalyzer().analyze(data)
store = PropertyStore("new-property-results")
action_path = store.save_analysis(actions)
value_report = MonotonicityDetector(axis=0).detect(data)
policy_report = ThresholdStructureDetector(mode="own_order").detect(data, actions)
store.save(value_report)
store.save(policy_report)
```

这段示例中 `existing-experiment.json` 需替换为实际记录。`ActionSetAnalysis` 是独立产物；直接调用 Python API 时可显式保存并复用它。`threshold` CLI 会保存对应完整 Q 分析，并将文件路径及哈希加入报告。参数研究是纯分析接口，保留聚合差分及每实验覆盖；最终验收另外将 24 个新参数实验的完整动作分析全部保存到 `cli-demo-accepted/parameter-q-audit/`。

实际研究读取了 M4.2 的 21 个完整数值记录，重新检查可达层和全部动作，最大原 Bellman 残差为 0。对主小实例及原 9 组容量/需求实验共生成 140 份基础性质报告：66 份 `holds_on_tested_domain`、20 份 `violated`、54 份 `inconclusive`。这些是不同有限域/方向/量词的检查结果，不是 140 个被证明的命题。

主小实例 `c7d9c889-b12b-4f76-ad7d-9970e7b82947` 为 Q=1、T=2、两个独立 Binomial(1,0.5) 需求。在 `(t=0,x=(0,0))` 的 Q-value 为：

| 动作 | Q-value |
| --- | ---: |
| `(0,0)` | 4.60 |
| `(0,1)` | 3.95 |
| `(1,0)` | 2.95 |

严格和容差最优集合均为 `{(1,0)}`，唯一最优，次优差距为 1.0。原 DP 策略保留。该实例决策期只有一组沿每个库存坐标的两点单调比较；不足以形成单位三点或方格。因此默认坐标凸性、次模性和超模性报告均为 `inconclusive`。

找到了以下实际反例。

| 性质 | 完整配置和真实见证 |
| --- | --- |
| 库存 2 增加时成本非增 | 原实验 `978988aa-71c5-4aa8-8609-bb0c50f4c992`，Q=1、T=3、初始 `(0,0)`、订货成本 `(0.1,0.1)`、持有成本 `(1,1)`、缺货成本 `(4,2)`、终端成本 0，D1 恒为 1、D2 为 Binomial(2,0.5)。t=2，`V(0,1)=0.8500000000000001`、`V(0,2)=1.1`，差分 `0.25 > 1e-9`。报告 `9e4f4757-0f22-4186-8107-8bfbba92c425`。 |
| 次模性 | 原实验 `93f43387-37c6-4c05-bca6-2a3d1107160e`，同样成本、Q=1、T=3，两个独立 Binomial(2,0.5)。t=2，`V(0,0)=3.35`、`V(1,0)=2.1`、`V(0,1)=2.1`、`V(1,1)=1.85`，交叉差分 `1.0 > 1e-9`。报告 `9cd1d300-e092-4d3a-abdb-59839cbcb839`。 |
| 跨产品订货互补方向 | 主小实例，t=1，从 `(0,0)` 到 `(1,0)`，唯一最优动作从 `(1,0)` 变为 `(0,1)`，产品 2 订货量增加 1，违反其非增的 complement 方向；本例 substitution 方向在该观察线上成立。报告 `847151f3-edb5-42e0-b59e-b3843b071c1d`。 |

完整反例包含原模型哈希、来源路径和哈希、所有价值/动作值及不等式。对应 JSON 位于 `cli-demo-accepted/properties/reports/`，摘要索引为 `property-study.json`。反例“最小”采用文档定义的有限已检查见证排序，未声称模型或连续参数意义上的全局最小反例。

使用冻结 Experiment Engine，在本轮独立目录另生成 24 个数值实验，构成 7 组显式参数研究，各运行单调、凸性、次模、超模和阈值分析，共 35 份参数报告。其基础参数为 Q=1、T=3、初始 `(0,0)`，成本 `(0.1,0.1)/(1,1)/(4,2)`、终端零，需求独立 Binomial(2,0.5)；每组仅按记录改变指定轴。

| 变化轴 | 实际测试点 | 实际决策期结果举例 |
| --- | --- | --- |
| Q | 原批次 0、1、2 | CLI 按固定需求比较容量；无可用网格的实验保留未决，覆盖按实验保留 |
| T | 1、2、3 | 库存 1 非增：T=1 未决，T=2、3 在已检查点上通过 |
| 初始库存 1 | 0、1、2 | 库存 1 非增：0 通过，1、2 违反；相邻已测点 0/1 是失败边界记录 |
| 持有成本 1 | 0、0.5、1、2 | 库存 1 非增：前三点通过，2 违反；记录已测 1/2 的切换 |
| 缺货成本 1 | 0、2、4、8 | 库存 1 非增：0、2 违反，4、8 通过；次模状态随这些有限点呈通过/失败/失败/通过 |
| 订货成本 1 | 0、0.1、1、3 | 库存 1 非增在已检查点均通过；次模在前三点违反，3 通过 |
| D1 的均值和方差 | Binomial(2,p)，p=0.25/0.5/0.75；实际 `(mean,var)` 为 `(0.5,0.375)`、`(1,0.5)`、`(1.5,0.375)` | 库存 1 非增为违反/通过/通过；不把两个坐标集合的笛卡尔积当作已测点 |
| D1 均匀支持长度 | 1、3、5，支持 `[2,2]`、`[1,3]`、`[0,4]`，固定均值 2 | 库存 1 非增：前两组决策期缺少可比较库存线，未决；第三组在已检查点通过 |

上述失败边界仅描述相邻已测标量点，没有连续区间外推，也没有以某个实验的不同可达域替代另一个实验的未观察状态。完整参数及原始数值记录保存在 `cli-demo-accepted/parameter-experiments/records/`；研究摘要和实验 ID 映射保存在 `parameter-studies.json`。

最终 accepted store 共保存 183 份 PropertyReport：140 份基础、35 份参数研究及 8 份实际 CLI 生成报告。完整来源共 45 个研究输入记录（原 21 个加本轮 24 个）；完整 Q 分析保存在 `properties/actions/` 和 `parameter-q-audit/actions/`。模型哈希和原代码哈希来自真实记录，缺失 Git revision 仍为 `unknown`，确定性枚举没有伪造随机抽样或随机种子。

Research Agent 接入已实际运行并跨进程续问。项目 ID 为 `85720e4a-767f-4ea2-9688-a336ab0b6e75`；会话 `43070dd5-db9f-4702-88a3-0b29d5e21942` 位于 `cli-demo-accepted/research-memory/`。会话已保存性质摘要、Mock 解释、Critic 和第二轮历史；原 Agent 两轮链和总字符预算行为继续使用冻结接口。

```powershell
$memory = '.\validation\milestone-4-3-implementation\cli-demo-accepted\research-memory'
$session = '43070dd5-db9f-4702-88a3-0b29d5e21942'
& $py -m or_discovery.discovery --root $properties link 'fd9f1324-70ab-4bfa-81bb-07bf1fa814e9' --memory $memory --session-id $session --explain
& $py -m or_discovery agent --memory $memory history $session
```

再次显式 `--explain` 会新建一个研究轮次；关联本身对完全相同内容幂等。该样例凸性报告为覆盖不足的 `inconclusive`，允许 Agent 解释未决与来源限制，而不要求它把未决结果讲成性质成立。

KG 的实际无人工批准调用返回 2，连数据库文件也未创建。`pending-human-review.json` 是明确 pending 的模板，不能用于批准。未来由真实人工检查具体报告后填写以下格式，再显式运行 `link --graph-db ... --review-file ...`：

```json
{
  "reviewer": "填写真实审查者",
  "decision": "approved",
  "reviewed_at": "填写实际带时区的 ISO 时间",
  "report_sha256": "填写实际已审查报告文件的 SHA256",
  "scope": "numerical_property_only"
}
```

该接口只添加数值 Experiment 和 references，不创建 Theorem 或 Conjecture，也不提升为 `formally_verified`。批准格式和成功关联由明确标注 `SIMULATED UNIT TEST REVIEWER` 的临时数据库测试验证，本次实际使用没有冒充人工审查。

最终运行 `.venv/Scripts/python.exe -m unittest discover -s tests -v`：387 项，385 通过，2 项可选 PDF/Parquet 测试跳过，耗时 44.858 秒，失败和错误均为 0。完整日志为 `all-tests-final.log`。新增 69 项按模块完成后分别验证，且保留实现前失败证据。没有为获得通过而删除或修改旧测试。

实际执行的新旧 CLI 共 31 次验收调用：accepted 主脚本 29 次，加最终验证的两个真实违反报告反例/缩小命令。包含全部新命令、根模块/控制台入口、旧 CSV run/show、Library list/show、图 stats、Agent 创建/解释/重启续问/history，以及隔离副本上的旧 DP reproduce。预期拒绝的“不兼容比较”和“无审查 KG”均返回 2，其余返回 0。命令参数、退出码、JSON 输出和 stderr 保存在 `cli-demo-accepted/commands/`。

`delivery-verification.json` 记录最终真实验证计数，包括使用独立显式库存公式重算 Q、独立枚举可达层、从原价值表重算差分及来源哈希检查。1,299 个基线文件原哈希保持不变；原 M4 验证目录没有本轮新增文件。旧知识库、EconCSLib 源码与索引、Library Registry、CSV 样本和历史报告均保持原状。没有安装依赖、Lean 工具链或调用真实 API。

当前限制是有限整数可达域、有限离散独立需求、浮点绝对容差及完整 Q/差分内存开销。坐标凸性不代表联合离散凸性；策略集合的线内选择不等于全局策略选择；有限参数边界不提供连续临界值；缺失网格导致的未决结果需通过额外真实实验解决。原代码哈希变化会阻止历史模型重算，未来可扩展显式版本化重算插件，而不能默默使用新代码。

下一步建议先人工复核已保存反例，针对已测试失败边界增加明确离散点和相同可达子域对照，并在需要时加入更高精度或区间算术验证。全局集合策略选择及更强离散凸性可作为独立后续能力。本阶段保持数值性质发现的边界，Conjecture Generator 需下一阶段确认。
