# M4.1 Optimization Model Engine：设计与实现

日期：2026-11-26（Asia/Shanghai）。本阶段实现标准库有限状态随机优化接口和双产品库存 DP；批量实验见 [EXPERIMENT_ENGINE_DESIGN.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/EXPERIMENT_ENGINE_DESIGN.md)，实际交付证据见 [MILESTONE_4_IMPLEMENTATION.md](C:/Users/Administrator/Documents/ChatGPT/吃饭了/MILESTONE_4_IMPLEMENTATION.md)。

## 1. 模块边界

新增 [optimization 包](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/optimization)，未修改 M1–M3：

| 模块 | 职责 |
| --- | --- |
| [base.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/optimization/base.py) | Variable、Outcome、FiniteHorizonModel Protocol、有限数值校验和模型描述哈希 |
| [distributions.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/optimization/distributions.py) | 显式有限离散需求分布，输入权重与实际 PMF 分开保存 |
| [inventory.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/optimization/inventory.py) | InventoryParameters、双产品库存模型、可行域、转移、成本和假设 |
| [dp.py](C:/Users/Administrator/Documents/ChatGPT/吃饭了/src/or_discovery/optimization/dp.py) | 独立通用有限期 DP、求解配置、可达层、价值函数与策略 |

模型参数没有写入求解器。DP 只依赖模型接口，已用一个独立的一维模型验证，不要求库存或两个产品。实验层当前的模型工厂和记录重建支持这一批双产品模型，后续可扩展受控模型工厂。

## 2. 统一模型接口

```python
class FiniteHorizonModel(Protocol):
    horizon: int
    initial_state: tuple[int, ...]
    state_variables: tuple[Variable, ...]
    decision_variables: tuple[Variable, ...]

    def feasible_actions(self, period, state): ...
    def outcomes(self, period, state, action): ...
    def transition(self, period, state, action, demand): ...
    def stage_cost(self, period, state, action, demand): ...
    def terminal_cost(self, state): ...
    def describe(self) -> dict: ...
```

Variable 记录名称、integer 类型、上下界；Outcome 记录随机扰动向量及其概率。首版支持可枚举整数状态和动作，模型负责提供正确的可行动作与随机结果；求解器验证形状、状态界、概率质量、有限成本和计算上限。不是连续优化、混合整数规划或通用非线性求解器。

## 3. 双产品随机库存模型

模型 ID：`two-product-stochastic-inventory`；自定义模型版本：`1.0.0`。此版本是当前实现声明的数学契约版本，不是 Git 发布标签。

建模选择明确如下：周期审查、整数非负库存/订货、零提前期、先订货后需求、缺货为丢失销售。两产品需求相互独立，各期也独立，需求分布平稳。目标是有限期总期望成本最小化，折扣因子为 1。

状态 `x_t=(x1,x2)` 是订货前库存；动作 `q_t=(q1,q2)`，可行域：

```text
q1, q2 为非负整数
q1 + q2 <= Q
```

Q 是每期共享订货数量容量，不是仓储上限。没有另加隐藏库存容量，也没有把高库存截到某个网格端点。

需求 `D_t=(D1,D2)` 到达后：

```text
x'_i    = max(x_i + q_i - D_i, 0)
lost_i  = max(D_i - x_i - q_i, 0)
g_t     = sum_i [c_i*q_i + h_i*x'_i + p_i*lost_i]
g_T(x)  = sum_i terminal_inventory_cost_i * x_i
```

c 是订货成本，h 是每期末持有成本，p 是单位丢失销售惩罚；各系数必须有限且非负。终端成本默认 `[0,0]`，保存时明确解析为零；若配置非零，它是在最后一期持有成本之外的终端费用。没有收益、残值、积压、提前期、替代需求或跨产品需求相关性的隐式实现。

初始库存、期数、容量、两产品的全部成本和需求分布均由配置提供。非法浮点状态、布尔值、负库存、超容量订货、非有限成本和不支持的字段都明确报错。

## 4. 需求分布

每个产品配置一个 FiniteDemand；联合概率是两者 PMF 的乘积。

| family | 配置 | 支持 |
| --- | --- | --- |
| deterministic | value | 固定非负整数需求 |
| uniform | low、high | 含两端的整数均匀分布，最多 512 个支撑点 |
| binomial | n、p | 二项分布，n≤256、p∈[0,1]；Bernoulli 用 n=1 |
| categorical | pmf: [[需求,概率], ...] | 最多 512 个不同非负整数支撑点；显式零权重保留在输入，实际 PMF 只包含正权重 |

