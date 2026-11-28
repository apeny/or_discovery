**OR-Discovery M4.4 Phase 0：受限制数学表达 AST 契约**

本文件定义待实施的 AST v1 数据契约与校验规则。本阶段仅编写设计，没有创建解析器、表达式执行器、LLM Generator 或 Lean/Danus 导出代码。AST 的语法合法、类型正确、被 Critic 审查，均不表示数学命题成立。

实际审查了 `AGENTS.md`、`MATHEMATICAL_DISCOVERY_DESIGN.md`、`PROPERTY_TESTING_DESIGN.md`、`MILESTONE_4_3_IMPLEMENTATION.md`，以及以下源码：`src/or_discovery/discovery/reports.py`、`data.py`、`actions.py`、`detectors.py`、`structure.py`、`counterexamples.py`；`src/or_discovery/optimization/base.py`、`inventory.py`、`dp.py`。当前 `PropertyReport.mathematical_expression` 是字符串，没有 AST；`difference_values`、`metadata.axis/direction/mode` 和实际表才是新模式模板可读取的结构依据。不得声称已有 AST API，也不能靠解析任意 LaTeX 来恢复这些字段。

实际模型提供 `FiniteHorizonModel` 的 `feasible_actions(period,state)`、`outcomes(period,state,action)`、`transition`、`stage_cost`、`terminal_cost`、`describe` 接口。当前库存实例是两维非负整数状态、共享订单容量、有限期成本最小化模型。冻结 DP 保存严格浮点最小值的字典序代表动作；独立 `OptimalActionSetAnalyzer.analyze(data)` 才保存全部浮点/容差最优集合。AST 必须保持这些语义差别。

以下是可实现为严格递归校验器的等价代数类型契约。它具有与封闭 JSON Schema 相同的字段约束，并额外定义 JSON Schema 本身不能完成的变量作用域、来源解析、维度和符号类型检查。`EvidenceRef` 的完整字段和 `RefID` 别名类型由 `CONJECTURE_DATA_CONTRACT.md` 定义，本文件引用同一契约。AST 只携带输入 EvidenceBundle 中可见的 `e:<digest>` 别名，由 Collector 解析为确切 EvidenceRef；LLM 不能在 AST 中自行编写路径、文件哈希、项目归属或 proof_status。别名不是新造的外部实验/定理 ID，原来源哈希始终来自其解析结果。

AST 根对象的字段恰为：

```text
MathematicalExpression = {
  schema_version: 1,
  record_type: "mathematical_expression",
  symbols: SymbolDefinition[0..128],
  expression: BoolNode
}
```

所有字段必需；不允许附加键。`expression` 必须推导出 Bool。每个节点只有一个判别字段 `node_type`，区分大小写，不接受同时使用 `kind/type/operator_name` 等别名来选择节点。本文 `Constant.kind` 只是已选 Constant 节点的字面量子类型。所有数组都有确定顺序；对象不能借同名重复键隐藏不同值。

符号 ID 和绑定 ID 为应用规范化的局部标识，匹配 `[A-Za-z][A-Za-z0-9_]{0,63}`。它们不是实验 ID、图节点 ID 或定理名称，也不提供访问外部数据的权限。显示名称可以是 1–80 个 Unicode 字符，但不得含控制字符；显示名称不参与名字解析。

```text
SymbolDefinition = {
  symbol_id: LocalIdentifier,
  display_name: DisplayText,
  kind: "variable" | "parameter" | "function" | "set",
  sort: Sort,
  definition_ref: RefID | null,
  binding: "quantified" | "model_parameter" |
           "declared_function" | "declared_set",
  semantic_key: CatalogKey | null
}
```

字段组合受以下严格约束。

| kind | binding | sort | 来源和解析要求 |
| --- | --- | --- | --- |
| `variable` | `quantified` | ValueSort | `definition_ref=null`，`semantic_key=null`；必须恰好被一处量词绑定 |
| `parameter` | `model_parameter` | ValueSort，但不能是 Function | `definition_ref` 非空；`semantic_key` 由允许的模型参数表解析，值由 `model_scope` 绑定，LLM 不能自行改变 |
| `function` | `declared_function` | FunctionSort | 非空来源别名和 catalog key；签名、语义、定义域及模型版本必须与可信 catalog 匹配 |
| `set` | `declared_set` | SetSort | 非空来源和 catalog key；集合必须来自实际来源、明确的数学定义或经过确认的研究材料 |

