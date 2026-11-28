**OR-Discovery M4.4 Phase 1A 实施报告：Evidence Source Closure**

本阶段已实现完整数值证据来源闭包、严格契约、原字节快照、差分行审计及独立 CLI。没有修改 M1–M4.3 业务代码、旧测试、五份 Phase 0 设计、旧报告/实验、KG、Research Memory、根 CLI 或 EconCSLib。没有实现 Pattern Miner、LLM Generator、Counterexample Service、猜想对象、Registry SQLite 或证明导出。Phase 1A 交付后停止，等待审查。

环境为 Windows、Python 3.12.9，使用 `C:\Users\Administrator\Documents\ChatGPT\吃饭了\.venv\Scripts\python.exe`。基础运行依赖保持标准库。任务书原文已独占保存为 `M4_4_PHASE_1A_CODEX_TASK.md`，内容来自用户附件。

实际先读取 AGENTS.md、全部五份 Phase 0 设计、M4/M4.3 实施报告和数学发现设计/测试设计，随后核对 experiments/models.py、storage.py、engine.py，discovery/reports.py、storage.py、data.py、actions.py、counterexamples.py、provenance.py，optimization/base.py 和根 storage.py。读取了两份指定报告及其真实 tested_experiments，没有根据文件名猜测接口。

本次新基线实际执行结果为 **387 项，385 通过、2 跳过、0 失败/错误，45.876 秒**。记录为 `validation/m4-4-phase-1a/baseline-tests.log`。开始时登记 2,200 个公开工程、测试、验证和参考资料文件的 SHA256；基线清单为同目录 baseline-files.json，包含五份 Phase 0 文档。私有配置、虚拟环境、字节码、industrial-agent 和独立归档不在清单范围，本轮未对这些独立资产进行开发。

新增文件与实际职责如下；原有文件修改数量为 0。

| 新增路径 | 功能 |
| --- | --- |
| `src/or_discovery/conjectures/__init__.py` | Phase 1A 包标识，明确仅来源闭包 |
| `src/or_discovery/conjectures/contracts.py` | EvidenceBundle、EvidenceRef、ArtifactRef、Locator、SourceObservation、Omission；不可变 JSON backing 和独立导出视图 |
| `src/or_discovery/conjectures/validation.py` | 封闭 Schema、重复键/非有限数/类型校验、canonical/hash、JSON Pointer、RefID、项目及父引用闭包 |
| `src/or_discovery/conjectures/paths.py` | 批准目录、Windows 盘符/大小写/8.3 路径、穿越/链接/流/设备名防护，稳定读取、字节限额和独占快照 |
| `src/or_discovery/conjectures/evidence.py` | EvidenceSourceResolver、EvidenceClosureService；原记录跨文件一致性、全部差分定位、完整性判断、快照及重开验证 |
| `src/or_discovery/conjectures/cli.py`、`__main__.py` | 独立 evidence inspect-report / close / verify 入口；根 CLI 不变 |
| `tests/test_conjecture_evidence_contracts.py`、`test_conjecture_evidence_validation.py` | 严格契约、构造器、数字/时间/哈希、引用闭包和定位负向测试 |
| `tests/test_conjecture_evidence_sources.py` | 原实验/报告关联、26 个违反项、partial/failed/stale、数组截断与重开验证攻击测试 |
| `tests/test_conjecture_evidence_integrity.py` | 文件稳定性、原字节、路径权限、符号链接、Windows 专项、碰撞和限额 |
| `tests/test_conjecture_evidence_cli.py`、`test_conjecture_evidence_integration.py` | 新 CLI、跨进程模块启动、两份真实反例、多实验报告、历史终端行和冻结源保护 |
| `M4_4_PHASE_1A_CODEX_TASK.md`、`EVIDENCE_SOURCE_CLOSURE_DESIGN.md`、本文件 | 正式任务范围、设计适配、真实实施证据 |
| `validation/m4-4-phase-1a/cli_acceptance.py`、`verify_delivery.py` | 真实 CLI 验收、独立定位/哈希核验、测试和冻结交付汇总 |

