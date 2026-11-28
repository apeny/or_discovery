# OR-Discovery M4.4 — Phase 1A
# Evidence Source Closure
## Codex 完整开发任务书

**项目：** OR-Discovery  
**阶段：** Milestone 4.4 / Phase 1A  
**任务性质：** 只读数学证据来源闭包与验证  
**开发环境：** Windows 10 / Python 3.12.9 / 项目 `.venv`  
**工作目录：** `C:\Users\Administrator\Documents\ChatGPT\吃饭了`

---

# 0. 本次开发目标

我们正式批准开始 OR-Discovery M4.4 Phase 1A。

本阶段只实现：

**Evidence Source Closure：数学性质报告的完整来源追溯、验证和证据快照。**

需要打通以下证据链：

```text
M4.3 PropertyReport
        |
        | tested_experiments
        v
M4.2 ExperimentRecord
        |
        | original source file + hash
        v
Complete difference_values
        |
        | exact row locator + row hash
        v
Counterexample / Numerical Evidence
        |
        | project scope + provenance validation
        v
EvidenceBundle
        |
        v
Immutable Evidence Snapshot
```

完成后，系统必须能够回答：

1. 这条数学性质报告来自哪个实验？
2. 实验原始数据文件在哪里？
3. 实验文件是否仍然是生成报告时的文件？
4. 该报告实际检查了哪些状态、期数和差分？
5. 每一条违反项能否定位到原始报告中的具体行？
6. 报告是否包含完整的差分记录，还是只有部分记录？
7. 这些证据是否全部属于同一个 Research Project？
8. 证据是否可以在未来重新读取、验证和复现其来源关系？

本阶段结束时，OR-Discovery 应当能够生成一个具有完整来源闭包的 EvidenceBundle。

**本阶段不开发 Pattern Miner、LLM Generator 或任何猜想生成能力。**

---

# 1. 当前工程基线

当前已经完成：

- M1：工程基础。
- M2：Research Agent。
- M3：Library Hub 和 Knowledge Graph。
- M4.1：Optimization Model Engine。
- M4.2：Experiment Engine。
- M4.3：Mathematical Property Discovery。
- M4.4 Phase 0：架构、数据契约、数学 AST 和生命周期设计。

已知冻结测试基线：

- 387 项 unittest。
- 385 项通过。
- 2 项可选依赖测试跳过。
- 0 项失败。

注意：上述数字是上一次基线结果。本次开始时必须重新运行全部测试，并记录真实结果，不得直接复制上述数字作为本次结果。

M4.3 已有：

- 183 份 PropertyReport。
- 完整 `difference_values`。
- 最多 20 项的 `counterexamples` 预览。
- 真实 ExperimentRecord。
- 原始文件路径、文件哈希和模型哈希。
- coverage、metadata 和 code provenance。

本阶段不得修改上述历史记录。

---

# 2. 开发前必须审查的文件

先阅读以下文件：

## 2.1 项目规范

- `AGENTS.md`
- `M4_4_ARCHITECTURE.md`
- `CONJECTURE_DATA_CONTRACT.md`
- `MATHEMATICAL_EXPRESSION_AST.md`
- `CONJECTURE_LIFECYCLE.md`
- `M4_4_IMPLEMENTATION_ROADMAP.md`
- `MILESTONE_4_IMPLEMENTATION.md`
- `MILESTONE_4_3_IMPLEMENTATION.md`
- `MATHEMATICAL_DISCOVERY_DESIGN.md`
- `PROPERTY_TESTING_DESIGN.md`

## 2.2 必须审查的真实源码

```text
src/or_discovery/

experiments/
    models.py
    storage.py
    engine.py

discovery/
    reports.py
    storage.py
    data.py
    actions.py
    counterexamples.py
    provenance.py

optimization/
    base.py

storage.py
```

根据真实目录结构调整路径。

重点确认：

1. `ExperimentRecord.from_dict` 的真实字段和验证逻辑。
2. `PropertyReport.from_dict` 的真实字段和验证逻辑。
3. `PropertyReport.tested_experiments` 的真实数据结构。
4. `PropertyReport.difference_values` 的完整行结构。
5. `PropertyReport.counterexamples` 的生成和截断逻辑。
6. `coverage` 中是否存在可以验证完整差分数量的字段。
7. 实验记录如何保存原始文件路径和哈希。
8. 项目 ID 在实验记录中的真实位置。
9. `PropertyData.assert_intact()` 的真实行为。
10. 现有 canonical JSON 和 SHA256 实现。