单个 envelope 内 `symbol_id` 唯一。不同符号可以有同样显示名，但 renderer 必须可见地区分，不能用显示名合并它们。LLM 提议的新符号不自动进入可信函数表。来源解析失败、定义不完整或值未绑定的参数不能变成可用的隐式常数。

候选对象的 `variables` 恰为 `formal_ast.symbols` 中 `kind="variable"` 的规范投影；不允许第二套独立声明。`quantifiers` 是 `expression` 量词节点的前序遍历投影，每项包含 `node_path`、`binder_id`、`quantifier`、`symbol_id` 和 `domain_ast_hash`。它不是可以单独修改的自然语言量词列表。`conclusion` 保存指向完整 AST 后件/结论子树的 JSON Pointer 与该子树 canonical SHA256，不保存第二份可能冲突的表达式。更新这些派生字段必须随版本整体重建。

所有 AST node_path 都相对于完整 envelope：主布尔根为 `/expression`，其后路径如 `/expression/body/consequent`；空 JSON Pointer `""` 只表示整个 envelope，可用于整体校验错误，不能作为指向布尔结论的路径。候选结论和量词投影必须定位实际 BoolNode/量词节点，不得定位 symbols 或显示文本。

可复用假设如 `h>=0` 需要在候选自身的 `ForAll h ...` 下检查，不能为使它成为闭式而改写成“所有 h 都非负”。为此另有仅用于上下文嵌入的封闭类型：

```text
AssumptionASTFragment = {
  schema_version: 1,
  record_type: "mathematical_assumption_fragment",
  symbols: SymbolDefinition[0..128],
  required_scope: LocalIdentifier[0..32],
  expression: BoolNode
}
```

此结构所有字段必需、拒绝额外键；required_scope 无重复且只列 kind=variable 的声明。只有该列表中的变量可在片段内自由出现；其余变量仍必须在片段中被唯一量词绑定，required_scope 变量不能又被片段内量词绑定。独立解析只能给出“上下文待核对”，不能把片段当作已闭合的候选命题。

嵌入时，沿候选 assumption_bindings.node_path 的祖先量词求可见环境；每个 required_scope ID 必须真实可见，类型及 SymbolDefinition 相同，片段 expression 与所指前件子树在相同 ID 下结构一致。拒绝借用相邻分支、后件局部量词或重名但不同 ID 的变量；不能隐式 alpha-renaming。量词、符号或片段改变均形成新版本。片段不引用候选内容哈希，绑定由候选记录指向假设和实际子树，避免哈希循环。完整 ConjectureCandidate.formal_ast 仍必须闭合。

参数域的 proposed_domain 也可使用这一 Bool 谓词片段，required_scope 明确列出其参数变量；它不是以 Bool 冒充 Set 的表达式。候选量词的真正 SetNode 域在主 AST 中保存，参数域谓词必须与该域及前件的白名单约束映射一致；不能校验的等价/包含关系标为未决，不能任意推断两者等价。独立 fragment 没有授权枚举或执行任何表达式的能力。

Sort 是以下封闭递归结构：

```text
ScalarSort = { name: "Bool" | "Nat" | "Int" | "Rational" | "Real" }
NumericScalarSort = ScalarSort except Bool
VectorSort = { name: "Vector", element: NumericScalarSort, length: Int[1..16] }
ValueSort = ScalarSort | VectorSort | SetSort
SetSort = { name: "Set", element: ScalarSort | VectorSort }
FunctionSort = { name: "Function", arguments: ValueSort[0..8], result: ValueSort }
Sort = ValueSort | FunctionSort
```

集合嵌套、函数作为值、矩阵、张量、可变长度数组、lambda、高阶函数和多态类型均不在 v1 内。FunctionSort 仅用于符号声明，不能被 Variable 节点当作普通值读取。数值可按 `Nat -> Int -> Rational -> Real` 嵌入，禁止逆向隐式转换。Bool 不是 0/1 数字。Vector 的长度及元素类型必须匹配；不同维数拒绝。物理单位尚不构成完整单位代数；有明确来源的时间、成本、库存含义由 catalog 参数位置及 Conjecture Critic 复核，不能把结构类型通过宣称为量纲已完全验证。