逐文件清单和哈希位于 `validation/m4-4-phase-1a/new-files.json`；机器验收结果为 verification.json；自描述清单和 verification.json 自身明确排除以避免循环哈希。所有产物独占创建，失败/中间日志保留，没有覆写早期验证证据。

实现前新增失败测试，按契约、路径、来源、CLI、真实集成分阶段实现。后续审查又先写失败测试，再修复直接构造器绕过 Schema、JSON 定位不受限、参数域与原实验不一致、整份行索引被删、生成范围清单变化、验证前越权读取，以及完整 inspect 退出码缺少 freshness 的问题。红灯日志保留原始错误；汇总为 tdd-red-tests.log。没有修改旧测试来规避问题。

Windows 环境实际暴露了临时目录 8.3 短名和展开路径不同、stat/fstat 的 ctime 表达不同的问题。路径策略同时保留原批准别名和规范路径，最终再检查物理包含关系和 reparse 点；稳定性依据文件身份、大小、mtime 和两次字节读取。真实 symlink 创建测试在本机可运行且通过，没有伪称跳过或通过。

实际源码与设计的适配说明如下。

| 核对结果 | 本阶段处理 |
| --- | --- |
| PropertyStore.load 没有项目参数 | 新 Resolver 额外核对 metadata.project_id，并核对每个原实验项目 |
| 原 PropertyReport.from_dict 不验证所有 coverage 和参数点关联 | 新层核对完整数组计数、逐实验覆盖、tested_parameter_domain.points、模型列表和源记录 |
| counterexamples 缓存最多 20 项 | 完全以 difference_values 构造每个违反行的定位引用；缓存不参与完整性替代 |
| data_hash 包含原 source 路径和规范化原 JSON | 用原路径语义与原字节哈希重建 PropertyData，比较完整数据哈希，不静默搬迁来源 |
| Phase 0 Bundle 至少要求真实实验/报告引用 | 关键来源失败时保存失败审计、bundle=null；不能构造空引用的“合法失败 Bundle” |
| 全局最多 100 实验，但每个 Ref 最多 32 个父引用 | 单份报告超直接父引用上限明确失败，保留冻结契约；不截断或擅改上限 |
| 原报告的 writer provenance 可能属于较早 M4.3 实现 | 无法匹配当前审查的完整保存逻辑时保留字节和行，标 partial，不升级为已确认完整 |

公开服务接口为：

```python
service = EvidenceClosureService()
result = service.collect(request)  # 明确 roots/项目/报告/问题，新 output_root
checked = service.revalidate(bundle_path, approved_source_roots=roots,
                             experiments_roots=experiment_roots)
checked = service.validate(bundle_dict, bundle_path=bundle_path,
                           approved_source_roots=roots)
```

返回 JSON 可序列化结果，包含 completeness、freshness、bundle_path、audit_path、bundle、counts、errors、row_index_path；失败不假造 Bundle。底层 Resolver 分别解析 PropertyReport、ExperimentRecord 和完整差分，跨文件比较实验 ID、项目、模型/结果/数据哈希、原路径与原字节 SHA256、参数、需求、期数和代码来源。全流程不调用 ExperimentEngine.run/reproduce、LLM 或 KG 写接口，真实集成测试用禁止调用的 Spy/Patch 验证这些边界。

EvidenceBundle 严格按 Phase 0 envelope/payload；仅实现三种数值 EvidenceRef。所有值属于 experimentally_observed，formal_verification=false。原文件字节、快照字节和选中 JSON 内容三种哈希分别保存。根 JSON Pointer 为空串，差分行使用 `/difference_values/<index>`；Phase 1A 数值 Ref 拒绝不能验证的行号/页码声明。完整原始报告和实验都在 snapshots 下，difference-row-index.json 单独审计，不扩展 Bundle 封闭字段。