禁止仅根据文档示例假定字段存在。

如果设计文档和实际源码不一致，先记录差异，依据实际源码决定适配方式，并在实施报告中说明。

---

# 3. 现有接口复用要求

优先复用现有接口，不重写 M4.3 存储系统。

根据 Phase 0 实际审查结果，现有接口包括：

```python
ExperimentStore(root).load(
    experiment_id,
    project_id=project_id
)

ExperimentStore(root).list(
    project_id=project_id,
    limit=100
)

ExperimentStore(root).path(experiment_id)
```

以及：

```python
PropertyStore(root).load(property_id)

PropertyStore(root).read(path)

PropertyStore(root).list(limit=100)

PropertyStore(root).path(property_id)
```

PropertyDataExtractor：

```python
PropertyDataExtractor.from_file(...)
PropertyDataExtractor.from_record(...)
PropertyDataExtractor.check_compatible(...)
```

Canonical JSON：

```python
optimization.base.canonical
```

独占创建 JSON：

```python
write_json_new(path, payload)
```

以上 API 的签名必须再对照源码核实。

特别注意：

- `PropertyStore.load()` 没有项目参数，必须额外验证 `metadata.project_id`。
- `ExperimentStore.load()` 应使用显式项目范围。
- 不允许仅凭 UUID 在所有数据目录中搜索。
- 不允许把 M2 的 `research_experiment` 当作 M4.2 的 `optimization_experiment`。
- 不调用 `ExperimentEngine.run()` 或 `reproduce()`。

所有输入读取操作必须是只读的。

---

# 4. 本阶段支持范围

## 4.1 数据来源

Phase 1A 仅支持：

1. M4.3 PropertyReport v1。
2. M4.2 optimization_experiment v1。
3. 用户显式提供的项目范围信息。
4. M4.3 报告中的完整 difference_values。
5. 报告中明确引用的原始实验记录。

暂不支持：

- 任意 CSV。
- Excel。
- 网络文献。
- 任意外部 JSON。
- 自动扫描整个硬盘寻找实验。
- 自动发现其他项目的数据。
- 从普通对话中抽取数学证据。

## 4.2 证据数量限制

遵循 Phase 0 契约：

- 最多 100 个实验引用。
- 最多 1,000 个 PropertyReport 引用。
- 最多 10,000 个 counterexample 引用。
- EvidenceRef 最多 12,000 个。
- 单次输入总量默认不超过 128 MiB。
- 单次报告差分行最多 100,000 条。

超过限制必须明确失败或要求分批。

不允许静默截断。

---

# 5. 数据结构实现

本阶段只实现来源闭包所需的数据结构。

不实现完整猜想对象。

## 5.1 Record Envelope

所有持久化记录遵循 Phase 0 的统一格式：

```json
{
  "schema_version": 1,
  "record_type": "evidence_bundle",
  "record_id": "UUID",
  "project_id": "UUID",
  "created_at": "ISO-8601-with-timezone",
  "content_sha256": "SHA256",
  "payload": {}
}
```

严格要求：

- 不接受额外字段。
- 不接受缺失必需字段。
- 不接受 NaN 或 Infinity。
- 不接受 Python bool 冒充整数。
- 不接受无时区时间。
- 不接受重复 JSON 键。
- 校验 canonical JSON 哈希。
- 哈希规则与 Phase 0 数据契约一致。

## 5.2 EvidenceRef

实现 Phase 1A 实际使用的三种来源类型：

### Experiment

```text
kind = experiment
```

需要绑定：

- experiment_id
- source_schema_version
- model_id
- model_version
- model_hash
- result_hash

### PropertyReport

```text
kind = property_report
```

需要绑定：

- property_id
- source_schema_version
- model_hashes

### Counterexample

```text
kind = counterexample
```

需要绑定：

- property_id
- row_index
- experiment_id
- model_hash
- row_sha256

严格按照 `CONJECTURE_DATA_CONTRACT.md` 实现。

Phase 1A 不创建 graph_node、graph_edge 或 confirmed_material 来源。

## 5.3 ArtifactRef

每个来源必须记录：

```text
path
file_sha256
snapshot_path
snapshot_file_sha256
media_type
hash_kind
```

原始文件和快照文件必须分别计算文件字节 SHA256。

## 5.4 Locator

支持：

```text
json_pointer
line_start
line_end
page_start
page_end
description
```

至少一种定位方式有效。