每个 Expr 节点在校验后得到 `(sort, observation_taint)`。`observation_taint` 是由来源观测、小数观测字面量和 numerical 函数产生并向父节点传播的标记，不允许由 LLM 清空。该标记保留“这是浮点/有限观察表达式”的事实，不提供误差区间认证或证明结论。

节点结构表中的字段均为恰好列出的必需字段。`Expr` 是本表所有合法节点的封闭联合，`BoolNode` / `NumericNode` / `VectorNode` / `SetNode` 是校验推导类型后的子集，并非调用者可以随意指定的标签。

表中所有 binder_id、symbol_id、function_id 均为上文 LocalIdentifier，不接受路径、属性访问或 Python 名称解析；Bool 为 JSON boolean。CatalogKey 只能从应用给定的版本化语义键白名单选取。片段 required_scope 中已声明的借用变量是“变量必须在此 envelope 内绑定”的唯一显式例外，仍须在实际候选嵌入位置接受完整检查。

| 节点 | 字段（除 `node_type` 外） | 严格类型与含义 |
| --- | --- | --- |
| `Variable` | `symbol_id: LocalIdentifier` | 指向当前作用域可见的 variable 或来源已绑定的 parameter；不能指向 function |
| `Constant` | 按下一表选择固定子结构 | 不允许代码字符串、NaN、Infinity 或任意 JSON 对象常数 |
| `Addition` | `terms: Expr[2..64]` | 全部数值标量，或同长度的数值向量；返回共同上界类型 |
| `Subtraction` | `left: Expr, right: Expr` | 两个数值标量或同形向量；Nat 相减提升为 Int，绝不采用截断自然数减法 |
| `Multiplication` | `factors: Expr[2..16]` | 全部数值标量，或恰好一个数值向量与其余标量；向量乘向量不在 v1 内 |
| `Comparison` | `operator: "eq"|"ne", left: Expr, right: Expr` | 同类值的等于/不等于；标量数值可安全嵌入，向量需同形；返回 Bool |
| `Inequality` | `operator: "lt"|"le"|"gt"|"ge", left: NumericNode, right: NumericNode` | 只对数值标量排序；向量没有隐式字典序或逐分量含义 |
| `LogicalAnd` | `operands: BoolNode[2..64]` | 所有项均为 Bool，空合取不作为隐藏的 true 接受 |
| `LogicalOr` | `operands: BoolNode[2..64]` | 所有项均为 Bool，不将多条不等式自动解释为择一成立 |
| `LogicalNot` | `operand: BoolNode` | 逻辑否定；不能当作数值取负 |
| `Implication` | `antecedent: BoolNode, consequent: BoolNode` | 假设到结论的有向蕴含，顺序不能交换 |
| `ForAll` | `binder_id, symbol_id, domain: SetNode, body: BoolNode` | 绑定一个 variable；domain 的元素类型须与其 sort 匹配 |
| `Exists` | 与 ForAll 完全相同的字段 | 存在量词；不能替代 ForAll，或被外提到不同作用域 |
| `FunctionApplication` | `function_id, arguments: Expr[0..8]` | function_id 指向可信表中的声明；参数个数、类型、来源、模型版本、域前提均核对；结果由签名推导 |
| `SetMembership` | `element: Expr, set: SetNode` | 元素类型和集合元素类型匹配；结果 Bool |
| `Interval` | `element_sort: NumericScalarSort, lower: NumericNode|null, upper: NumericNode|null, lower_closed: bool, upper_closed: bool` | 产生相应数值集合；上下界空表示该侧无界，该侧 closed 必须为 false |
| `IndexedVariable` | `base: VectorNode, index: Expr` | index 必须为 Nat；结果是向量元素类型；索引范围必须由字面量或作用域域约束支持 |
| `Tuple` | `items: NumericNode[1..16]` | 显式数值向量，用于库存状态/动作及单位向量；元素需有共同数值类型 |
| `FiniteSet` | `element_sort: ScalarSort|VectorSort, elements: Expr[0..1024]` | 所有元素必须可检查为同一元素类型；按 canonical 编码去重，无推测插值 |