概率必须有限、非负，质量总和距 1 不超过 `1e-12`。只为该范围内的浮点舍入误差做归一化，不把任意错误权重自动变成概率。categorical 的规范输入权重与 effective_pmf 分开保存，避免多次重建反复归一化导致哈希漂移。

Binomial 或联合概率若出现正概率下溢，明确拒绝，不悄悄丢掉尾部。无限支撑 Poisson、连续分布、自动尾部截断和抽样近似不在首版支持范围；用户显式提供的有限 categorical 就按该有限模型求解，不声称代表某个未记录的无限分布。

## 5. 有限期 DP

求解分两步：

1. 从配置的唯一初始状态出发，枚举**所有可行动作及正概率需求结果**，构建各期精确可达状态层及转移成本缓存。
2. 自终端层反向递推：

```text
V_T(x) = terminal_cost(x)
V_t(x) = min_{q in A_t(x)} E[g_t(x,q,D) + V_{t+1}(transition(x,q,D))]
```

有限性来自有限期数、有限订货容量和有限离散需求。库存满足 `x_i(t) <= initial_inventory_i + t*Q`；实际保存的是可达层，不是整个包围矩形，也不是仅最优路径上的状态。

V0 只有配置的初始状态；Vt 覆盖从该初始状态经任意可行策略可达的状态。若研究其他初始库存，可改变初始条件或用参数网格运行，不应把一个初始条件的表解释成全局库存网格。

每个非终端状态保存一个最小成本动作；动作按字典序遍历，对浮点计算值取严格最小，相等时保留字典序较小者。**numerical_tolerance 不用于接受更差动作**，只用于记录核验和复现差异比较。

计算使用 Python 浮点数与 math.fsum，完整枚举不等于精确有理数或符号证明。模型/策略数值只对所记录的离散有限模型成立；没有自动产生数学定理。

## 6. 显式资源配置

默认 SolverConfig：

| 字段 | 默认值 |
| --- | --- |
| numerical_tolerance | 1e-9 |
| max_horizon | 30 |
| max_states_per_period | 5,000 |
| max_total_states | 20,000 |
| max_actions_per_state | 1,000 |
| max_outcomes_per_action | 256 |
| max_transition_evaluations | 200,000 |

上限是独立求解配置，可显式修改并完整保存。超限抛出 SolverLimitExceeded，**不返回裁剪后的“最优解”**。单次 CLI 返回 2；批量引擎为该配置写失败事件，保留其他完成记录。内存随转移缓存增长，约为总可达状态×动作×需求支撑的数量级；首版不承诺大规模性能。

## 7. 最小可运行示例

配置：[two-product-minimal.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/examples/optimization/two-product-minimal.json)。

```python
import json
from pathlib import Path
from or_discovery.optimization.inventory import create_inventory
from or_discovery.optimization.dp import FiniteHorizonDP, SolverConfig

spec = json.loads(Path("examples/optimization/two-product-minimal.json").read_text())
model = create_inventory(spec)
solution = FiniteHorizonDP(SolverConfig()).solve(model)
print(solution.initial_value)                    # 2.95
print(solution.policy[0][model.initial_state])  # (1, 0)
```

该例 Q=1、T=2、初始库存 `(0,0)`，两产品需求都是 Bernoulli(0.5)，c=(0.1,0.1)、h=(1,1)、p=(4,2)、终端费用为零。手算末期值：

```text
V1(0,0) = 1.6
V1(1,0) = 1.1
V1(0,1) = 1.1
V0(0,0) = 1.6 + 0.5*1.6 + 0.5*1.1 = 2.95
```

实际实现先通过 21 项初始验收，再补齐概率重建与溢出边界；模型/DP 最终 23 项测试通过，还包含独立小规模递归枚举对照。最小运行产物：[model-smoke.json](C:/Users/Administrator/Documents/ChatGPT/吃饭了/validation/milestone-4-implementation/model-smoke.json)。

## 8. 哈希、范围及后续扩展

model_hash 是 canonical JSON 的 SHA-256，包含 model_id/version、数学假设、完整参数、需求输入及实际 PMF、变量描述。同一配置重建顺序不影响哈希，改变容量或分布会改变哈希；它不宣称识别所有数学等价模型。实际代码文件哈希另由 Experiment Engine 保存，不用模型描述哈希冒充代码版本。

可在现有 Protocol 下扩展非平稳需求、其他有限状态模型或独立求解器；实验重建需相应扩展受控模型工厂。积压/提前期/相关需求、连续状态、近似 DP、并行求解及 Conjecture Generator 均未提前实现。