本阶段主要使用 JSON Pointer。

必须能从原始 JSON 快照中解析定位到的内容。

## 5.5 SourceObservation

保存：

- ref_id
- original_location
- source_identity
- hash_kind
- observed_at
- expected_sha256
- observed_sha256
- snapshot_sha256
- status

`expected_sha256` 必须说明来源依据：

- 如果来自父报告中的原始文件哈希，使用该声明值。
- 如果没有上游声明，则将首次读取的文件哈希明确作为采集时基准，并记录这一事实。
- 不得将首次观察伪装成第三方签名或外部真实性认证。

## 5.6 Omission

对于无法读取、缺失、过期、项目不匹配、未经确认或超出限制的来源，保存结构化原因。

不能把缺失来源伪装成正常 EvidenceRef。

## 5.7 EvidenceBundle

严格实现 Phase 0 数据契约。

核心字段：

```text
bundle_id
parent_bundle_ref
collection_purpose
research_question
project_manifest
experiment_refs
property_report_refs
counterexample_refs
knowledge_graph_refs
confirmed_material_refs
refs
model_hashes
parameter_domain
assumption_records
collection_request_hash
collector_version
collector_source_hash
selection_policy
source_manifest
omissions
completeness
freshness
evidence_level
formal_verification
```

本阶段固定：

```text
collection_purpose = generation

evidence_level = experimentally_observed

formal_verification = false
```

默认：

```text
selection_policy.default_period_scope =
decision_periods_only
```

但是必须保存完整原始报告，包括终端期记录。

不得因为默认未来模式挖掘使用决策期，就删除终端期证据。

---

# 6. 核心功能一：PropertyReport 来源解析

实现独立的 Evidence Resolver。

建议接口：

```python
class EvidenceSourceResolver:

    def resolve_property_report(
        self,
        property_id,
        project_id,
        property_store,
    ):
        ...

    def resolve_experiment(
        self,
        experiment_id,
        project_id,
        experiment_store,
    ):
        ...

    def resolve_difference_rows(
        self,
        property_report,
        experiment_records,
    ):
        ...
```

以上是建议接口，可以根据实际源码调整，但职责不能改变。

## 6.1 PropertyReport 验证

必须检查：

1. 文件真实存在。
2. 文件属于显式指定的 PropertyStore。
3. `property_id` 与请求一致。
4. Schema 版本正确。
5. `record_type` 正确。
6. `metadata.project_id` 与指定 project_id 一致。
7. `evidence_level` 为 `experimentally_observed`。
8. `formal_verification` 必须为 false。
9. `tested_experiments` 存在且结构合法。
10. `difference_values` 存在且符合实际 schema。
11. model_hash 与原始实验记录一致。
12. 相关来源路径和哈希可核验。

不允许仅因为 JSON 能够解析，就认为它是可信报告。

## 6.2 ExperimentRecord 验证

必须逐一解析报告引用的全部实验。

检查：

- experiment_id
- record_type
- project_id
- model_id
- model_version
- model_hash
- result_hash
- configuration
- input_configuration
- demand_distribution
- horizon
- state_space
- action_space
- solver_config
- numerical_tolerance
- code_provenance

具体字段以真实 Schema 为准。

特别注意：

`research_experiment` 和 `optimization_experiment` 必须严格区分。

不得用研究摘要代替原始数值记录。

## 6.3 跨文件一致性

必须比较：

PropertyReport.tested_experiments

与

ExperimentRecord

之间的真实关联。

检查：

- 实验 ID。
- 模型哈希。
- 原始文件路径。
- 原始文件哈希。
- 数据哈希。
- 参数。
- 需求分布。
- 期数。
- 代码来源。

如果报告声明的原始文件哈希与当前文件不同：

```text
status = stale
```

如果项目不一致：

```text
status = failed
```

如果实验缺失：

```text
status = failed
```

如果字段缺失：

保留 unknown 或结构化 omission，不能编造。

对于多实验报告，逐个解析每个实验，保留原始模型哈希列表，不得伪造公共模型哈希。

---

# 7. 核心功能二：完整 difference_values 来源闭包

这是本阶段最重要的功能。

M4.3 的 `difference_values` 保存实际检查项，而 `counterexamples` 只是最多 20 项的预览。

因此：

**必须以完整 difference_values 为依据，不能使用 counterexamples 缓存代替完整差分数据。**

## 7.1 完整差分数据提取

逐行处理：