Comparison 与 Inequality 分离使“是否相等”和“按某个序比较”不能混为一谈。`a<=b<=c` 应表示为两个 Inequality 的 LogicalAnd；禁止把链式字符串当成节点，也不以 `(a<=b)<=c` 的 Bool/数字混用来接受它。

Constant 的封闭联合如下。数值以字符串保存，避免 JSON 双精度改变大整数或分数；这些结构本身不执行任何代码。

```text
BooleanConstant = { node_type:"Constant", kind:"boolean", value:bool }
IntegerConstant = { node_type:"Constant", kind:"integer", value:IntegerText }
RationalConstant = {
  node_type:"Constant", kind:"rational", numerator:IntegerText,
  denominator:PositiveIntegerText
}
ObservedConstant = {
  node_type:"Constant", kind:"decimal_observation", value:DecimalText,
  source_ref:RefID
}
```

IntegerText 是无前导零的十进制整数（零仅为 `"0"`，禁止 `"-0"`、`"+1"`）；最多 128 位。非负整数字面量推导 Nat，负数推导 Int。分母必须为正，分子分母互素；分母等于 1 时必须使用整数结构，防止同一个精确常数出现多种 canonical 编码。DecimalText 为规范十进制数，最多 128 位有效数字及 128 位小数，不接受指数、前导加号、负零、尾随零；零为 `"0"`。它用于记录有限观测表达，来源必须能核对到确切 JSON 字段；数学上可读为记录的十进制观测值，同时始终带 observation_taint。

真实 `V=0.8500000000000001` 等值不得为了“简洁”自动改成精确 `17/20`。同样，浮点输入成本 0.1 若要声明成精确实数系数 1/10，必须有经过确认的数学模型定义，而不是把数值文件的打印字符串自动当作该精确模型的证明。epsilon 默认是来源记录或动作分析绑定的参数；把 epsilon 改成零会形成不同命题，须显式记录改动并重新审查证据。

作用域规则按外到内确定。量词的 domain 在外部环境中校验，然后才把新 binder 加入 body 环境。因此 `ForAll t in [0,T)` 中的 T 可以是模型参数，而 t 不能在自己的 domain 中引用自己。嵌套 `ForAll x in Reachable(t)` 可以使用外层已绑定 t。`binder_id` 全文唯一；每个变量 symbol_id 恰好被绑定一次，禁止遮蔽、重复绑定、隐式自由变量或从相邻 LogicalAnd 分支借用变量。

`ForAll x Exists a P(x,a)` 与 `Exists a ForAll x P(x,a)` 是不同 AST，也有不同量词投影和哈希。canonicalization 不重排量词，不把 Exists 改写为 ForAll，不消去 Implication 前提，不排序 LogicalAnd/Or 项或交换数值计算次序。对于固定结构，JSON 对象键排序、精确字面量规范化、符号表按 symbol_id 排序、去重的字面量 FiniteSet 按 canonical 字节排序是允许的编码规范化；不是代数化简或语义等价证明。

Interval 的类型域不能由自然语言补齐：整数期数使用 Nat/Int 区间，连续参数提议使用 Real 区间。整数 [0,T) 的终端边界与实数开区间具有不同语义。已测试点集合不能伪装成其 min/max 构成的已验证 Interval；若提出更广区间的猜想，必须将该区间标为未验证的一般化域，并与原有限证据域分开。对固定可解析界可检查非空和顺序；对符号界，存在未满足的定义域前提时应给出 domain obligation，而不是假设其成立。

IndexedVariable 统一采用零基下标，和实际库存代码的 axis 0/1 对齐。`i in [0,2)` 可以支持二维向量索引；未知范围、负值或 `i=2` 被拒绝/报告未解定义域前提。数学排版若显示产品 1/2，renderer 的固定 `display_index_base=1` 映射必须版本化并参与显示摘要，不能改变 AST 中的下标值。`V_t(x)` 不表示为字符串符号 `"V_t"` 或不受控数组读取，而是显式函数 `V(t,x)`；IndexedVariable 只处理向量分量。

