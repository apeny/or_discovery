# OR-Discovery M4.4 Phase 4A 实施结果

已完成确定性有限域数值反例搜索；只新增代码、测试和隔离验收产物。没有修改候选正文、版本、Phase 3 审核结论或旧模块，也未开始 Phase 4B。

## 实际新增文件

- `src/or_discovery/conjectures/counterexample_search/__init__.py`
- `src/or_discovery/conjectures/counterexample_search/cli.py`
- `src/or_discovery/conjectures/counterexample_search/domain.py`
- `src/or_discovery/conjectures/counterexample_search/evaluator.py`
- `src/or_discovery/conjectures/counterexample_search/models.py`
- `src/or_discovery/conjectures/counterexample_search/optimizer.py`
- `src/or_discovery/conjectures/counterexample_search/search.py`
- `src/or_discovery/conjectures/counterexample_search/storage.py`
- `src/or_discovery/conjectures/counterexample_search/verifier.py`
- `src/or_discovery/conjectures/search.py`
- `tests/test_conjecture_search_authorization.py`
- `tests/test_conjecture_search_cli.py`
- `tests/test_conjecture_search_evaluator.py`
- `tests/test_conjecture_search_optimizer.py`
- `tests/test_conjecture_search_service.py`

- `validation/m4-4-phase-4a/acceptance.py`、`finalize.py`：可审查的离线验收与交付脚本。
- 本报告及 `validation/m4-4-phase-4a/verification.json`、`acceptance.json`、日志、冻结清单和 `cli/`、`inputs/`、`real-cases/`、`determinism-repeat/` 下的不可变 JSON。完整文件列表见机器结果 `added_files`。
- 修改、删除的旧文件：0。未安装依赖；搜索服务未调用 LLM/API，未操作 Lean、KG 或 ResearchMemory。授权测试在临时目录复用既有 Mock 生成、Registry 和人工审核夹具，不写真实 Registry，也不把测试接受记录当作用户接受。

## 接口与实现

```python
from or_discovery.conjectures.search import CounterexampleSearchService
result = CounterexampleSearchService().search(
    candidate=candidate_path, evidence_bundle=bundle_path,
    search_spec=search_spec_path, output_root=new_directory,
)
```

输入可以是已验证对象或 JSON 路径；内存 Bundle 另需 `bundle_path`，以核实真实来源闭包。SearchSpec 使用严格版本 1 契约，列出类型化变量域、有限参数点、期数、容差、AST 访问预算、求解次数预算、超时、种子、停止策略、来源根及授权凭据。真实可执行样例位于 `inputs/monotonicity/search-spec.json` 和 `inputs/submodularity/search-spec.json`。不创建新的数据库或迁移。

复用真实接口：`ReviewRegistry.get_candidate/get_record/latest_critic` 只读授权；`CriticContext.load` 复用 Phase 1A 来源闭包与 Phase 1B 绑定；`ast.validate_ast` 复用冻结类型系统；`create_inventory/model_hash` 构造并核对模型；`ExperimentEngine.run` 保存完整价值函数、策略和来源；`PropertyDataExtractor.from_file` 与 `OptimalActionSetAnalyzer.analyze` 重算所有可行动作的 Q 值。旧优化和实验模块未修改。

每组显式模型参数经可行性校验、规范化和哈希后，在隔离 Python 子进程中运行受限 DP；随后按 AST 有限域求值。确定性参数枚举只处理用户明确列出的离散点，不推导无限域、连续区间或插值状态。`V(t,x)` 必须在实际可达层内；严格最优动作来自浮点 Q 值等于最小值的全集，epsilon 最优动作来自 Q 值差不超过原 epsilon 的全集；不复用单个字典序策略冒充动作全集。终端期可读取 V，不存在终端订货动作。