```text
/difference_values/0
/difference_values/1
/difference_values/2
...
```

对每一行：

1. 保存真实 row_index。
2. 计算 canonical JSON SHA256。
3. 保存 JSON Pointer。
4. 保存实际 period。
5. 保存实际 state。
6. 保存原始 difference/value。
7. 保存方向和状态。
8. 保存对应 experiment_id。
9. 保存对应 model_hash。
10. 保留所有原始字段。

字段名称和状态枚举必须以实际源码为准。

禁止重新解释或修改原始差分值。

## 7.2 Counterexample 完整性

必须扫描完整 difference_values 中的全部违反项。

例如：

```text
difference_values:
    row 0: holds
    row 1: holds
    row 2: violated
    ...
    row 25: violated
```

即使：

```text
counterexamples
```

只保存前 20 个，也必须能够找到第 25 行及其真实来源。

对每一个实际违反项，生成对应的 Counterexample EvidenceRef。

定位：

```text
/difference_values/{row_index}
```

保存：

- property_id
- row_index
- experiment_id
- model_hash
- row_sha256
- parent_ref_ids

不得为反例生成虚假的外部 UUID。

## 7.3 差分行索引

新增一个独立的来源审计文件：

```text
difference-row-index.json
```

对每份报告记录所有 difference_values 行的：

- row_index
- json_pointer
- row_sha256
- period
- period_role
- state locator
- status
- experiment_id
- model_hash

原始数值仍以完整 PropertyReport 快照为准。

这个索引只是定位和审计辅助文件，不替代原始报告，也不扩展 EvidenceBundle 的封闭字段。

## 7.4 完整性判断

必须审查 M4.3 实际保存逻辑和 coverage 元数据。

判断：

- difference_values 是否保存全部实际检查项。
- 是否存在截断。
- 是否存在缓存上限。
- 是否存在分页。
- 是否存在遗漏。
- 是否能够通过 coverage 验证完整行数。

不得把：

```text
len(difference_values) > 0
```

直接解释为：

```text
complete = true
```

如果没有可靠证据证明差分列表完整：

```text
completeness = partial
```

并明确说明原因。

如果完整来源无法读取：

```text
completeness = failed
```

禁止把不完整的 EvidenceBundle 交给未来 Pattern Miner 当成完整证据。

---

# 8. 核心功能三：决策期和终端期语义

必须保留原始 period，不做任何重新编号。

根据原实验 horizon 判断：

```text
0 <= t < T  : decision_period

t == T      : terminal_period
```

具体 period 语义以实际模型和报告 Schema 为准。

要求：

1. 不删除终端期。
2. 不将终端零表当作决策期性质证据。
3. 不将 terminal_period 自动解释为决策。
4. 对超出合法期数的记录报错或标记 invalid。
5. 对无法确认的期数保留 unknown。

EvidenceBundle 保留完整差分。

未来 Pattern Miner 默认使用 decision_periods_only，但这是后续模块的选择策略，不是本阶段删除数据的理由。

---

# 9. 核心功能四：文件哈希和安全路径

## 9.1 哈希规范

严格区分：

### 原始文件哈希

```text
SHA256(file_bytes)
```

### 选中 JSON 内容哈希

```text
SHA256(canonical_json(selected_payload))
```

### 差分行哈希

```text
SHA256(canonical_json(difference_row))
```

Canonical JSON 必须复用：

```python
optimization.base.canonical
```

除非经源码审查确认存在兼容问题。

不得混淆三种哈希。

## 9.2 来源快照

对每个原始 PropertyReport 和 ExperimentRecord：

1. 计算原文件 SHA256。
2. 读取并解析。
3. 复制原始文件字节。
4. 计算快照 SHA256。
5. 再次读取原始文件并计算 SHA256。
6. 确认复制前后原文件没有变化。
7. 确认快照与原文件一致。

快照必须保留原始 JSON 字节。

不能通过重新序列化覆盖原始文件。

## 9.3 安全路径

必须：

- 使用明确的 approved_source_roots。
- 规范化绝对路径。
- 拒绝目录穿越。
- 拒绝路径逃逸。
- 检查符号链接。
- 检查 Windows 路径大小写和盘符。
- 不允许 URL 作为文件来源。
- 不允许从报告中的任意路径直接读取文件。
- 必须确认真实路径属于批准的来源根目录。

输出目录必须与只读输入目录隔离。

如果源文件发生变化，返回 stale，不得继续生成 validated bundle。

---