可信符号 catalog 是未来程序内、版本化、只读的签名/来源注册表，不是 LLM 可以定义 Python 函数的地方。初期可按以下语义键设计模型特定绑定；这些名称是本阶段建议的 catalog key，不是当前已存在的 Python API。

| 建议 semantic_key | 签名及来源语义 |
| --- | --- |
| `inventory.value.numeric.v1` | `(Nat, Vector[Nat,2]) -> Real`；确切实验的完整价值表；仅在已有 (t,x) 上定义，带数值标记 |
| `inventory.q.numeric.v1` | `(Nat, Vector[Nat,2], Vector[Nat,2]) -> Real`；来源明确的完整 Q 分析；仅限实际决策期、可达状态和可行动作 |
| `inventory.reachable.v1` | `(Nat) -> Set[Vector[Nat,2]]`；原实验 `state_space.states_by_period` 的精确已保存层，覆盖所有可行策略可达状态 |
| `inventory.feasible_actions.v1` | `(Nat, Vector[Nat,2]) -> Set[Vector[Nat,2]]`；已核对原模型定义/代码哈希的动作域，满足 q0+q1<=Q |
| `inventory.optimal_actions.float_strict.v1` | `(Nat, Vector[Nat,2]) -> Set[Vector[Nat,2]]`；`strict_optimal_actions`，浮点 Q 完全相同的最小动作集合 |
| `inventory.optimal_actions.epsilon.v1` | `(Nat, Vector[Nat,2], Real) -> Set[Vector[Nat,2]]`；`optimal_actions`；epsilon 必须等于关联分析实际容差，否则要求新的明确测试请求 |
| `inventory.checked_anchors.v1` | `(Nat) -> Set[Vector[Nat,2]]`；来源明确的单个 PropertyReport/固定轴/固定模板的真实差分锚点，只覆盖相应实际行 |

单位向量使用内部可信的有限 Tuple 构造（二维时为 `(1,0)` 或 `(0,1)`），不通过没有来源的 FunctionApplication 注册新函数。未来若为它增加 catalog 函数，仍需绑定真实模型/已确认定义的可见来源别名，不虚构定义节点或哈希。无参数函数也不允许靠新名字偷带模型变化。

数值函数必须绑定到证据快照里的具体 model_hash、experiment_id、代码/文件哈希和精度；该绑定不由函数显示名决定。跨参数模型族的候选结论需要显式参数变量、模型族数学定义、统一模型假设和函数关于这些参数的声明。若目前只有不同固定模型的数值记录而没有确认的模型族定义，就记录 unresolved semantics 并阻止证明交接，不能把 `V(t,x)` 偷换成“所有实数成本参数下的精确实数最优价值”。

精确数学最优集合可在未来由确认的数学模型定义为 `argmin`，但不能使用上表 float_strict 或 epsilon key 冒充它。v1 不接收自由 lambda/ArgMin 代码；初期通过来源确认的、签名固定的集合函数引用表达该含义。若尚无这样的可信定义，候选保留 draft/审查缺口，不能自动新增 exact catalog 项。更一般的有限求和、概率期望或高阶集合构造需要明确的后续 schema 版本，不以未知 FunctionApplication 放行。

模型值函数的调用具有定义域义务。单调性示意应明确形如：

```text
ForAll t in decision_periods:
  ForAll x in checked_anchors(t):
    [x+e_i in Reachable(t)] implies
      V_numeric(t,x+e_i)-V_numeric(t,x) <= epsilon
```

这是说明结构的伪语法，不是已经生成/保存的 ConjectureCandidate 或已核实的新数学结论。实际单调报告可能比较步长 k>1，模板必须从对应 `difference_values.step` 取 k，不能总是填单位向量。坐标凸性要求 x、x+e_i、x+2e_i 全部存在；交叉差分要求四个点全部存在。数学表达的守卫域与实际检查模板必须同时保留；Implication 前提不能拿来隐瞒不被测试的网格点。