支持 Constant（整数、约分有理数、绑定来源容差的 decimal_observation、布尔）、Variable、Addition、Subtraction、Multiplication、Comparison、Inequality、LogicalAnd、LogicalOr、Implication、ForAll、Exists、FunctionApplication、Tuple、FiniteSet，并支持冻结 AST 已有的有界 IndexedVariable、SetMembership。内置函数仅 `inventory.value.numeric.v1`、`inventory.optimal_actions.epsilon.v1`、`inventory.optimal_actions.float_strict.v1`。未知函数、Interval、任意代码节点均安全拒绝；没有 eval/exec。

全称命题一个合法失败点即可产生候选；存在命题须穷举其原有限域的所有外层点才能否定，部分域失败仍为 inconclusive。嵌套量词保留逐层证书；蕴含前件不成立不产生反例。JSON 证书保存所有实际检查点的变量赋值、函数值、可达状态、决策/终端标记、左右值和字面 AST 比较界限；不会额外再添加一次 epsilon。

所有候选均通过新优化任务独立重新加载配置、核对哈希并重算表达式。验证保留违反幅度、容差、完整 AST 证书和新实验路径；复算未违反保留 `unconfirmed_numerical_candidate`，仍违反才为 `validated_numerical_witness`。求解次数含复核任务，超预算返回 inconclusive；DP 自身状态、动作、转移上限继续生效。子进程 timeout 会终止求解；源读取/序列化等宿主 I/O 只在阶段边界检查总时间，不是硬实时承诺。

## 授权、范围和保存

普通搜索必须绑定当前 `human_reviewed` 投影、最新 Critic 和有效 `review_for_testing` 人工接受记录；撤销/旧投影不可重用。诊断模式只接受已存在冲突的 `critic_reviewed` 候选、最新确切 Critic，且只在原猜想域复核。服务在结束前再次检查授权和来源。不会改变任何状态或产生人为接受记录。

`conjecture_domain` 限定原有限模型和 AST 定义域。`exploratory_extension` 需要显式确认与普通人工测试授权；所有探索结果保守标为 exploratory_only，不计原命题新反例。它不能把新的 stencil 标签当作新不等式，也不能扩大严格/epsilon 最优集合。变量作为函数参数时仍必须满足实际可达性与合法动作域。

每个新输出根含 `inputs/`、`search-runs/`、`witnesses/`、`evaluations/`、`experiments/`、`audits/`、`verification.json`。记录含版本、ID、项目、候选版本引用、Bundle/Pattern 引用、搜索配置/域/来源/模型/结果哈希和带时区时间。实验保留完整配置、需求分布、全部 V 和策略、code provenance（未知 revision 仍为 unknown）。独占创建且冲突报错，失败任务已有的 JSON 也进入产物清单。

## 真实案例

| 案例 | Phase 3 候选 ID | 本次主 SearchRun ID | 重新计算的不等式违反 |
|---|---|---|---|
| monotonicity | `761b04a9-6219-4732-b378-ba15c34abd87` | `49768a16-e86b-4dbc-ae5f-1bccb9f45678` | 0.25 > 1e-09 |
| submodularity | `2cc93923-92d4-401b-9d6e-7c2195ab54cf` | `98a233d2-72c7-4e5f-bd7f-abd05b06c653` | 1.0 > 1e-09 |

单调性：t=2，库存 (0,1) 到 (0,2)，价值 0.8500000000000001 到 1.1，差分 0.25；违反幅度 0.249999999。
次模性：t=2，四点交叉差分 1.0；违反幅度 0.999999999。具体函数值、位置、原反例 RefID、模型哈希和独立复算记录见两个 Witness。

两个不同历史冲突都独立复现；各运行 2 次 DP（发现与验证）。另将单调性原样重跑一次进行确定性验收。因此最终验收保存 3 个 SearchRun、3 条已复算的数值 Witness，涉及 2 个不同历史反例；本阶段验收没有发现新的原命题反例。修复前的另外 3 份运行也保留在原目录，未混入最终计数。两条旧候选仍为 critic_reviewed，既有冲突与审核意见完整保留。重复运行的 determinism_fingerprint 相同；随机 ID、时间和新实验 ID 不要求相同。