# 10. 核心功能五：EvidenceBundle 构造和验证

建议实现：

```python
class EvidenceClosureService:

    def collect(
        self,
        request,
    ):
        ...

    def validate(
        self,
        bundle,
    ):
        ...

    def revalidate(
        self,
        bundle_path,
    ):
        ...
```

## 10.1 构造规则

必须满足：

1. 每个 PropertyReport 都存在。
2. 每个报告引用的实验都能解析。
3. 每个实验都属于指定项目。
4. 每个来源文件都有哈希。
5. 所有差分行都能定位。
6. 每个违反项都能反向定位。
7. 所有来源都有 parent_ref_ids 关系。
8. 不存在悬空 RefID。
9. 不存在跨项目引用。
10. 不存在伪造的 model_hash。
11. 不存在虚假的 experiment_id。
12. EvidenceBundle 严格符合 Phase 0 Schema。

RefID 必须根据：

- project_id
- source kind
- original ID
- content hash
- locator

确定性生成：

```text
e:<64位SHA256>
```

同一来源和同一定位符必须得到相同 RefID。

## 10.2 项目隔离

本阶段每次收集必须显式指定：

```text
project_id
```

PropertyReport 和 ExperimentRecord 必须匹配该项目。

不同项目的数据不能合并进同一个 EvidenceBundle。

## 10.3 Evidence Level

数值证据固定：

```text
evidence_level = experimentally_observed

formal_verification = false
```

不允许生成：

```text
formally_verified
```

## 10.4 Bundle Completeness

严格区分：

```text
complete_for_explicit_request

partial

failed
```

定义：

**complete_for_explicit_request**

所有必需报告、实验、完整差分来源和文件快照均已成功解析与核验。

**partial**

必需来源基本存在，但有未解决的可选来源或无法证明的完整性事项。不得进入后续可采信证据流程。

**failed**

必需报告、实验、项目归属、哈希或来源定位失败。

另行保存：

```text
freshness:
    current
    stale
    unavailable
```

不得混淆 completeness 和 freshness。

---

# 11. 项目清单和研究问题

EvidenceBundle 需要：

- project_manifest
- research_question

必须明确处理：

1. 优先使用项目中真实存在的项目清单。
2. 如果没有正式项目清单，允许根据显式 project_id 和 approved_source_roots 生成一个最小 scope manifest。
3. 生成的 manifest 必须明确标注为应用生成的范围清单。
4. 不得将生成的清单伪装成原始项目文件。
5. research_question 必须来自用户显式输入。
6. 本阶段不从 LLM、CSV 或自由扫描自动生成研究问题。

生成清单也必须保存哈希和来源说明。

---

# 12. 推荐新增文件范围

优先只新增文件。

建议目录：

```text
src/or_discovery/conjectures/

    __init__.py

    contracts.py

    validation.py

    evidence.py

    cli.py

    __main__.py
```

具体模块：

| 文件 | 职责 |
|---|---|
| `contracts.py` | EvidenceBundle、EvidenceRef、ArtifactRef、Locator 等严格数据对象 |
| `validation.py` | Schema、项目归属、引用闭包和哈希校验 |
| `evidence.py` | PropertyReport、ExperimentRecord、difference_values 来源解析 |
| `cli.py` | 独立只读命令行入口 |
| `__main__.py` | 支持 `python -m or_discovery.conjectures` |
| `__init__.py` | 包初始化 |

不要为了本阶段创建大量空模块。

**不创建 Pattern Miner、Generator、Critic、Refinement 或 Counterexample Service。**

## 测试文件

建议：

```text
tests/

    test_conjecture_evidence_contracts.py

    test_conjecture_evidence_validation.py

    test_conjecture_evidence_sources.py

    test_conjecture_evidence_integrity.py

    test_conjecture_evidence_cli.py

    test_conjecture_evidence_integration.py
```

测试文件必须与原测试分离。

不得修改旧测试来让新功能通过。

---

# 13. TDD 开发顺序

必须先写失败测试，再实现。

## Step 1：严格契约测试

测试：

- 合法 EvidenceBundle。
- 非法 Schema 版本。
- 缺失字段。
- 多余字段。
- 错误 UUID。
- 错误 SHA256。
- NaN。
- Infinity。
- bool 冒充整数。
- 无时区时间。
- 重复 JSON 键。
- 错误 Record.content_sha256。
- 非法 RefID。
- 悬空 parent_ref_ids。

## Step 2：PropertyReport 来源解析测试