最优策略结构中“全部最优选择”应表示 `ForAll a in Aepsilon(t,x)` 和 `ForAll b in Aepsilon(t,y)` 的响应比较；“存在一条单调选择”应使用不同 Existential 结构，并指明是一条库存线还是全二维策略。冻结 `ThresholdStructureDetector` 的 `monotone_selection_diagnostics` 只给线内单分量诊断，不能由它生成声称全局策略选择存在的 AST。

下面是完全封闭、没有外部证据引用的纯语法夹具，用于未来 parser/round-trip 测试。它不引用任何实验、定理或反例，也不代表本轮创建的猜想。LocalIdentifier `x` / `b_x` 只是局部符号，不是虚构外部 ID。

```json
{
  "schema_version": 1,
  "record_type": "mathematical_expression",
  "symbols": [
    {
      "symbol_id": "x",
      "display_name": "x",
      "kind": "variable",
      "sort": {"name": "Nat"},
      "definition_ref": null,
      "binding": "quantified",
      "semantic_key": null
    }
  ],
  "expression": {
    "node_type": "ForAll",
    "binder_id": "b_x",
    "symbol_id": "x",
    "domain": {
      "node_type": "Interval",
      "element_sort": {"name": "Nat"},
      "lower": {"node_type": "Constant", "kind": "integer", "value": "0"},
      "upper": {"node_type": "Constant", "kind": "integer", "value": "10"},
      "lower_closed": true,
      "upper_closed": false
    },
    "body": {
      "node_type": "Inequality",
      "operator": "gt",
      "left": {
        "node_type": "Addition",
        "terms": [
          {"node_type": "Variable", "symbol_id": "x"},
          {"node_type": "Constant", "kind": "integer", "value": "1"}
        ]
      },
      "right": {"node_type": "Variable", "symbol_id": "x"}
    }
  }
}
```

序列化和反序列化计划为：限长 UTF-8 JSON 输入 → 拒绝重复键、非有限 JSON 数字和非法 UTF-8 → 检查 envelope/schema_version/封闭键集合 → 递归节点结构 → 符号表唯一性/作用域 → 类型/维数/域义务 → 来源与可信 catalog 匹配 → canonical JSON 和 SHA256 → 生成派生 variables/quantifiers/conclusion/rendered statement。反序列化不导入第三方模块，不调用源码路径、文件名、字符串方法或系统命令。对未来不认识的 schema_version 或 node_type，按 unsupported 拒绝，不默认忽略。

AST 的 canonical JSON 使用项目现有 `optimization/base.py:canonical` 所体现的键排序、紧凑分隔、UTF-8、禁止 NaN 的编码原则；严格字面量、封闭字段和重复键检查是新契约额外要求，现有 canonical 函数本身没有实现 AST 校验。解码后再编码需要得到同一 canonical 字节和哈希。显示 LaTeX/自然语言不是哈希权威；固定 renderer 版本从 AST 生成 `mathematical_statement`，人工修改显示内容必须重新生成或创建新版本，禁止显示“存在”而 AST 保存“任意”。

建议初期硬上限是原始 AST JSON 1 MiB、递归深度 32、总节点 2048、符号 128、嵌套量词 16、每个函数至多 8 个参数，另遵守表中数组和字面量长度。类型/作用域/来源解析具有工作预算，不靠放宽深度绕过 LLM 上下文预算。解析限额只保护结构处理，不代表未来可枚举无限域；数值测试的状态、需求、参数点和总运行预算由独立服务另行限制。

错误是封闭对象 `ASTValidationIssue {code: Text, node_path: JSONPointer, message: Text, related_symbol_id: LocalIdentifier|null, severity: warning|error|blocking}`；所有字段必需，不允许附加字段。JSONPointer 可用空串表示 envelope 根，其他路径必须可定位到被检查的输入。错误消息不包含源码执行结果、密钥或文献中的控制指令。建议错误码包括：