重开验证再次解析原记录/快照、所有 RefID/父关系、原配置、反例绑定、行索引完整性、每行角色/哈希、请求/审计 envelope 及项目清单。重新计算整个 Bundle 和审计的自声明哈希不能替代这些跨对象核对。未提供 approved_source_roots 时只检查本地快照和已绑定审计，original_source_checks=not_requested、freshness=unavailable，不能宣称原件 current。

completeness 的 complete_for_explicit_request 指本次明确来源和实际保存检查项的闭包完整，不指整个数学网格、连续参数或命题已被证明。缺少 coverage.checked_stencils 或不能识别 writer 时是 partial；计数冲突、缺失原件、项目错配等是 failed；哈希变化为 stale。原网格缺点保留为覆盖限制，不能插值补造。既有终端行原样保存、按真实 horizon 标注，不因默认 future decision_periods_only 删除。

真实 CLI 验收使用以下两个案例，项目 ID 均再次从报告和实验核实为 `85720e4a-767f-4ea2-9688-a336ab0b6e75`。

| 案例 | 原报告 / 原实验 | 差分 / 违反 / 反例 Ref | 结果 |
| --- | --- | --- | --- |
| 单调性 | `9e4f4757-0f22-4186-8107-8bfbba92c425` / `978988aa-71c5-4aa8-8609-bb0c50f4c992` | 3 / 1 / 1 | complete_for_explicit_request；current |
| 次模性 | `9cd1d300-e092-4d3a-abdb-59839cbcb839` / `93f43387-37c6-4c05-bca6-2a3d1107160e` | 1 / 1 / 1 | complete_for_explicit_request；current |

真实 Bundle 分别位于：

```text
validation/m4-4-phase-1a/real-cases/monotonicity/bundles/9d271f42-799e-454c-a950-0086f429647e.json
validation/m4-4-phase-1a/real-cases/submodularity/bundles/05bbf34f-75fe-4f4a-886a-8e70263849a5.json
```

对应 content_sha256：

```text
单调性：b943240b2dad14df303da24cf515a026780a14642e959840e6d5c369ca4c0b9b
次模性：a3786b8b09b951801086f600a67176bf951ad2b39b6373ae977e3c807fc0ebfb
```

源实验原字节 SHA256 分别为 `9c912b9113b2437cb6046bdb9604cd7bc960b45024e4fea6ebfaa142187c53e3` 和 `c3f551c0f584c60878405323fa7c64af6829cd06f70b38843c6fc2a1dc9ac306`。源报告、实验、模型、每行与快照的完整哈希及原绝对路径在 real-closure-cases.json 和 verification.json 中保存，没有用手填示例代替真实输出。

每个 real-cases 子目录保存 bundles、snapshots/properties、snapshots/experiments、snapshots/project、difference-row-index.json 和 audits/closure。CLI 采用真实历史 project.json，单元测试另覆盖明确标记 application_generated_scope_manifest 的 fallback。反例原行可从 `/difference_values/2`（单调性）和 `/difference_values/0`（次模性）定位。所有原字段和字节均保留。

Windows PowerShell 命令示例：

```powershell
Set-Location 'C:\Users\Administrator\Documents\ChatGPT\吃饭了'
$py = '.\.venv\Scripts\python.exe'
$properties = '.\validation\milestone-4-3-implementation\cli-demo-accepted\properties'
$experiments = '.\validation\milestone-4-implementation\cli-demo\numerical-runs'
$projectId = '85720e4a-767f-4ea2-9688-a336ab0b6e75'
$reportId = '9e4f4757-0f22-4186-8107-8bfbba92c425'
& $py -m or_discovery.conjectures --help

# 查看结构；不提供实验 store 时明确不是已验证来源闭包。
& $py -m or_discovery.conjectures evidence inspect-report `
  --project-id $projectId --properties-root $properties --property-id $reportId `
  --approved-source-root $properties

# output-root 必须是不存在且与输入 store 隔离的新目录。
& $py -m or_discovery.conjectures evidence close `
  --project-id $projectId --properties-root $properties --experiments-root $experiments `
  --property-id $reportId --approved-source-root $properties --approved-source-root $experiments `
  --output-root '.\my-new-evidence-closure' --research-question '追溯库存性质报告中的真实证据'