测试：

- 正确报告。
- 报告不存在。
- property_id 不匹配。
- project_id 不匹配。
- 错误 record_type。
- 错误 schema version。
- 缺失 tested_experiments。
- 缺失 difference_values。
- 错误 model_hash。
- 原文件哈希变化。

## Step 3：ExperimentRecord 来源解析测试

测试：

- 正确 optimization_experiment。
- 不存在的 experiment_id。
- 错误 project_id。
- 错误 model_hash。
- 错误 result_hash。
- 错误 file_sha256。
- 数据哈希不匹配。
- 研究摘要被错误当作数值实验。
- 同名 UUID 在不同 store 中不允许混淆。

## Step 4：Difference Row 测试

必须覆盖：

- 单行差分。
- 多行差分。
- 多实验报告。
- 多模型哈希。
- 全部违反项。
- 超过 20 个违反项。
- 第 21 项违反记录。
- 差分行索引错误。
- JSON Pointer 错误。
- row_sha256 错误。
- 缺失行。
- 截断数组。
- coverage 计数不一致。
- 只有 counterexamples 缓存但没有完整差分。
- 无法确认差分完整性。

## Step 5：项目隔离测试

测试：

- 正确项目。
- 不同项目的 PropertyReport。
- 不同项目的 ExperimentRecord。
- 报告引用另一个项目的实验。
- 跨项目混合。
- 缺失项目 ID。
- 未知项目归属。

所有跨项目测试必须失败。

## Step 6：文件安全测试

测试：

- 普通文件。
- 文件被修改。
- 读取期间文件变化。
- 目录穿越。
- 相对路径逃逸。
- symlink escape。
- Windows 不同盘符。
- 输出文件已存在。
- 快照哈希不一致。
- 源文件前后哈希不一致。

symlink 测试在平台不支持时明确跳过，不得伪称通过。

## Step 7：EvidenceBundle 测试

测试：

- 完整来源链。
- partial 来源链。
- failed 来源链。
- stale 来源链。
- 同输入 RefID 一致。
- 同一报告和实验重复引用去重。
- 所有 parent_refs 存在。
- 所有 EvidenceRef 可解析。
- formal_verification 永远为 false。
- 输入文件哈希保持不变。
- 相同来源生成一致的来源投影哈希。

---

# 14. 真实 M4.3 集成验收

必须使用实际保存的 M4.3 数据，而不只是人工构造的 fixture。

已知真实报告：

### 单调性反例

```text
PropertyReport:
9e4f4757-0f22-4186-8107-8bfbba92c425

ExperimentRecord:
978988aa-71c5-4aa8-8609-bb0c50f4c992
```

### 次模性反例

```text
PropertyReport:
9cd1d300-e092-4d3a-abdb-59839cbcb839

ExperimentRecord:
93f43387-37c6-4c05-bca6-2a3d1107160e
```

已知 M4.3 accepted 报告目录：

```text
validation/milestone-4-3-implementation/
    cli-demo-accepted/
        properties/
```

原始实验记录可能分布在：

```text
validation/milestone-4-implementation/
    cli-demo/
        numerical-runs/
```

以及：

```text
validation/milestone-4-3-implementation/
    cli-demo-accepted/
        parameter-experiments/
```

必须以 PropertyReport.tested_experiments 中的真实来源路径和哈希确定实际 ExperimentStore 根目录。

不能因为上面列出了目录，就假设所有实验都位于同一个目录。

实际项目 ID 应从真实报告和实验中核对。已知 M4.3 演示项目 ID：

```text
85720e4a-767f-4ea2-9688-a336ab0b6e75
```

必须再次验证，不得直接信任这个常量。

至少完成两个真实闭包案例。

如果某个报告或实验已经不存在，保留真实失败结果，不得伪造替代数据。

## 每个真实案例需要输出

```text
PropertyReport ID

Experiment IDs

Project ID

Property Type

Model Hashes

Original File Paths

Original File SHA256

Snapshot File SHA256

Difference Row Count

Violated Row Count

Counterexample Ref Count

Difference Row Hashes

Completeness

Freshness

EvidenceBundle ID

EvidenceBundle Content SHA256
```

必须能够重新打开 EvidenceBundle，并独立验证其中所有引用。

---

# 15. CLI 开发

不得修改根 CLI。

增加独立入口：

```powershell
& $py -m or_discovery.conjectures --help
```

建议命令：