## CLI

```powershell
.venv/Scripts/python.exe -m or_discovery.conjectures.search --help
.venv/Scripts/python.exe -m or_discovery.conjectures.search run `
  --candidate validation/m4-4-phase-4a/inputs/monotonicity/candidate.json `
  --bundle validation/m4-4-phase-1a/real-cases/monotonicity/bundles/9d271f42-799e-454c-a950-0086f429647e.json `
  --search-spec validation/m4-4-phase-4a/inputs/monotonicity/search-spec.json `
  --output-root validation/m4-4-phase-4a-user-run-01
.venv/Scripts/python.exe -m or_discovery.conjectures.search verify `
  --run validation/m4-4-phase-4a/final-acceptance/real-cases/monotonicity/search-runs/49768a16-e86b-4dbc-ae5f-1bccb9f45678.json
.venv/Scripts/python.exe -m or_discovery.conjectures.search show `
  --run validation/m4-4-phase-4a/final-acceptance/real-cases/monotonicity/search-runs/49768a16-e86b-4dbc-ae5f-1bccb9f45678.json
```

`show --witness <path>` 查看完整反例及 verification；`show --audit <path>` 查看审计。`verify` 仅检查已存产物的哈希、类型和范围，不再求解、不授予证明状态。run 正常数值结果退出 0，未决/unsupported/stale/failed 或路径冲突退出 2。原根 CLI 没有修改。

## 验证结果

- 基线：559 项，557 通过、2 项原有可选依赖跳过（187.738s）。
- 新增 36 项 unittest，全部通过。TDD 初始缺模块失败与缺验证字段/CLI 失败均保留日志，定向测试及真实 DP 集成随后通过。
- 首次完整回归 593 项通过后，输入复查发现 Int/Rational 覆盖域接受浮点赋值的类型边界，已新增拒绝与精确有理数恢复测试再修复。整数域只接收整数；有理数覆盖域使用整数或 exact_rational 分子/分母对象，不能暗中转换 float。
- 最终代码完整回归：595 项，593 通过、2 项原有可选依赖跳过，0 失败（230.233s），日志 `final-tests-validated.log`。该修复使最终回归多运行一次，历史日志 `final-tests.log` 保留未覆盖。
- 最终真实模型/CLI 产物位于 `final-acceptance/`，含两案例和一次确定性重复；修复前的三份运行也原样保留，机器验收计数仅统计最终三份运行。
- CLI run/verify/show、重复运行、根模块/控制台入口、旧 Phase 1 和 Phase 3 入口均实际执行通过；失败预算、撤销授权、source stale、浮点边界、量词、动作平局、输出冲突和产物篡改均有测试。
- 2436 个既有文件哈希全部保持一致（复用 Phase 3 冻结清单与其显式新增列表；不含虚拟环境和缓存）。详见 `frozen-file-check.json`。没有扫描整个仓库或全部历史性质报告。

## 限制与停止点

目前支持现有双产品独立随机需求库存模型、单个固定源配置，以及显式有限参数枚举。多个不同固定模型绑定、安全 catalog 未登记的状态转移/目标函数符号、任意 LaTeX、无限/连续域、无语义的 stencil 扩展均不支持；不猜测或修复候选正文。当前 AST 把性质写成已列 stencil 的有限公式，因此参数扩展只能重算这些已声明公式，不能宣称检验了新模型的所有状态。

结果是 IEEE-754 数值证据，没有认证误差界。`witness_validated` 不等于数学证明，`no_counterexample_in_tested_domain` 不表示猜想为真；所有 formal_verification 均为 false。没有创建 Theorem、Lean 导出、猜想新版本或 Phase 4B 修订。Phase 4A 到此停止，等待审查。