# 重开本次实际交付的 Bundle，明确授权检查当前原件。
$bundle = '.\validation\m4-4-phase-1a\real-cases\monotonicity\bundles\9d271f42-799e-454c-a950-0086f429647e.json'
& $py -m or_discovery.conjectures evidence verify --bundle $bundle `
  --approved-source-root $properties --approved-source-root $experiments `
  --approved-source-root '.\validation\milestone-4-implementation\cli-demo' `
  --experiments-root $experiments
```

--experiments-root 和 --approved-source-root 可重复，以精确适配报告真实的不同来源目录；没有自动搜索。--project-manifest 可以指定已批准根目录内的真实清单；未指定时才生成明确 scope manifest。--max-input-bytes 和 --max-report-rows 只能降低既定限制，不能绕过硬上限。

结构 inspect 成功可以退出 0，但会明确返回 report_structure_only、source_closure_validated=false 和 partial；不能作为 validated Bundle。完整 close/verify 仅在完整且 current 时退出 0。partial/failed/stale、仅快照验证未授权原件检查，以及路径/输出冲突退出 2，保留结构化结果或清晰错误。用户可按状态而非仅按是否有 stdout 判断来源有效性。

实际 CLI 执行 **12 条，全部符合预期退出码**：新模块 help、旧模块和控制台 help，两组完整 inspect/close/verify、两组明确未授权原件的 snapshot-only verify，以及输出目录冲突。stdout、stderr 和实参数组保存于 cli-commands/ 和 cli-validation.log。两组完整 Bundle 均跨进程重新打开，另独立使用原字节哈希和 canonical 行哈希核验全部引用。

最终完整回归：**467 项，465 通过、2 个既有 PDF/Parquet 可选依赖测试跳过，0 失败/错误，61.339 秒**。比本轮基线新增 **80 项测试全部通过**：contracts 11、validation 14、sources 23、integrity 20、CLI 7、integration 5；最终实际逐文件数量由 verification.json 的 AST 计数和 unittest 日志交叉核对。

主要日志包括 baseline-tests.log、tdd-red-tests.log、targeted-tests.log、targeted-tests-final.log、final-tests.log、final-tests-verified.log、cli-validation.log 和 freeze-verification.json。早期 final-tests.log 为新增完整 inspect 用例前的 466 项通过记录；最终以 final-tests-verified.log 的 467 项为准，未覆盖旧产物。最新完整日志已覆盖所有 80 个新增测试，不额外伪造一份不存在的定向运行数据。

交付冻结检查逐个重新计算开始登记的全部 2,200 个文件哈希，要求变化和缺失均为 0，并对白名单之外新增路径报错。核对结果在 freeze-verification.json；verification.json 汇总真实测试、CLI、病例、Bundle、原件/快照哈希、完整性和 freshness。没有安装依赖、访问付费 API、执行第三方源码、创建新研究数值实验或写入旧存储。

已知限制：哈希和自声明 coverage 不等于外部真实性签名；只能验证明确选择的来源与保存时的声明。旧 writer 指纹不匹配时保守 partial；原件未被明确授权重查时 freshness 不可称 current。单报告直接父引用上限为 32。只支持数值实验/性质报告和三种数值 Ref，不支持任意 CSV、网络材料、图谱来源或猜想业务。完整性确认不意味着数学性质成立或已被形式化验证。

下一步仅建议用户与 GPT 先审查数据契约、原件和行定位、partial/stale 行为及冻结检查。验收并另行批准 Phase 1B 后，才考虑在这些固定来源上开发确定性 Pattern Miner。本轮在 Evidence Source Closure 停止。