```powershell
# 查看命令
& $py -m or_discovery.conjectures --help

# 查看指定报告的来源结构
& $py -m or_discovery.conjectures evidence inspect-report `
    --properties-root $properties `
    --property-id $reportId

# 建立来源闭包
& $py -m or_discovery.conjectures evidence close `
    --project-id $projectId `
    --properties-root $properties `
    --experiments-root $experiments `
    --property-id $reportId `
    --approved-source-root $sourceRoot `
    --output-root $outputRoot `
    --research-question "研究该报告中的库存性质"

# 验证已生成的 Bundle
& $py -m or_discovery.conjectures evidence verify `
    --bundle $bundlePath
```

如果项目现有 CLI 命名习惯不同，可以调整命令，但必须保留相同功能。

参数必须显式指定：

- project_id
- PropertyStore 根目录
- ExperimentStore 根目录
- PropertyReport ID
- approved source roots
- output root
- research question

第一版不支持模糊自动搜索。

## 输出结构

建议：

```text
m4-4-phase-1a/
    bundles/
        <bundle_id>.json

    snapshots/
        properties/
            <property_id>.json

        experiments/
            <experiment_id>.json

        project/
            scope-manifest.json

    audits/
        difference-row-index/
            <property_id>.json

        closure/
            <bundle_id>.json

    verification.json
```

所有输出文件必须独占创建。

如果文件已经存在，明确失败，不覆盖。

---

# 16. 冻结保护

这是硬性要求。

以下模块全部冻结：

```text
M1
M2
M3
M4.1
M4.2
M4.3
```

具体禁止修改：

- `research_agent.py`
- `research_memory.py`
- `research_context.py`
- `llm.py`
- `experiments/models.py`
- `experiments/storage.py`
- `experiments/engine.py`
- `discovery/reports.py`
- `discovery/storage.py`
- `discovery/data.py`
- `discovery/actions.py`
- `discovery/detectors.py`
- `discovery/structure.py`
- `discovery/sensitivity.py`
- `discovery/counterexamples.py`
- `discovery/integration.py`
- `knowledge_graph/`
- 根 CLI
- 原始研究数据
- 原始 M4.3 PropertyReport
- 原始 ExperimentRecord
- EconCSLib 第三方源码及索引

不得修改五份 Phase 0 设计文档。

不得执行：

```python
ExperimentEngine.run(...)
ExperimentEngine.reproduce(...)
```

不得：

- 运行新实验。
- 创建新的 PropertyReport。
- 修改旧报告。
- 修改旧实验。
- 更新 Knowledge Graph。
- 创建正式 Theorem。
- 安装新依赖。
- 安装 Lean。
- 调用 LLM。
- 调用任何付费 API。
- 执行外部第三方源码。

如确实需要修改既有文件，先停止并报告原因，不得自行突破冻结范围。

---

# 17. TDD 实施和阶段验证

执行顺序：

### 第一阶段：建立基线

```powershell
Set-Location 'C:\Users\Administrator\Documents\ChatGPT\吃饭了'

$py = '.\.venv\Scripts\python.exe'

& $py --version

& $py -m unittest discover -s tests -v
```

记录：

- 测试总数。
- 成功数量。
- 跳过数量。
- 失败数量。
- 错误数量。
- 运行时间。

建立本次基线文件哈希清单。

### 第二阶段：先写测试

先新增测试。

记录预期失败证据。

不允许先写完全部实现再补测试。

### 第三阶段：逐模块实现

每完成一个模块：

1. 运行对应测试。
2. 检查错误。
3. 检查输入文件哈希。
4. 检查新增文件。
5. 保存测试日志。

### 第四阶段：完整回归

```powershell
& $py -m unittest discover -s tests -v
```

所有原有有效测试必须继续通过。

原有两个可选测试的跳过状态应如实报告。

### 第五阶段：真实 CLI

执行：

- `--help`
- inspect-report
- close
- verify

使用真实 M4.3 数据完成两个案例。

### 第六阶段：冻结检查

重新计算基线文件哈希。

确认所有旧文件未变化。

特别确认：

- 原 M4.3 报告未修改。
- 原 M4.2 实验未修改。
- 原 KG 数据库未修改。
- 原 Research Memory 未修改。
- 根 CLI 未修改。

---

# 18. 最终交付物

必须生成：

## 1. 任务书

```text
M4_4_PHASE_1A_CODEX_TASK.md
```

保存本次正式实施范围和验收要求。

## 2. 设计说明

