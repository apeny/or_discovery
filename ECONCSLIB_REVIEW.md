# EconCSLib 静态审查报告

审查日期：2026-11-26（Asia/Shanghai）。对象仅为 **gametheoryinlean/EconCSLib**，不是 README 中提及的另一个同名项目。

结论：这是基于 Mathlib 的 **Lean 4 计算经济学形式化库与知识库**。适合作为 OR-Discovery 的数学定义、定理陈述、证明源码和研究目标的参考资源，当前应通过 LeanAdapter 只读接入。它不是可直接由 Python 调用的数值优化求解器。

## 审查对象、证据和范围

| 项目 | 已核实值 |
| --- | --- |
| 仓库 | [gametheoryinlean/EconCSLib](https://github.com/gametheoryinlean/EconCSLib) |
| 固定提交 | `7cf3a05abbad108bdda61e018444aa58995e47cc` |
| GitHub 提交时间 | 2026-11-15 11:36:11 UTC |
| 源码版本标签 | `CITATION.cff` 声明 `0.1.0`；是否存在对应发布标签：unknown |
| 本地快照 | `third_party/reference/EconCSLib/7cf3a05abbad108bdda61e018444aa58995e47cc/` |
| 源码归档 SHA-256 | `40b1d4c8d4ce12087302bddb3666ff11dfb355585f1f275749e659dc305d06fd` |
| 文件数 | 848 个源码/文档/配置文件，其中 220 个 `.lean` 文件、605 个 Markdown 文件、6 个辅助 Python 文件 |
| Lean 工具链 | `leanprover/lean4:v4.30.0` |
| 根许可证 | Apache-2.0；已读取 LICENSE 和 NOTICE，不依赖仓库徽章判断 |
| 本地构建及内核验证 | unknown：没有安装 Lean，没有运行 Lake 或仓库脚本 |

下载来源和归档校验信息保存在快照旁的 `7cf3a05abbad108bdda61e018444aa58995e47cc-download.json`。ZIP 已检查路径逃逸和符号链接，未覆盖既有项目。第三方代码只作为资料读取。

本次读取 README、根导入文件、许可证、NOTICE、CITATION、Lake 配置和锁文件、设计说明及 CI 配置；系统扫描本地 Lean 文件，并重点阅读博弈模型、Nash、Arrow、匹配、机制设计、LP、在线算法、成本单子及公平分配等代表源码。没有逐条人工核验全部证明。后文的“定理”指源码中的定理声明，不表示本机已经由 Lean 内核验证。

核心定位依据：[固定版本 README](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/README.md)、[设计指南](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/docs/design.md)、[根导入文件](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/EconCSLib.lean)。

## 1. 项目解决什么问题

项目把计算经济学中的模型、数学假设、定义和证明组织成可复用的 Lean 接口，而不是逐篇堆放彼此独立的论文代码。它用类型系统表达参与者、策略、效用、偏好和分配等对象，通过定理与证明源码建立这些对象之间的关系。

它同时维护两种知识表面：Lean 源码/API，以及交叉链接的 knowledge blueprint。后者既记录已经形式化的内容，也记录尚待实现的数学目标。它有助于研究者定位知识缺口，但不能把 blueprint 中每个节点都当成已经证明的结论。

这适合 OR-Discovery 的理论检索、假设对照、证明路线参考和猜想来源追踪。它当前不提供面向库存、供应链实例的通用 Python 优化算法 API，也不能因为存在 LP 定理就当成一个 LP/MILP 求解器。

## 2. 理论覆盖与目录结构

下表是快照中的实际模块组织。覆盖一个方向，表示存在相关模型或声明；不表示该领域的重要定理都已完成。

| 目录 | 内容与可复用对象 |
| --- | --- |
| `Foundation/` | 玩家、偏好、策略组合兼容层、argmax、有序群工具；效用、彩票、仿射变换、vNM 公理；成本记录 `CostM` |
| `Math/` | 单纯形，Fourier–Motzkin、Farkas、Perron–Frobenius，LP 强对偶/强互补，Scarf、Brouwer、KKM，不同形式的 minimax |
| `Algorithm/Online.lean` | 确定性在线状态机、停止型/流式驱动、最大化和最小化竞争性定义 |
| `GameTheory/StrategicGame/` | 正规式博弈、最优响应、优势策略、纯/混合 Nash、势博弈、ESS、IESDS、相关均衡；零和矩阵博弈及学习过程 |
| `GameTheory/ExtensiveGame/` | Arena/状态空间、策略、历史、子博弈、行为策略；有限博弈树、逆向归纳、SPE、正常形转换、不完全信息和随机树 |
| `GameTheory/CoalitionalGame/` | 可转移效用合作博弈、核、边际贡献、Shapley 值定义与公理谓词 |
| `SocialChoice/Voting/` | 社会福利函数、投票规则、Arrow、决定性联盟和 Gibbard–Satterthwaite |
| `SocialChoice/FairDivision/` | 公平与福利；不可分资源的 EF/EF1/EFX/MMS 等定义与相关结果，round-robin、envy-cycle；可分资源、切分/选择、Dubins–Spanier 与存在性材料 |
| `MarketDesign/Matching/` | 匹配市场、Gale–Shapley、最优匹配、Rural Hospitals、格结构 |
| `MechanismDesign/Auction/` | 转移支付、单参数/多参数机制、Bayesian 模型、VCG、Myerson、Vickrey、保留价、一价拍卖和单物品机制等 |
| `Examples/` | 28 个示例模块，另有聚合入口；按需导入，不属于根稳定入口 |
| `OpenProblem/` | 64 个实验模块，另有聚合入口；包含问题接口和允许的类型化占位材料，按需导入 |
| `docs/knowledge/` | blueprint 节点、主题、文献来源、`uses` 关系、Lean 模块/声明映射与状态 |
| `scripts/`、`tests/` | 文档构建、知识引用和占位符检查等辅助 Python 工具；不是 Python 运筹算法包 |

`EconCSLib/` 内有 219 个 Lean 文件，合计 62,541 行；另一个 Lean 文件是根聚合入口。当前静态导入闭包包含根文件及 119 个本地模块，共 120 个文件。物理目录中的其他文件不一定由根入口导出。

## 3. 语言、工具链和依赖

核心语言是 Lean 4；构建工具是 Lake。工具链由 [lean-toolchain](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/lean-toolchain) 固定为 v4.30.0。根 [lakefile.toml](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/lakefile.toml) 声明 `EconCSLib` 库和 Mathlib v4.30.0。

[lake-manifest.json](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/lake-manifest.json) 固定 Mathlib 到 `c5ea00351c28e24afc9f0f84379aa41082b1188f`，另有 8 个继承依赖：plausible、LeanSearchClient、importGraph、proofwidgets、aesop、Qq、batteries、Cli。Registry 记录了这 9 项的提交号；没有下载或安装它们，也没有核实各依赖的许可证，不能把根许可证自动扩展到依赖。

`docbuild/lakefile.toml` 另引入文档生成器 `gametheoryinlean/docgen` 的 `external-linking-v4.30.0` 分支和本地 EconCSLib。它属于文档构建，不是核心 Python 运行依赖。

CI 配置声明了 Lean 构建、示例构建、占位符检查，以及 OpenProblem 的独立构建工作流。本次只读取这些配置，没有运行其中的安装、构建、发布或检查脚本，也未据此声称该提交的远程 CI 已成功。

## 4. 定义、定理、算法和可复用模块

以下条目均在固定源码中定位；使用时还必须读取完整类型、局部变量和导入上下文。

| 对象 | 源码位置 | 内容与限制 |
| --- | --- | --- |
| `StrategicGame`、`Profile`、`deviate` | `GameTheory/StrategicGame/Basic.lean` | 玩家依赖的策略空间及收益函数；有限性、序等假设在使用处加入 |
| `IsNashEquilibrium`、`IsNashEquilibrium.of_dominant` | `GameTheory/StrategicGame/NashEquilibrium.lean:28,35` | 纯策略 Nash 是每位玩家均为最优响应；弱优势策略组合推出 Nash |
| `StrategicGame.exists_mixed_nash_equilibrium_finite` | `GameTheory/StrategicGame/Nash.lean:291` | 有限玩家和有限非空策略集、实值收益下的混合均衡存在性；源码经单纯形上的连续映射与不动点证明，不提供 Python 数值解 |
| `isNashEq`、`isNashEq_iff` | `GameTheory/StrategicGame/Checker.lean:25,30` | 有限模型中的 Boolean 检查与数学谓词关联；检查给定策略组合不等于求出均衡 |
| `GameTree.value` 及相关结果 | `GameTheory/ExtensiveGame/BackwardInduction.lean` | 有限博弈树的递归价值与逆向归纳基础；与 Arena 层的无限模型区别明确 |
| `CoalitionalGame.shapleyValue` | `GameTheory/CoalitionalGame/ShapleyValue.lean:54` | `noncomputable def` 的 Shapley 公式；该文件主要给出定义和四项公理谓词，没有在此文件证明其完整公理化唯一性 |
| `SocialChoice.Voting.arrow_impossibility` | `SocialChoice/Voting/Arrow.lean:67` | 有限备选和选民、非空选民、至少三个备选、unanimity 与 IIA 等条件下的独裁结论；不能删除这些条件来引用 |
| `galeShapley_isStable` | `MarketDesign/Matching/GaleShapley.lean:1072` | 延迟接受输出的稳定性。`daStep`、`daRun`、`finalState`、`gs` 使用非可计算定义；文件明确说明当前 `finalState` 不可直接 `#eval` |
| `MultipleParameterMechanism.VCGMechanism_isDSIC` | `MechanismDesign/Auction/VCG.lean:280` | 有限参与者/分配空间、非空分配空间等上下文下的准线性 DSIC 陈述；命名参数是类型陈述的一部分 |
| `isImplementable_iff_isMonotone` | `MechanismDesign/Auction/Myerson.lean:235` | 单参数分配规则的可实施性与单调性关联；不是一句没有模型条件的“任意拍卖收益最优”结论 |
| `roundRobinAllocation_isEF1` | `SocialChoice/FairDivision/Indivisible/RoundRobin.lean:743` | 加性实例、非负权重等条件下的 EF1 正确性；包含分配规则、递归实现与可行性材料 |
| `EconCSLib.LinearProgramming.lp_strong_duality` | `Math/LinearProgramming/StrongDuality.lean:154` | 原问题可行且目标有下界时的对偶证书陈述；底层为有序域和有限行集，不是一个浮点 LP 优化接口 |
| `Brouwer` | `Math/FixedPoint/Brouwer.lean:780` | 标准单纯形上连续自映射的不动点存在性；其他域、维数或可计算性不能凭名称外推 |
| `VNM.axioms_independent` | `Foundation/Utility/VNMAxioms.lean:417` | 在三个结果的有理彩票模型中构造 vNM 四公理的独立性见证；不等同于完整效用表示定理 |
| `Online.OnlineAlgorithm.run/runAll` | `Algorithm/Online.lean` | 在线状态机的停止型/流式执行语义和竞争性谓词，属于 Lean 算法建模 |
| `CostM C A` | `Foundation/CostM.lean` | 用成本单子分离返回值与资源计数。源码明确说成本注释由作者约定，不自动证明 tick 对应真实机器工作量 |

重要陈述依据：[Nash](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/EconCSLib/GameTheory/StrategicGame/Nash.lean#L291)、[Arrow](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/EconCSLib/SocialChoice/Voting/Arrow.lean#L67)、[Gale–Shapley 的非可计算说明](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/EconCSLib/MarketDesign/Matching/GaleShapley.lean#L1050)、[LP 强对偶](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/EconCSLib/Math/LinearProgramming/StrongDuality.lean#L149)。

## 5. 能否被其他项目直接调用

其他 Lean 项目可以在兼容工具链和 Lake/Mathlib 依赖配置下，固定该仓库提交，然后使用 README 明确给出的 `import EconCSLib`，或针对模块进行导入。这是定义、类型、证明和 Lean 可计算内容层面的复用。

Python 项目不能把它当作普通 Python 包导入，也不能直接把 `noncomputable def` 当成求解函数。部分有限模型存在可计算定义、检查器或可执行示例，但其可运行性需要分别核查并实际构建；本次没有做这一步。FFI、提取可计算算法、RPC 证明服务或 Python 重实现，都属于额外工程，当前没有实现或验证。

因此，OR-Discovery 现在接入它的能力是 `definition-retrieval`、`theorem-retrieval`、`proof-source-reading` 和知识表面定位，Adapter 的 `can_execute`、`can_verify` 均为 false。

## 6. 能否提取数学知识供 LLM 检索

可以。本次已经实现并导出稳定入口的静态知识索引，而不是只给出建议。索引记录资源名、声明种类、词法命名空间、陈述、证明源码片段、import 和局部配置、文件/行号、源码 SHA-256、固定提交、许可证和 GitHub 定位链接。

| 静态扫描统计 | 数量 |
| --- | --- |
| 稳定入口声明 | 2,175 |
| 其中 theorem / lemma | 890 / 373 |
| 其中 def / abbrev | 719 / 79 |
| 其他结构、类、归纳类型、实例 | 114 |
| 全部本地 Lean 文件的词法声明 | 4,209 |
| 按表面划分 | stable 2,175；example 352；experimental 1,552；unexported 130 |
| 全树中含占位词的声明 | 42，标记 `contains-placeholder` |

这些是词法扫描结果，包含私有声明和辅助声明，不是经过 Lean elaborator 统计的公开 API 数量。稳定索引没有扫描到未屏蔽的 `sorry`/`admit`，但其 2,175 条记录全部标注 `not-checked`。没有以“源码中无占位符”代替内核验证，也没有检查 Mathlib 的传递逻辑依赖。

默认索引沿根导入闭包读取稳定材料。`--include-experimental` 才加入其他源码，并区分 example、experimental、unexported。Blueprint 里的目标和 OpenProblem 的 `answer(sorry)` 不进入默认稳定知识集；即使实验声明没有占位符，也不自动晋升为已经验证的定理。

已生成：`validation/library-hub/econcslib-index.json`、`econcslib-retrieval.json` 和 `source-audit.json`。每段正文最多 12,000 字符，超长内容标记 truncated；签名最多 4,000 字符，完整源文件仍可只读查看。检索为离线关键词匹配，没有付费 API 或向量模型依赖。

当前解析器能处理嵌套注释、普通字符串、常见属性、命名空间和单条声明局部上下文；命名参数中的 `:=` 不会截断签名。它仍不是完整 Lean AST，不能解析全部记号、解析器扩展、类型类推断或隐式参数。用于数学推理前应回读完整源码和假设。更强的语义索引需要后续经确认的 Lean/elaborator 集成。

## 7. 与 OR-Discovery 的配合方式

当前实际链路为：Registry 按 game-theory 等领域筛选 → LeanAdapter 检索匹配定义/陈述 → 输出带提交、位置和验证状态的证据片段。资源索引能供后续 LLM 上下文构建使用。

建议研究链路保留三个层次：文献中的自然语言论断、Lean 源码中的精确陈述、在具体数据上进行的数值实验。LLM 可以对照假设、发现结构相似性、提出猜想和给出候选证明路线；数值试验仍由独立且经审查的算法库执行，不能由本 LeanAdapter 替代。

Blueprint 的 `uses`、Lean module/declarations、文献来源和 status 字段可作为未来依赖图的基础。上游维护者写入的 accepted/formalized 状态、本地静态审查状态与本机内核验证状态应分别保存。

本次没有自动将检索内容注入现有 ResearchRecord，也没有改动 CSV 研究流程的数据模型。后续可以在研究记录中增加资源提交、知识条目 ID、引用位置和验证级别，使每次猜想都有可追溯依据。现有研究工作流已经实际重跑并成功保存记录。

## 8. 许可证允许怎样的复用

已经核实该快照根 [LICENSE](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/LICENSE) 为 Apache License 2.0，并读取 [NOTICE](https://github.com/gametheoryinlean/EconCSLib/blob/7cf3a05abbad108bdda61e018444aa58995e47cc/NOTICE)。Registry 因此记录 `license=Apache-2.0`、`license_verified=true`、`reuse_permission=conditional`，不是无条件许可。

按许可证条款，可以复制、修改、生成衍生作品和分发，也可用于商业项目；再分发时需要附许可证、保留适用的版权/归属信息、对修改文件作显著说明，并保留适用 NOTICE 归属内容。许可证还包含范围有限的专利授权及终止条件，不授予一般商标使用权，并有免责条款。依据：[Apache 官方许可文本第 2–4、6–8 条](https://www.apache.org/licenses/LICENSE-2.0.html)。

NOTICE 特别说明 `Foundation/CostM.lean` 改编自 `leanprover/cslib` 的 `TimeM`，保留原作者和上游提交 `c7944a9fb44c3298f1a960a5e574ab23a6ab8ed5`。源码快照保留了这些文件头和归属。导出索引旁另保存 `validation/library-hub/notices/EconCSLib/LICENSE` 与 `NOTICE`，方便连同片段再分发时保留许可材料。

根许可证不等于对其引用教材全文、论文全文或每项依赖的许可核实。没有下载教材 PDF、扫描件或 OCR 内容；这些文献的全文复用权限仍是 unknown。其他新注册资源若许可证未知，模型禁止把它标记为已经允许复用，发现一个名为 LICENSE 的文件也不会自动完成许可证核验。

## 实际接入与下一阶段

EconCSLib 已写入默认 `.or-discovery/library-registry/`。可直接运行 `or-discovery library show EconCSLib`、按领域/类型筛选，以及 `library retrieve` / `library index`。完整命令见 `LIBRARY_HUB_DESIGN.md`。

下一阶段优先建立声明—模块—文献的依赖关系和研究记录引用，再增加检索评估。之后如用户确认安装和执行范围，可在隔离环境中使用固定 Lean/Mathlib 版本进行真实构建、声明导出和验证；此前本地构建结果与证明可信度保持 unknown。