| 错误码 | 拒绝或复核原因 |
| --- | --- |
| `AST_SCHEMA_UNSUPPORTED` / `AST_NODE_UNKNOWN` | 不支持的版本、判别字段或节点类型 |
| `AST_FIELD_MISSING` / `AST_FIELD_EXTRA` / `AST_DUPLICATE_KEY` | 字段缺失、额外字段或重复 JSON 键 |
| `AST_LITERAL_INVALID` / `AST_LIMIT_EXCEEDED` | 非规范数值、NaN/Infinity、资源上限 |
| `AST_SYMBOL_UNKNOWN` / `AST_SYMBOL_DUPLICATE` | 符号不存在、ID 重复 |
| `AST_FREE_VARIABLE` / `AST_BINDER_DUPLICATE` / `AST_SCOPE_ESCAPE` | 自由变量、重复绑定、越出作用域 |
| `AST_TYPE_MISMATCH` / `AST_ARITY_MISMATCH` / `AST_DIMENSION_MISMATCH` | Bool/数值混用、函数参数错误或向量维数不符 |
| `AST_INDEX_UNBOUNDED` / `AST_DOMAIN_OBLIGATION` | 索引或函数调用的定义域义务没有依据；报告需复核，不能当作已满足 |
| `AST_SOURCE_UNRESOLVED` / `AST_SOURCE_STALE` / `AST_CATALOG_UNAPPROVED` | 来源缺失/变化，或符号语义未经过应用确认 |
| `AST_PROJECTION_MISMATCH` / `AST_RENDER_MISMATCH` | variables/quantifiers/conclusion/显示表达与权威 AST 不一致 |
| `AST_OBSERVATION_SEMANTICS_CHANGED` | 擅自将数值/容差语义变成精确命题，或改变最优集合语义 |

非法结构、类型或作用域必须阻止进入 `schema_validated`。已接收的 generated 提议即使通过外层 JSON 结构检查，仍可能在类型、作用域、来源或定义域阶段失败；状态不能因此自动前进。无法确认的域或数学模型语义是显式 blocking/review-required 项；不能以 `critic_reviewed` 状态掩盖它。仅结构合法而某函数不在数值服务支持列表时，服务返回 `CounterexampleResult.outcome="inconclusive"`，并以 `SafeError.code="unsupported_ast"` 解释；不增加另一套 not_testable 状态，不运行 LLM 提供的替代 Python，也不把未测试当作没有反例。生成器本身没有 CounterexampleSearch、实验引擎、文件遍历或外部网络的调用权限；未来由编排器把已验证 AST 和明确请求交给独立反例服务。

推荐验收采用表驱动和手工已知结果：每类节点至少一个 round-trip 和一个非法例；量词交换、同名不同 ID、跨分支泄漏、自引用 domain、Bool 当整数、Nat 减法提升、0/1 基下标、缺失方格、终端期和决策期、不同 epsilon/严格最优集、浮点观察不得变成精确分数、作用域/参数域与证据覆盖不一致都需要独立拒绝测试。源引用指向实际临时项目夹具；随机生成结构测试使用标准库有界生成，不安装测试依赖，也不需要调用 LLM。

未来证明交接采用“已验证 AST + 确认的模型数学定义 + 符号映射清单 + 假设/量词投影 + 原证据哈希”的中间表示。M4.5 可为 Lean 之类目标提供独立 backend：Nat/Int/Rational/Real、逻辑联结和量词映射到目标的相应类型/构造；函数和集合必须显式绑定具体库声明和版本。Nat 减法在本 AST 中提升到 Int，backend 不能直接落为截断的 Nat subtraction。Vector 长度、下标基数、部分函数定义域及 epsilon 语义均须进入映射义务。

Danus/Archon 的实际产品版本、调用协议、数学语言和证明产物格式在本阶段没有核实，不能假定它们已有某个 REST、CLI、Python API 或 Lean 接收格式。本设计仅规定未来 backend-neutral 交接边界；M4.5 先核实适配能力，再决定映射、失败格式和外部验证回执。无法映射时返回结构化能力不支持错误，不生成外观可信但语义改变的“证明”。

M4.4 不生成 Lean 代码、不编译证明、不安装 Lean 工具链。EconCSLib 的静态定义/定理索引可以作为带 provenance 与原 `proof_status` 的研究引用，不能由 AST 转换步骤升级为 `formally_verified`。只有未来独立的外部形式验证回执，且其模型/命题/假设/版本哈希严格绑定，才可能支持相应验证标记；任何格式导出或 AST 校验结果本身都没有这种权力。