```text
EVIDENCE_SOURCE_CLOSURE_DESIGN.md
```

说明：

- 实际源数据结构。
- EvidenceBundle 结构。
- EvidenceRef 结构。
- 来源解析过程。
- 文件哈希规则。
- 差分行定位规则。
- 完整性判断。
- stale 检查。
- 项目隔离。
- 已知限制。

## 3. 实施报告

```text
M4_4_PHASE_1A_IMPLEMENTATION.md
```

必须记录：

- 开发环境。
- 基线测试结果。
- 实际源码审查结果。
- 新增文件。
- 修改文件。
- 每个模块的功能。
- 实际运行命令。
- 真实数据验收。
- 所有测试结果。
- 冻结检查结果。
- 已知限制。
- 下一阶段建议。

## 4. 机器验证结果

```text
validation/m4-4-phase-1a/verification.json
```

包含：

```text
baseline_test_results
final_test_results
new_test_results
real_closure_cases
property_report_ids
experiment_ids
project_ids
difference_row_counts
violated_row_counts
bundle_hashes
source_hashes
snapshot_hashes
completeness_results
freshness_results
frozen_file_hash_results
cli_results
```

不得填入没有实际运行的数据。

## 5. 验证日志

至少保存：

```text
baseline-tests.log

tdd-red-tests.log

targeted-tests.log

final-tests.log

cli-validation.log

freeze-verification.json
```

---

# 19. 最终验收标准

以下全部满足，Phase 1A 才能验收通过。

| 验收项 | 必须达到 |
|---|---|
| 严格数据契约 | 通过 |
| PropertyReport 真实来源解析 | 通过 |
| ExperimentRecord 真实来源解析 | 通过 |
| 项目隔离 | 通过 |
| Model Hash 一致性 | 通过 |
| 原始文件 SHA256 | 通过 |
| 快照 SHA256 | 通过 |
| difference_values 全量定位 | 通过 |
| 第 21 条及以后反例 | 通过 |
| 完整性和截断识别 | 通过 |
| JSON Pointer | 通过 |
| row_sha256 | 通过 |
| 决策期与终端期区分 | 通过 |
| stale 检查 | 通过 |
| 路径穿越防护 | 通过 |
| EvidenceBundle 严格验证 | 通过 |
| Bundle 可重读 | 通过 |
| 真实 M4.3 案例 | 至少 2 个 |
| 全部旧测试 | 无回归 |
| 冻结文件 | 哈希不变 |
| 根 CLI | 不变 |
| 输入原始数据 | 不变 |

任何关键来源无法验证时，不允许为了通过验收而降低完整性标准。

可以真实交付 partial/failed 结果，但必须明确说明原因。

---

# 20. 明确禁止提前开发的功能

本阶段只到 Evidence Source Closure 为止。

以下功能全部禁止：

### Phase 1B
- Mathematical Pattern Miner。
- PatternCandidate。
- 多实验规律归组。
- 性质模式自动提取。

### Phase 2
- LLM Conjecture Generator。
- Prompt Builder。
- ConjectureCandidate。
- 结构化猜想生成。
- 真实 LLM 调用。

### Phase 3
- Conjecture Critic。
- Human Review。
- 猜想审批流程。

### Phase 4
- Counterexample Service。
- 新的反例搜索算法。
- Conjecture Refinement。

### M4.5
- Danus 集成。
- Archon 集成。
- Lean 代码生成。
- Proof Preparation。

本阶段不创建 Conjecture Registry SQLite 数据库，不进行数据库迁移。

只保存 EvidenceBundle JSON 快照和必要的审计文件。

---

# 21. 开发完成后的停止条件

当 Phase 1A 的所有代码、测试、真实案例和交付文档完成后：

**立即停止开发。**

不要自动开始 Phase 1B。

不要因为 EvidenceBundle 已经生成，就自动创建 PatternCandidate。

不要调用 LLM。

不要生成猜想。

等待用户和 GPT 审查：

1. EvidenceBundle 的数据契约。
2. 来源闭包的完整性。
3. 真实反例的来源定位。
4. 项目隔离。
5. 哈希和 stale 处理。
6. 全部测试结果。
7. 冻结保护结果。

只有 Phase 1A 正式验收通过并得到用户批准后，才允许进入 Phase 1B。

**本任务的最终目标只有一个：让 OR-Discovery 的数学研究证据真实、完整、可追溯、可验证。**

请直接在当前 Codex 工作区实施，不要只输出建议或代码片段。