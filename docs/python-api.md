# Python 系统接口

[文档索引](README.md) · [核心模块](core-modules.md) · [数据契约](data-contracts.md)

模块从 `src/or_discovery` 导入；建议使用完整模块路径，避免两个 ExperimentRecord、两种 CounterexampleSearch 和不同 Critic 的同名混淆。下方示例默认离线，文件输出必须用新路径。

## 项目和导入

```python
from pathlib import Path
from or_discovery.models import ResearchProject
from or_discovery.ingest import import_dataset
from or_discovery.storage import write_json_new

project = ResearchProject("库存研究", "显式数据来源")
project.add_dataset(import_dataset(Path("examples/sample.csv")))
# 调用时选择尚不存在的路径：
# write_json_new(new_path, project.to_dict())
```

CSV 单次流程为 `workflow.run_research(csv_path, *, question, output, ...) -> ResearchRecord`，其 settings 必须 Mock。`storage.read_project` 和 `records.read_record` 分别读取对应历史 schema，不可用泛型字典忽略验证。

## 多轮 Agent 与可选图上下文

```python
from or_discovery.config import Settings
from or_discovery.llm import MockLLMAdapter
from or_discovery.research_agent import ResearchAgent
from or_discovery.research_memory import ResearchMemory
from or_discovery.research_context import ResearchContextBuilder
from or_discovery.agent_models import ContextBudget

# memory_root 是调用者选定的新目录或已有本项目会话目录。
# memory = ResearchMemory(memory_root)
# session = memory.create_session(project)
# agent = ResearchAgent(memory, adapter=MockLLMAdapter(),
#     context_builder=ResearchContextBuilder(ContextBudget(24000, 6000, 8)))
# first = agent.ask(session.id, "列出可检验的问题", project_id=project.id)
# second = agent.ask(session.id, "补充上一轮假设", project_id=project.id)
```

进程重启后重新创建 ResearchMemory(root) 和 ResearchAgent，使用原 session_id 即可；不需要将历史 messages 手工再传一遍。`AgentTurnFailed` 表示失败轮次已保存；`ContextBudgetExceeded` 表示必需内容无法放入预算。模型/critic 细节不会任意写入错误记录。

图检索通过 `GraphContextBuilder(GraphStore(db), budget, config=RetrievalConfig(...))` 和 `GraphResearchCritic()` 注入。store 路径必须是已有正确 schema 或显式初始化的新库；查询必须带 project_id。`GraphRetriever.retrieve(project_id, question)` 返回有限节点、关系和跳过/裁剪记录；relationships_are_proofs=false。

## 资源管理

`LibraryRegistry(directory).register(resource)` 新增资源；`.get(name)`、`.list()`、`.search(domain=...,resource_type=...)` 查询。`.register` 不执行安装。`libraries.adapters.get_adapter(resource)` 选择 Python/Lean/Paper/Source Adapter；先读 capabilities 再调用 execute，不能强求不同资源均可执行。

`LibraryGraphImporter(store, registry).import_library(project, name, index_file=...)` 保存项目资源快照，`.check_snapshot(project_id,snapshot_id)` 检查 current/stale。索引检索不会验证 Lean 定理。

## 优化与实验

```python
import json
from pathlib import Path
from or_discovery.optimization.inventory import create_inventory
from or_discovery.optimization.dp import FiniteHorizonDP, SolverConfig

configuration = json.loads(Path("examples/optimization/two-product-minimal.json").read_text(encoding="utf-8"))
model = create_inventory(configuration)
solution = FiniteHorizonDP(SolverConfig()).solve(model)
assert solution.initial_state == model.initial_state
```

直接 solve 返回 DPSolution，不持久化。持久化使用 `ExperimentEngine(ExperimentStore(root)).run(configuration, project=project, ...)`，返回 `experiments.models.ExperimentRecord`。`reproduce` 会创建新实验；`compare` 不自行补做实验；`export` 独占创建目录。`run_grid(base_configuration, axes, **kwargs)` 使用显式网格，不是任意优化参数自动调优。

## 性质与猜想

`PropertyDataExtractor().from_file(path)` 提取完整表；`MonotonicityDetector(...).detect(data)`、`DiscreteConvexityDetector`、`SubmodularityDetector`、`SupermodularityDetector` 检查实际 stencil。ThresholdStructureDetector 需要 ActionSetAnalysis；`OptimalActionSetAnalyzer().analyze(data)` 对真实实验重算 Q 值。手工 from_samples 只用于独立数学测试，不能伪装成原始 ExperimentRecord。

`EvidenceClosureService.collect(request)` 返回 Bundle 和新产物路径；`revalidate(bundle_path, approved_source_roots=..., experiments_roots=...)` 检查当前来源。`MathematicalPatternMiner.mine(evidence_bundle, config=None)` 返回 PatternCandidate 列表，`.save(..., output_root)` 保存 JSON 和审计。当前 mine 会核实 Phase 1A 来源，不能随意拼 payload 略过闭包。

`ConjectureWorkflow(registry, adapter=None).generate(...)` 默认 Mock，持久化生成请求/结果、严格候选和状态。`ConjectureCritic.evaluate(candidate, context, assumptions=...)` 与 `ReviewService.critic/decide` 分别提供规则审查和带幂等、序列条件的 Registry 操作。人工 decide 不是自动化脚本应自行构造的批准。

`CounterexampleSearchService.search(...)` 与 `ConjectureRefinementService.refine(...)` 是显式、受预算约束的数值验证/修订服务；默认不调用付费模型，不返回数学证明。精确搜索/版本参数以目录签名及契约为准。

## 证明准备与文件交接

`ProofReadinessValidator(registry).inspect(project_id,cid,version)` 只读检查。真实 registry 使用 `ExistingRegistry(root, search_run=...)`；`SnapshotRegistry` 仅用于明确允许的隔离 TEST_ONLY 快照，不是用户批准入口。

`ProofPreparationService.prepare(...,output_root)` 返回诊断及可选包；`export_package(obligation,root)` 和 `load_package(path)` 保持实时授权与完整绑定；`LeanBackend.translate` 不直接从 LaTeX 生成命题。`ProofVerifier(LeanEnvironment(config)).verify(package,proof,root)` 才能生成真实核验产物；Fake 后端和自报 success 无此权限。

```python
from or_discovery.proof_execution.service import ProofExecutionService
from or_discovery.proof_execution.config import ExecutionSettings

# package/proof/environment 均须为已核实的真实产物。
# service = ProofExecutionService(ExecutionSettings())
# job = service.dispatch(package, "archon", new_output_root,
#                        allow_test_fixture=True)  # 仅隔离样例使用 True
# received = service.receive(job["job_path"], proof, allow_test_fixture=True)
# result = service.collect(job["job_path"], environment, wait_seconds=0,
#                          allow_test_fixture=True)
```

返回 waiting_for_proof 不代表失败或已证明；核验失败不产生可信 Attestation。原生 Danus/Archon 执行没有被该服务启动。

## 源码签名目录

以下签名来自实际 AST，不执行第三方代码。不以下划线开头的类/方法/函数均列出，包含工具函数及 CLI 构造函数；这是一份可定位的接口目录，**不是所有名字均为稳定公共 API 的兼容承诺**。property/classmethod/staticmethod 按装饰器注明，self/cls 仍保留在源码签名中。推荐系统边界见前面的调用说明。

### or_discovery.agent_cli

[源码](../src/or_discovery/agent_cli.py)

Thin CLI for project sessions, turns and manually recorded experiments.

```text
configure_parser(commands: Any) -> None
```

```text
execute_agent(args: argparse.Namespace) -> dict[str, Any]
```

### or_discovery.agent_models

[源码](../src/or_discovery/agent_models.py)

Independent session/turn schemas. Legacy CSV ResearchRecord v1 stays intact.

#### ContextBudgetExceeded

基类：`ORDiscoveryError`。

#### AgentTurnFailed

基类：`ORDiscoveryError`。

#### ContextBudget

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### FileReference

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
FileReference.from_path(cls, path: str | Path) -> FileReference
```

装饰器：`classmethod`。

#### LibraryReference

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### ResearchSession

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
ResearchSession.to_dict(self) -> dict[str, Any]
```

```text
ResearchSession.from_dict(cls, data: object) -> ResearchSession
```

装饰器：`classmethod`。

#### ContextSource

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
ContextSource.used_chars(self) -> int
```

装饰器：`property`。

#### ResearchContext

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
ResearchContext.used_chars(self) -> int
```

装饰器：`property`。

```text
ResearchContext.to_dict(self) -> dict[str, Any]
```

```text
ResearchContext.from_dict(cls, data: dict[str, Any]) -> ResearchContext
```

装饰器：`classmethod`。

#### CriticFinding

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### Critique

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
Critique.to_dict(self) -> dict[str, Any]
```

```text
Critique.from_dict(cls, data: dict[str, Any]) -> Critique
```

装饰器：`classmethod`。

#### ResearchTurn

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
ResearchTurn.to_dict(self) -> dict[str, Any]
```

```text
ResearchTurn.from_dict(cls, data: object) -> ResearchTurn
```

装饰器：`classmethod`。

#### ExperimentRecord

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
ExperimentRecord.to_dict(self) -> dict[str, Any]
```

```text
ExperimentRecord.from_dict(cls, data: object) -> ExperimentRecord
```

装饰器：`classmethod`。

```text
now() -> str
```

```text
identifier(value: str) -> str
```

```text
timestamp(value: str) -> datetime
```

```text
text(value: str, label: str) -> None
```

```text
clone(value: Any) -> Any
```

```text
fingerprint(path: Path) -> str
```

```text
message_chars(messages: list[ChatMessage]) -> int
```

Hard budget counts serialized message roles, content and JSON overhead.

```text
validate_response(response: LLMResponse) -> None
```

### or_discovery.analysis

[源码](../src/or_discovery/analysis.py)

Full-file CSV statistics, independent of the importer's five-row preview.

```text
analyze_csv(asset: DatasetAsset) -> dict[str, Any]
```

Profile all rows and reject a source which changed since its import.

Empty/whitespace-only cells are missing. Other strings, including NA/null,
remain observed values. Numeric statistics use finite numeric cells, even
in mixed columns. Memory usage is bounded by column count and field size.

### or_discovery.cli

[源码](../src/or_discovery/cli.py)

Command-line entry point. Output is JSON except for help and errors.

```text
main(argv: Sequence[str] | None=None) -> int
```

### or_discovery.config

[源码](../src/or_discovery/config.py)

Environment configuration. No secret is stored in source or diagnostics.

#### Settings

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
Settings.from_env(cls, env_file: Path | None=Path('.env'), environ: Mapping[str, str] | None=None) -> Settings
```

装饰器：`classmethod`。

```text
Settings.safe_dict(self) -> dict[str, object]
```

```text
read_env_file(path: Path) -> dict[str, str]
```

Read a small dotenv subset: KEY=value, comments and quoted values.

No interpolation, inline comments or shell execution is performed.

### or_discovery.conjectures.ast

[源码](../src/or_discovery/conjectures/ast.py)

Typed finite-observation AST. Validation only: no interpreter or eval.

#### ASTError

基类：`ValueError`。

```text
ASTError.__init__(self, code, path, message)
```

```text
integer(value)
```

```text
variable(name)
```

```text
finite_set(elements, element_sort)
```

```text
quantified(kind, symbol, domain, body)
```

```text
decimal_text(value)
```

```text
observed(value, ref_id)
```

```text
validate_ast(value, *, sources=None, catalog=None, _structure_only=False)
```

catalog is application-owned concrete bindings, never supplied by an LLM.

Each function has a fixed builtin signature and a closed list of saved literal
calls; no function is executed. Observed constants bind report.tolerance.

### or_discovery.conjectures.cli

[源码](../src/or_discovery/conjectures/cli.py)

Independent, explicitly scoped evidence CLI; the frozen root CLI is unchanged.

```text
parser()
```

```text
main(argv=None)
```

### or_discovery.conjectures.contracts

[源码](../src/or_discovery/conjectures/contracts.py)

Immutable JSON-backed data objects for evidence source closure only.

#### ArtifactRef

基类：`_Contract`。

#### Locator

基类：`_Contract`。

#### EvidenceRef

基类：`_Contract`。

#### SourceObservation

基类：`_Contract`。

#### Omission

基类：`_Contract`。

#### EvidenceBundle

基类：`_Contract`。

```text
EvidenceBundle.record_id(self)
```

装饰器：`property`。

```text
EvidenceBundle.project_id(self)
```

装饰器：`property`。

```text
EvidenceBundle.payload(self)
```

装饰器：`property`。

```text
EvidenceBundle.content_sha256(self)
```

装饰器：`property`。

### or_discovery.conjectures.counterexample_search.cli

[源码](../src/or_discovery/conjectures/counterexample_search/cli.py)

Thin, offline, independent Phase 4A entry point.

```text
main(argv=None)
```

### or_discovery.conjectures.counterexample_search.domain

[源码](../src/or_discovery/conjectures/counterexample_search/domain.py)

Explicit finite model grids; conjecture scope never silently grows.

#### DomainBuilder

类；构造与方法如下。

```text
DomainBuilder.build(candidate, source_records, spec)
```

装饰器：`staticmethod`。

### or_discovery.conjectures.counterexample_search.evaluator

[源码](../src/or_discovery/conjectures/counterexample_search/evaluator.py)

Bounded typed finite AST semantics, with auditable refutation certificates.

No eval/exec, imports, attribute access or arbitrary function dispatch from data.

#### UnsupportedExpression

基类：`ValueError`。

#### EvaluationLimit

基类：`ValueError`。

#### InfeasiblePoint

基类：`ValueError`。

#### EvaluationBudget

类；构造与方法如下。

```text
EvaluationBudget.__init__(self, max_evaluations, timeout_seconds, *, clock=time.monotonic)
```

```text
EvaluationBudget.tick(self)
```

```text
EvaluationBudget.remaining(self)
```

装饰器：`property`。

#### SafeASTEvaluator

类；构造与方法如下。

```text
SafeASTEvaluator.__init__(self, ast, *, sources=None, catalog=None, function_provider=None, budget=None)
```

```text
SafeASTEvaluator.evaluate(self, *, variable_domains=None, stop_on_first_witness=False, allow_extension=False)
```

```text
typed_domain_value(value, sort)
```

Decode explicit JSON overrides without silently changing numeric sorts.

Rational overrides reuse the evaluator's exact numerator/denominator JSON
encoding. A float is never implicitly treated as an exact rational.

```text
json_value(value)
```

### or_discovery.conjectures.counterexample_search.models

[源码](../src/or_discovery/conjectures/counterexample_search/models.py)

Strict Phase 4A contracts, independent of frozen lifecycle/result contracts.

#### SearchIssue

基类：`ValueError`。

```text
SearchIssue.__init__(self, code, status='failed')
```

#### SearchSpec

基类：`_Contract`。

#### CounterexampleSearchRun

基类：`_Contract`。

#### CounterexampleWitness

基类：`_Contract`。

#### SearchAuditReport

基类：`_Contract`。

```text
validate_spec(value)
```

```text
validate_search_record(record)
```

### or_discovery.conjectures.counterexample_search.optimizer

[源码](../src/or_discovery/conjectures/counterexample_search/optimizer.py)

Trusted existing optimizer in a timeout-bounded isolated Python worker.

#### SolvedModel

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
SolvedModel.model_hash(self)
```

装饰器：`property`。

#### DPOptimizer

类；构造与方法如下。

```text
DPOptimizer.solve(self, configuration, *, output_root, solver_config, project_snapshot, random_seed, timeout_seconds, need_actions)
```

#### OptimizationFunctions

类；构造与方法如下。

```text
OptimizationFunctions.__init__(self, ast, solved, period_scope)
```

```text
OptimizationFunctions.call(self, name, args)
```

```text
OptimizationFunctions.metadata(self, name, args)
```

### or_discovery.conjectures.counterexample_search.search

[源码](../src/or_discovery/conjectures/counterexample_search/search.py)

Finite-domain searches with independent numerical witness re-computation.

#### CounterexampleSearchService

类；构造与方法如下。

```text
CounterexampleSearchService.__init__(self, optimizer=None)
```

```text
CounterexampleSearchService.search(self, *, candidate, evidence_bundle, search_spec, output_root, bundle_path=None)
```

### or_discovery.conjectures.counterexample_search.storage

[源码](../src/or_discovery/conjectures/counterexample_search/storage.py)

Exclusive JSON artifacts and self-contained, scoped integrity verification.

#### SearchStorage

类；构造与方法如下。

```text
SearchStorage.__init__(self, root, input_roots)
```

```text
SearchStorage.save(self, relative, data, kind)
```

```text
SearchStorage.register_tree(self, folder)
```

```text
make_search_record(kind, metadata, status, payload, record_id=None)
```

```text
verify_run(run_path)
```

### or_discovery.conjectures.counterexample_search.verifier

[源码](../src/or_discovery/conjectures/counterexample_search/verifier.py)

Inspect independent finite refutations; never certify floating-point proofs.

#### CounterexampleVerifier

类；构造与方法如下。

```text
CounterexampleVerifier.violations(evaluation, assignment, tolerance)
```

装饰器：`staticmethod`。

Follow FALSE certificates, excluding false implication guards.

Exists refutations retain a failing certificate for EVERY domain point.
The full trace/values remain in the immutable evaluation artifact.

```text
CounterexampleVerifier.verify(cls, initial, repeated, *, assignment, tolerance, expected_model_hash, initial_model_hash, repeated_model_hash)
```

装饰器：`classmethod`。

### or_discovery.conjectures.critic

[源码](../src/or_discovery/conjectures/critic.py)

Deterministic, conservative checks of saved conjectures and existing evidence.

No general AST interpreter, optimizer, counterexample search, LLM or proof tool.
Only frozen stencil shapes are matched to already saved numerical judgments.

#### CriticContext

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
CriticContext.load(cls, bundle_path, patterns, *, approved_source_roots=())
```

装饰器：`classmethod`。

#### ConjectureCritic

类；构造与方法如下。

```text
ConjectureCritic.evaluate(self, candidate, context, *, assumptions=())
```

```text
critic_source_hash()
```

```text
semantic_fingerprint(report)
```

### or_discovery.conjectures.evidence

[源码](../src/or_discovery/conjectures/evidence.py)

Read-only closure of historical numerical evidence and immutable snapshots.

This module never solves a new experiment, detects a new property, searches for
new counterexamples, calls a model, or writes to the original stores.

#### EvidenceError

基类：`ValueError`。

```text
EvidenceError.__init__(self, code, message, *, stale=False)
```

#### EvidenceSourceResolver

类；构造与方法如下。

```text
EvidenceSourceResolver.__init__(self, policy, *, experiments_roots=(), limits=None)
```

```text
EvidenceSourceResolver.resolve_property_report(self, property_id, project_id, property_store)
```

```text
EvidenceSourceResolver.resolve_experiment(self, experiment_id, project_id, experiment_store, *, source_claim=None)
```

```text
EvidenceSourceResolver.resolve_report_experiments(self, report)
```

```text
EvidenceSourceResolver.resolve_difference_rows(self, property_report, experiment_records)
```

#### EvidenceClosureService

类；构造与方法如下。

```text
EvidenceClosureService.__init__(self)
```

```text
EvidenceClosureService.inspect_report(self, request)
```

```text
EvidenceClosureService.collect(self, request)
```

```text
EvidenceClosureService.validate(self, bundle, *, approved_source_roots=None, bundle_path=None)
```

```text
EvidenceClosureService.revalidate(self, bundle_path, *, approved_source_roots=None, experiments_roots=None)
```

### or_discovery.conjectures.generation

[源码](../src/or_discovery/conjectures/generation.py)

Pure Adapter boundary and an independent offline-only Phase 2 CLI.

#### ProposalError

基类：`ValueError`。

```text
ProposalError.__init__(self, code, stage='schema')
```

#### ConjectureGenerator

类；构造与方法如下。

```text
ConjectureGenerator.__init__(self, adapter=None)
```

```text
ConjectureGenerator.generate(self, messages)
```

```text
ConjectureGenerator.decode(content, max_candidates, visible_refs)
```

装饰器：`staticmethod`。

```text
main(argv=None)
```

### or_discovery.conjectures.generation_models

[源码](../src/or_discovery/conjectures/generation_models.py)

Phase 2 closed contracts, AST projections and a non-executing renderer.

#### ConjectureCandidate

基类：`_Contract`。

#### MathematicalAssumption

基类：`_Contract`。

#### GenerationRun

基类：`_Contract`。

```text
secret_present(value)
```

```text
sanitized(text)
```

```text
record_ref(record)
```

```text
validate_record_ref(ref, kind=None)
```

```text
safe_error(code, stage, retryable=False)
```

```text
validate_error(error)
```

```text
walk(node, path='/expression')
```

```text
projections(ast)
```

```text
render_ast(ast)
```

```text
candidate_hash(payload)
```

```text
validate_scope(scope, domain)
```

```text
validate_candidate(record)
```

```text
validate_assumption(record)
```

```text
validate_run(record)
```

### or_discovery.conjectures.mocks

[源码](../src/or_discovery/conjectures/mocks.py)

Structured offline Mock using the same LLMAdapter.complete protocol.

#### ConjectureMockAdapter

类；构造与方法如下。

```text
ConjectureMockAdapter.complete(self, messages)
```

### or_discovery.conjectures.paths

[源码](../src/or_discovery/conjectures/paths.py)

Approved local paths and stable byte snapshots for evidence closure.

The policy never parses or rewrites a source artifact.  Input checks and output
checks remain separate, including when a broad approved root also contains the
new output directory.  Hashes detect changed bytes; they are not signatures.

#### SafetyError

基类：`ValueError`。

```text
SafetyError.__init__(self, message, code='unsafe_path')
```

#### SourceChangedError

基类：`SafetyError`。

```text
SourceChangedError.__init__(self, message='Evidence source changed during or after its first observation.')
```

#### SourcePolicy

类；构造与方法如下。

```text
SourcePolicy.__init__(self, approved_source_roots, input_roots, output_root=None, *, max_total_bytes=128 * 1024 * 1024, max_file_bytes=64 * 1024 * 1024)
```

```text
SourcePolicy.source(self, value)
```

```text
SourcePolicy.output(self, value)
```

```text
SourcePolicy.read(self, value)
```

```text
SourcePolicy.snapshot(self, value, destination)
```

### or_discovery.conjectures.patterns

[源码](../src/or_discovery/conjectures/patterns.py)

Deterministic mining of finite numerical evidence; no experiments or LLM.

#### PatternCandidate

基类：`_Contract`。

#### MathematicalPatternMiner

类；构造与方法如下。

```text
MathematicalPatternMiner.__init__(self)
```

```text
MathematicalPatternMiner.mine(self, evidence_bundle, config=None)
```

```text
MathematicalPatternMiner.save(self, evidence_bundle, output_root, config=None)
```

Exclusive immutable JSON delivery; no Registry/database writes.

```text
source_hash()
```

```text
validate_pattern(record)
```

Closed Phase 0 schema. Cross-source/AST semantic validation is in mine().

### or_discovery.conjectures.prompts

[源码](../src/or_discovery/conjectures/prompts.py)

Verified finite source projections and one hard budget for all messages.

#### GenerationContext

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### PromptBudgetError

基类：`ValueError`。

```text
PromptBudgetError.__init__(self, messages, actual)
```

#### ConjecturePromptBuilder

类；构造与方法如下。

```text
ConjecturePromptBuilder.build(self, context, request)
```

```text
load_context(bundle_path, pattern_paths)
```

Reuses the Phase 1A/1B source closure and fingerprint; never rewrites it.

### or_discovery.conjectures.property_mapping

[源码](../src/or_discovery/conjectures/property_mapping.py)

Closed mappings of the frozen M4.3 detectors, never formula-string parsing.

```text
map_property(report, *, varying_axes=())
```

```text
row_template(row, mapping, tolerance)
```

Validate stored stencils against the fixed template; do not run a detector.

### or_discovery.conjectures.refinement.analysis

[源码](../src/or_discovery/conjectures/refinement/analysis.py)

Counterexample structure and small model-derived restriction catalogue.

#### CounterexampleAnalyzer

类；构造与方法如下。

```text
CounterexampleAnalyzer.analyze(self, search_run)
```

#### RestrictionCatalog

类；构造与方法如下。

```text
RestrictionCatalog.build(self, data)
```

```text
RestrictionCatalog.apply(ast, rules)
```

装饰器：`staticmethod`。

```text
read(path)
```

```text
verify_search(path)
```

### or_discovery.conjectures.refinement.cli

[源码](../src/or_discovery/conjectures/refinement/cli.py)

Independent bounded refinement CLI. Default offline Mock, no paid transport.

```text
main(argv=None)
```

### or_discovery.conjectures.refinement.generator

[源码](../src/or_discovery/conjectures/refinement/generator.py)

Capability-free LLM proposal boundary; the host owns all mathematical edits.

#### RefinementMockAdapter

类；构造与方法如下。

```text
RefinementMockAdapter.complete(self, messages)
```

#### RefinementProposer

类；构造与方法如下。

```text
RefinementProposer.__init__(self, adapter=None)
```

```text
RefinementProposer.propose(self, data, catalog, storage, *, run_id, max_total_chars=200000)
```

```text
RefinementProposer.finish(result, storage, candidate=None)
```

装饰器：`staticmethod`。

```text
known(value)
```

```text
unknown(reason)
```

### or_discovery.conjectures.refinement.models

[源码](../src/or_discovery/conjectures/refinement/models.py)

Phase 0 version/refinement contracts extended beyond the frozen v1 slice.

Compatibility views exist ONLY to reuse frozen validators/rules. Persisted
candidates and reports always carry their actual version and content hashes.

#### RefinementError

基类：`ValueError`。

```text
RefinementError.__init__(self, code, status='output_invalid')
```

```text
rehash(record)
```

```text
version_ref(candidate)
```

```text
validate_version(ref)
```

```text
validation_view(candidate)
```

```text
validate_versioned_candidate(record)
```

```text
validate_versioned_critic(record)
```

```text
validate_generation(record)
```

```text
validate_refinement(record)
```

```text
validate_versioned_search(record)
```

### or_discovery.conjectures.refinement.registry

[源码](../src/or_discovery/conjectures/refinement/registry.py)

Append-only JSON version overlay; existing SQLite registries stay untouched.

One atomic exclusive hard-link publishes a complete version transaction. Staged
JSON is retained, never deleted. A per-conjecture OS lock serializes head CAS.

#### RefinementRegistry

类；构造与方法如下。

```text
RefinementRegistry.__init__(self, root)
```

```text
RefinementRegistry.folder(self, project, cid)
```

```text
RefinementRegistry.commit_path(self, project, cid, version)
```

```text
RefinementRegistry.register_base(self, data)
```

```text
RefinementRegistry.base(self, project, cid)
```

```text
RefinementRegistry.validate_originals(self, project, cid)
```

```text
RefinementRegistry.commits(self, project, cid)
```

```text
RefinementRegistry.current(self, project, cid)
```

```text
RefinementRegistry.get_candidate(self, project, cid, version=None)
```

```text
RefinementRegistry.history(self, project, cid)
```

```text
RefinementRegistry.commit(self, *, parent, candidate, refinement, critic, generation_outcome, restrictions, analysis, source_snapshot)
```

### or_discovery.conjectures.refinement.regression

[源码](../src/or_discovery/conjectures/refinement/regression.py)

Version-aware bridge to the unchanged Critic rules and Phase 4A engine.

Automated regression is a separate, narrowly scoped controller capability. It
never creates a HumanReviewRecord or labels an automatically tested version as
human_reviewed. The old search entry still enforces its original v1 policy.

#### VersionedCritic

类；构造与方法如下。

```text
VersionedCritic.evaluate(self, candidate, data, source_snapshot)
```

#### VersionedCounterexampleSearchService

基类：`CounterexampleSearchService`。

```text
witness_membership(candidate, analysis)
```

```text
verify_versioned_run(run_path)
```

### or_discovery.conjectures.refinement.workflow

[源码](../src/or_discovery/conjectures/refinement/workflow.py)

Bounded counterexample -> proposal -> new version -> Critic -> DP loop.

#### ConjectureRefinementService

类；构造与方法如下。

```text
ConjectureRefinementService.__init__(self, adapter=None, optimizer=None)
```

```text
ConjectureRefinementService.refine(self, *, search_run, registry_root, output_root, max_iterations=1, max_total_chars=200000, search_budget=None)
```

### or_discovery.conjectures.registry

[源码](../src/or_discovery/conjectures/registry.py)

Minimal independent, append-only Phase 2 SQLite registry (schema v1).

#### ConjectureRegistry

类；构造与方法如下。

```text
ConjectureRegistry.__init__(self, path, *, create=True)
```

```text
ConjectureRegistry.put_inputs(self, records)
```

```text
ConjectureRegistry.get_record(self, project_id, ref)
```

```text
ConjectureRegistry.start_run(self, record)
```

```text
ConjectureRegistry.finish_run(self, outcome, candidates=(), assumptions=())
```

```text
ConjectureRegistry.events(self, project_id, conjecture_id)
```

```text
ConjectureRegistry.get_candidate(self, project_id, conjecture_id, version=1)
```

```text
ConjectureRegistry.get_run(self, project_id, run_id)
```

```text
ConjectureRegistry.list_runs(self, project_id, *, limit=100)
```

```text
validate_event(record)
```

```text
validate_record(record)
```

### or_discovery.conjectures.review

[源码](../src/or_discovery/conjectures/review.py)

Phase 3 review commands: acceptance authorizes testing only, never proof.

#### ReviewService

类；构造与方法如下。

```text
ReviewService.__init__(self, registry)
```

```text
ReviewService.critic(self, project_id, conjecture_id, *, bundle_path, approved_source_roots=(), expected_sequence, idempotency_key)
```

```text
ReviewService.decide(self, project_id, conjecture_id, *, critic_ref, expected_candidate_hash, expected_sequence, decision, reviewer, comments, requested_changes=(), acknowledgement=None, bundle_path, approved_source_roots=(), idempotency_key, scope='review_for_testing')
```

```text
main(argv=None)
```

### or_discovery.conjectures.review_models

[源码](../src/or_discovery/conjectures/review_models.py)

Phase 3 closed report/review contracts; numerical review is never proof.

#### ReviewedCandidate

基类：`_Contract`。

#### CriticReport

基类：`_Contract`。

#### HumanReviewRecord

基类：`_Contract`。

```text
validate_ref(ref, kind=None)
```

```text
version_ref(candidate)
```

```text
validate_version(ref)
```

```text
validate_projection(record)
```

```text
validate_critic(record)
```

```text
validate_reviewer(value)
```

```text
validate_review(record)
```

```text
quality_for(report)
```

### or_discovery.conjectures.review_registry

[源码](../src/or_discovery/conjectures/review_registry.py)

Append-only Phase 3 extension in a NEW copy of a Phase 2 registry.

#### ReviewRegistry

基类：`ConjectureRegistry`。

```text
ReviewRegistry.__init__(self, path)
```

```text
ReviewRegistry.migrate(cls, source_path, target_path)
```

装饰器：`classmethod`。

```text
ReviewRegistry.get_record(self, project_id, ref)
```

```text
ReviewRegistry.events(self, project_id, conjecture_id)
```

```text
ReviewRegistry.get_candidate(self, project_id, conjecture_id, version=1, *, as_of_event_seq=None)
```

```text
ReviewRegistry.latest_critic(self, project_id, conjecture_id)
```

```text
ReviewRegistry.command(self, project, key, digest)
```

```text
ReviewRegistry.store_critic(self, report, quality, *, expected_sequence, key, command_hash)
```

```text
ReviewRegistry.store_review(self, record, *, expected_sequence, key, command_hash)
```

```text
ReviewRegistry.command_result(self, project, cid, entry)
```

```text
validate_review_event(record)
```

```text
validate_record(record)
```

### or_discovery.conjectures.validation

[源码](../src/or_discovery/conjectures/validation.py)

Strict, standard-library contracts for the Phase 1A evidence slice only.

Structure/hash validation is deliberately separate from filesystem/source
revalidation in evidence.py. No detector, experiment or LLM is invoked here.

```text
canonical_hash(value)
```

Hash JSON semantic content using the frozen project's canonical encoder.

```text
file_sha256(path)
```

```text
strict_json_loads(value, *, max_bytes=MAX_JSON_BYTES)
```

Reject duplicate keys, nonfinite values, trailing data and deep JSON.

```text
resolve_pointer(payload, pointer)
```

```text
validate_artifact(value)
```

```text
validate_locator(value)
```

```text
make_ref_id(project_id, kind, original_id, content_hash, locator)
```

```text
validate_evidence_ref(value)
```

```text
validate_source_observation(value)
```

```text
validate_omission(value)
```

```text
validate_envelope(value, *, record_type=None)
```

```text
make_record(record_type, project_id, payload, record_id=None)
```

```text
validate_bundle(value)
```

### or_discovery.conjectures.workflow

[源码](../src/or_discovery/conjectures/workflow.py)

Phase 2 orchestration: immutable requests/outcomes, at most schema_validated.

#### ConjectureWorkflow

类；构造与方法如下。

```text
ConjectureWorkflow.__init__(self, registry, *, adapter=None)
```

```text
ConjectureWorkflow.generate(self, *, bundle_path, pattern_paths, research_question, output_root, max_total_chars=200000, max_source_chars=64000, max_attempts=1, max_candidates=1, provider='mock', model=None)
```

### or_discovery.discovery.actions

[源码](../src/or_discovery/discovery/actions.py)

Recompute all Q-values without changing the frozen DP or its tie-break.

#### ActionSetAnalysis

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
ActionSetAnalysis.assert_intact(self)
```

```text
ActionSetAnalysis.at(self, period, state)
```

```text
ActionSetAnalysis.to_dict(self)
```

```text
ActionSetAnalysis.from_samples(cls, data, q_tables, *, tolerance=None)
```

装饰器：`classmethod`。

#### OptimalActionSetAnalyzer

类；构造与方法如下。

```text
OptimalActionSetAnalyzer.__init__(self, *, tolerance=None, max_evaluations=1000000)
```

```text
OptimalActionSetAnalyzer.analyze(self, data)
```

```text
action_row(period, state, q_values, tolerance, source_tolerance, stored_value, saved_action)
```

### or_discovery.discovery.cli

[源码](../src/or_discovery/discovery/cli.py)

Thin standalone numerical discovery CLI. The original root CLI is frozen.

```text
parser()
```

```text
extract(reference, args)
```

```text
get_report(store, reference)
```

```text
options(args, property_type)
```

```text
persist(store, report)
```

```text
main(argv=None)
```

### or_discovery.discovery.counterexamples

[源码](../src/or_discovery/discovery/counterexamples.py)

Return and reduce concrete witnesses within the actually checked finite set.

#### CounterexampleSearch

类；构造与方法如下。

```text
CounterexampleSearch.find(self, report, *, limit=1)
```

```text
CounterexampleSearch.shrink(self, reports)
```

```text
witness_order(witness)
```

### or_discovery.discovery.data

[源码](../src/or_discovery/discovery/data.py)

Extract complete experiment tables and check explicitly varied conditions.

#### IncompatibleExperiments

基类：`ValueError`。

#### PropertyData

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
PropertyData.assert_intact(self)
```

```text
PropertyData.demand_moments(self)
```

```text
PropertyData.from_samples(cls, values, *, parameters=None, policy=None, tolerance=1e-09)
```

装饰器：`classmethod`。

Explicit manual surfaces for independent math tests, never DP records.

#### PropertyDataExtractor

类；构造与方法如下。

```text
PropertyDataExtractor.__init__(self, max_evaluations=1000000)
```

```text
PropertyDataExtractor.from_file(self, path)
```

```text
PropertyDataExtractor.from_record(self, record, *, path='unknown', source_hash=None)
```

```text
PropertyDataExtractor.check_compatible(datasets, *, varying=())
```

装饰器：`staticmethod`。

```text
axis_path(path)
```

### or_discovery.discovery.detectors

[源码](../src/or_discovery/discovery/detectors.py)

Actual-point first, second and cross differences with explicit finite coverage.

#### MonotonicityDetector

基类：`_Detector`。

```text
MonotonicityDetector.__init__(self, *, direction='nonincreasing', **kwargs)
```

```text
MonotonicityDetector.detect(self, data)
```

#### DiscreteConvexityDetector

基类：`_Detector`。

```text
DiscreteConvexityDetector.detect(self, data)
```

#### SubmodularityDetector

基类：`_CrossDetector`。

#### SupermodularityDetector

基类：`_CrossDetector`。

```text
observed_lines(layer, axis)
```

```text
difference_row(data, period, states, coefficients, tolerance, inequality, *, step=1)
```

### or_discovery.discovery.integration

[源码](../src/or_discovery/discovery/integration.py)

Explicit research links and human-reviewed, numerical-only graph append.

#### HumanReview

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
HumanReview.from_file(cls, path)
```

装饰器：`classmethod`。

```text
owned_report(store, property_id)
```

```text
link_research_memory(store, property_id, memory, session_id)
```

```text
explain_report(store, property_id, memory, session_id, *, agent=None)
```

```text
link_graph(store, property_id, graph, *, review=None)
```

### or_discovery.discovery.provenance

[源码](../src/or_discovery/discovery/provenance.py)

```text
discovery_provenance()
```

### or_discovery.discovery.reports

[源码](../src/or_discovery/discovery/reports.py)

Versioned numerical evidence; passing a finite test never verifies a theorem.

#### PropertyReport

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
PropertyReport.to_dict(self)
```

```text
PropertyReport.from_dict(cls, payload)
```

装饰器：`classmethod`。

```text
source_reference(data)
```

```text
build_report(data, property_type, expression, rows, coverage, tolerance, *, metadata=None, limitations=())
```

### or_discovery.discovery.sensitivity

[源码](../src/or_discovery/discovery/sensitivity.py)

Compare explicitly varied finite parameter points without continuous extrapolation.

#### ParameterSensitivityAnalyzer

类；构造与方法如下。

```text
ParameterSensitivityAnalyzer.__init__(self, *, property_type='monotonicity', **detector_options)
```

```text
ParameterSensitivityAnalyzer.analyze(self, datasets, *, varying)
```

```text
parameter_value(data, path)
```

```text
make_detector(property_type, **options)
```

### or_discovery.discovery.storage

[源码](../src/or_discovery/discovery/storage.py)

Exclusive new artifacts in a separate discovery root; no experiment edits.

#### PropertyStore

类；构造与方法如下。

```text
PropertyStore.__init__(self, root='.or-discovery/property-discovery')
```

```text
PropertyStore.safe(self, path)
```

```text
PropertyStore.path(self, property_id)
```

```text
PropertyStore.save(self, report)
```

```text
PropertyStore.save_analysis(self, analysis)
```

```text
PropertyStore.read(path)
```

装饰器：`staticmethod`。

```text
PropertyStore.load(self, property_id)
```

```text
PropertyStore.list(self, *, limit=100)
```

### or_discovery.discovery.structure

[源码](../src/or_discovery/discovery/structure.py)

Set-valued policy checks, observed threshold brackets and connected regions.

#### ThresholdStructureDetector

基类：`_Detector`。

```text
ThresholdStructureDetector.__init__(self, *, mode='order_threshold', **kwargs)
```

```text
ThresholdStructureDetector.detect(self, data, analysis=None)
```

```text
policy_regions(rows)
```

### or_discovery.errors

[源码](../src/or_discovery/errors.py)

Errors which can be displayed by the CLI without a traceback.

#### ORDiscoveryError

基类：`Exception`。

#### ConfigurationError

基类：`ORDiscoveryError`。

#### DataImportError

基类：`ORDiscoveryError`。

#### OptionalDependencyError

基类：`DataImportError`。

#### LLMError

基类：`ORDiscoveryError`。

### or_discovery.experiments.batch

[源码](../src/or_discovery/experiments/batch.py)

Append-only batch requests, per-case events and final manifests.

```text
run_batch(engine, base_configuration, axes, *, solver_config=None, project=None, random_seed=None, max_runs=100, batch_id=None)
```

```text
reproduce_batch(engine, batch_id, *, allow_code_change=False)
```

### or_discovery.experiments.cli

[源码](../src/or_discovery/experiments/cli.py)

Standalone numerical CLI; no modifications to the frozen root CLI.

```text
parser()
```

```text
read_json(path)
```

```text
main(argv=None)
```

### or_discovery.experiments.engine

[源码](../src/or_discovery/experiments/engine.py)

Run, preserve, compare and independently recompute numerical experiments.

#### ReproductionMismatch

基类：`ORDiscoveryError`。

#### ExperimentEngine

类；构造与方法如下。

```text
ExperimentEngine.__init__(self, store: ExperimentStore | None=None)
```

```text
ExperimentEngine.run(self, configuration, *, solver_config=None, project=None, random_seed=None, experiment_id=None, batch_id=None, grid_parameters=None, reproduction_of=None)
```

```text
ExperimentEngine.reproduce(self, experiment_id, *, allow_code_change=False)
```

```text
ExperimentEngine.export(self, experiment_id, output)
```

```text
ExperimentEngine.run_grid(self, base_configuration, axes, **kwargs)
```

```text
ExperimentEngine.reproduce_batch(self, batch_id, **kwargs)
```

```text
ExperimentEngine.compare(self, experiment_ids)
```

```text
ExperimentEngine.export_comparison(self, experiment_ids, output)
```

```text
ExperimentEngine.export_batch(self, batch_id, output)
```

```text
write_csv_new(path, rows, fields)
```

### or_discovery.experiments.grid

[源码](../src/or_discovery/experiments/grid.py)

Deterministic, bounded Cartesian parameter grids over explicit model inputs.

```text
valid_path(path)
```

```text
value_at(configuration, path)
```

```text
generate_grid(base_configuration, axes, *, max_runs=100)
```

### or_discovery.experiments.integration

[源码](../src/or_discovery/experiments/integration.py)

Explicit append-only links to the frozen Research Memory and graph APIs.

```text
identity(*parts)
```

```text
owned_record(engine, experiment_id)
```

```text
receipt(engine, record, category, target, payload, source_hash)
```

```text
link_research_memory(engine, experiment_id, memory, session_id)
```

```text
link_graph(engine, experiment_id, graph)
```

### or_discovery.experiments.models

[源码](../src/or_discovery/experiments/models.py)

One complete versioned numerical record for every successful optimization run.

#### ExperimentRecord

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
ExperimentRecord.to_dict(self)
```

```text
ExperimentRecord.from_dict(cls, value)
```

装饰器：`classmethod`。

```text
action_space(model)
```

```text
calculate_result_hash(payload)
```

### or_discovery.experiments.provenance

[源码](../src/or_discovery/experiments/provenance.py)

Actual source fingerprints and optional Git metadata; never invented commits.

```text
read_git_revision(root)
```

```text
capture_provenance()
```

### or_discovery.experiments.storage

[源码](../src/or_discovery/experiments/storage.py)

Exclusive-create experiment JSON, separate from frozen research records.

#### ExperimentStore

类；构造与方法如下。

```text
ExperimentStore.__init__(self, root='.or-discovery/optimization-experiments')
```

```text
ExperimentStore.safe(self, path)
```

```text
ExperimentStore.path(self, experiment_id)
```

```text
ExperimentStore.save(self, record)
```

```text
ExperimentStore.load(self, experiment_id, *, project_id=None)
```

```text
ExperimentStore.list(self, *, project_id=None, limit=100)
```

```text
ExperimentStore.batch_directory(self, batch_id)
```

```text
ExperimentStore.load_batch(self, batch_id)
```

### or_discovery.ingest

[源码](../src/or_discovery/ingest.py)

CSV imports with lazy optional PDF and Parquet support.

Source files are read without modifying or copying them. Large tabular inputs
are streamed; only a small sample is retained in the asset manifest.

```text
import_dataset(path: str | Path, *, name: str | None=None, encoding: str='utf-8-sig', delimiter: str=',') -> DatasetAsset
```

### or_discovery.knowledge_graph.cli

[源码](../src/or_discovery/knowledge_graph/cli.py)

Thin graph commands; the original agent and library CLIs stay unchanged.

```text
configure_parser(commands)
```

```text
serializable(value)
```

```text
execute_graph(args)
```

### or_discovery.knowledge_graph.integration

[源码](../src/or_discovery/knowledge_graph/integration.py)

Opt-in context/critic extensions using Milestone 2's frozen injection seams.

#### GraphContextBuilder

基类：`ResearchContextBuilder`。

```text
GraphContextBuilder.__init__(self, store, budget: ContextBudget | None=None, *, config: RetrievalConfig | None=None, registry=None)
```

```text
GraphContextBuilder.build(self, session, question, *, history=(), experiments=())
```

#### GraphResearchCritic

基类：`ResearchCritic`。

```text
GraphResearchCritic.evaluate(self, response, context)
```

```text
graph_source(node, edges, trace, *, status='available', reason='')
```

### or_discovery.knowledge_graph.library_import

[源码](../src/or_discovery/knowledge_graph/library_import.py)

Pin Library Hub's real Lean index, without executing or verifying Lean.

#### LibraryGraphImporter

类；构造与方法如下。

```text
LibraryGraphImporter.__init__(self, store: GraphStore, registry: LibraryRegistry | None=None)
```

```text
LibraryGraphImporter.import_library(self, project, name, *, index_file=None)
```

```text
LibraryGraphImporter.check_snapshot(self, project_id, snapshot_id)
```

```text
digest(value)
```

```text
identity(*parts)
```

```text
read_snapshot_file(adapter, relative)
```

### or_discovery.knowledge_graph.models

[源码](../src/or_discovery/knowledge_graph/models.py)

Explicit provenance and evidence categories, with no trust promotion path.

#### EvidencePolicyError

基类：`ValueError`。

#### Provenance

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### GraphNode

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
GraphNode.to_dict(self)
```

```text
GraphNode.from_dict(cls, value)
```

装饰器：`classmethod`。

#### GraphEdge

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
GraphEdge.to_dict(self)
```

```text
GraphEdge.from_dict(cls, value)
```

装饰器：`classmethod`。

```text
bounded(value: int, label: str, minimum: int=1, maximum: int=100) -> int
```

```text
evidence(value: str) -> None
```

```text
common(record) -> None
```

### or_discovery.knowledge_graph.retrieval

[源码](../src/or_discovery/knowledge_graph/retrieval.py)

Small deterministic topic queries and bounded evidence-neighborhood expansion.

#### RetrievalConfig

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### GraphRetriever

类；构造与方法如下。

```text
GraphRetriever.__init__(self, store: GraphStore, config: RetrievalConfig | None=None)
```

```text
GraphRetriever.retrieve(self, project_id, question)
```

```text
analyze_topics(question)
```

### or_discovery.knowledge_graph.store

[源码](../src/or_discovery/knowledge_graph/store.py)

Append-only SQLite records and bounded, explicitly project-scoped queries.

#### GraphError

基类：`ORDiscoveryError`。

#### GraphNotFound

基类：`GraphError`。

#### GraphConflict

基类：`GraphError`。

#### GraphStore

类；构造与方法如下。

```text
GraphStore.__init__(self, path: str | Path='.or-discovery/knowledge.sqlite3')
```

```text
GraphStore.initialize(self)
```

```text
GraphStore.add_bundle(self, nodes=(), edges=(), *, snapshot=None)
```

```text
GraphStore.add_node(self, node)
```

```text
GraphStore.add_edge(self, edge)
```

```text
GraphStore.get_node(self, project_id, node_id)
```

```text
GraphStore.search(self, project_id, *, keyword=None, node_type=None, domain=None, limit=20, offset=0)
```

```text
GraphStore.list_nodes(self, project_id, **kwargs)
```

```text
GraphStore.list_edges(self, project_id, *, relation=None, limit=20)
```

```text
GraphStore.stats(self, project_id)
```

```text
GraphStore.neighbors(self, project_id, node_id, *, relation=None, direction='both', limit=20, node_type=None)
```

```text
GraphStore.definitions_for_theorem(self, project_id, node_id, *, limit=20)
```

```text
GraphStore.papers_for_algorithm(self, project_id, node_id, *, limit=20)
```

```text
GraphStore.conjectures_for_question(self, project_id, node_id, *, limit=20)
```

```text
GraphStore.find_paths(self, project_id, start_id, end_id, *, max_depth=3, limit=3, direction='both', max_visited=500)
```

```text
GraphStore.get_snapshot(self, project_id, snapshot_id)
```

```text
GraphStore.snapshots(self, project_id, *, library_id=None, limit=20)
```

```text
encode(value)
```

```text
direction_sql(direction)
```

### or_discovery.libraries.adapters.__init__

[源码](../src/or_discovery/libraries/adapters/__init__.py)

Resource routing by technical type, without loading third-party packages.

```text
get_adapter(resource: LibraryResource) -> ResourceAdapter
```

### or_discovery.libraries.adapters.base

[源码](../src/or_discovery/libraries/adapters/base.py)

Read-only resource access and an explicit, optional execution capability.

#### UnsupportedCapability

基类：`ORDiscoveryError`。

#### AdapterCapabilities

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### KnowledgeItem

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
KnowledgeItem.to_dict(self) -> dict[str, Any]
```

#### ResourceAdapter

基类：`ABC`。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
ResourceAdapter.__init__(self, resource: LibraryResource) -> None
```

```text
ResourceAdapter.capabilities(self) -> AdapterCapabilities
```

装饰器：`property`。

```text
ResourceAdapter.describe(self) -> dict[str, Any]
```

```text
ResourceAdapter.read_source(self, relative_path: str) -> str
```

```text
ResourceAdapter.index(self) -> list[KnowledgeItem]
```

装饰器：`abstractmethod`。

```text
ResourceAdapter.search(self, query: str, *, limit: int=10) -> list[KnowledgeItem]
```

```text
ResourceAdapter.execute(self, operation: str, *args: Any, **kwargs: Any) -> Any
```

#### SourceAdapter

基类：`ResourceAdapter`。

```text
SourceAdapter.index(self) -> list[KnowledgeItem]
```

### or_discovery.libraries.adapters.lean_adapter

[源码](../src/or_discovery/libraries/adapters/lean_adapter.py)

Static Lean declaration retrieval, never proof verification or execution.

The scanner masks nested comments and strings and records lexical namespace
and scope information. It is deliberately not a Lean elaborator or an AST.

#### LeanAdapter

基类：`ResourceAdapter`。

```text
LeanAdapter.__init__(self, resource: LibraryResource, *, include_experimental: bool=False) -> None
```

```text
LeanAdapter.stable_files(self) -> set[Path]
```

```text
LeanAdapter.index(self) -> list[KnowledgeItem]
```

```text
mask_lean(text: str) -> str
```

```text
signature_end(code: str) -> int
```

Find a declaration body, keeping := inside named arguments/binders.

### or_discovery.libraries.adapters.paper_adapter

[源码](../src/or_discovery/libraries/adapters/paper_adapter.py)

Local text/document retrieval; PDF extraction is an optional dependency.

#### PaperAdapter

基类：`ResourceAdapter`。

```text
PaperAdapter.__init__(self, resource: LibraryResource) -> None
```

```text
PaperAdapter.index(self) -> list[KnowledgeItem]
```

### or_discovery.libraries.adapters.python_adapter

[源码](../src/or_discovery/libraries/adapters/python_adapter.py)

AST-only Python inspection plus host-supplied, explicitly approved calls.

#### PythonAdapter

基类：`ResourceAdapter`。

```text
PythonAdapter.__init__(self, resource: LibraryResource, *, trusted_callables: Mapping[str, Callable[..., Any]] | None=None) -> None
```

```text
PythonAdapter.capabilities(self) -> AdapterCapabilities
```

装饰器：`property`。

```text
PythonAdapter.index(self) -> list[KnowledgeItem]
```

```text
PythonAdapter.execute(self, operation: str, *args: Any, **kwargs: Any) -> Any
```

### or_discovery.libraries.catalog

[源码](../src/or_discovery/libraries/catalog.py)

Reviewed EconCSLib facts pinned to the inspected source snapshot.

```text
econcslib_resource(local_path: str | Path | None=None) -> LibraryResource
```

### or_discovery.libraries.cli

[源码](../src/or_discovery/libraries/cli.py)

The library command group, attached to the existing CLI with one branch.

```text
configure_parser(commands: Any) -> None
```

```text
execute_library(args: argparse.Namespace) -> dict[str, Any]
```

### or_discovery.libraries.discovery

[源码](../src/or_discovery/libraries/discovery.py)

Local metadata proposals from inert files. No imports, commands or downloads.

```text
discover_local(path: str | Path) -> dict[str, Any]
```

### or_discovery.libraries.models

[源码](../src/or_discovery/libraries/models.py)

Versioned metadata; unknown facts never imply permission or execution.

#### LibraryResource

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
LibraryResource.reuse_permitted(self) -> bool
```

装饰器：`property`。

Conditional reuse recorded by a reviewer, never unconditional clearance.

```text
LibraryResource.to_dict(self) -> dict[str, Any]
```

```text
LibraryResource.from_dict(cls, data: object) -> LibraryResource
```

装饰器：`classmethod`。

### or_discovery.libraries.registry

[源码](../src/or_discovery/libraries/registry.py)

One immutable JSON record per normalized resource name; no silent updates.

#### ResourceNotFound

基类：`ORDiscoveryError`。

#### LibraryRegistry

类；构造与方法如下。

```text
LibraryRegistry.__init__(self, directory: str | Path='.or-discovery/library-registry') -> None
```

```text
LibraryRegistry.register(self, resource: LibraryResource) -> LibraryResource
```

```text
LibraryRegistry.get(self, name: str) -> LibraryResource
```

```text
LibraryRegistry.list(self) -> list[LibraryResource]
```

```text
LibraryRegistry.search(self, *, domain: str | None=None, resource_type: str | None=None) -> list[LibraryResource]
```

### or_discovery.llm

[源码](../src/or_discovery/llm.py)

A synchronous LLM contract with offline Mock and OpenAI-compatible HTTP.

#### ChatMessage

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### LLMResponse

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
LLMResponse.to_dict(self) -> dict[str, Any]
```

#### LLMAdapter

基类：`Protocol`。

```text
LLMAdapter.complete(self, messages: Sequence[ChatMessage]) -> LLMResponse
```

Return one non-streaming text completion.

#### MockLLMAdapter

类；构造与方法如下。

```text
MockLLMAdapter.__init__(self, model: str='mock-v1') -> None
```

```text
MockLLMAdapter.complete(self, messages: Sequence[ChatMessage]) -> LLMResponse
```

#### OpenAICompatibleAdapter

类；构造与方法如下。

```text
OpenAICompatibleAdapter.__init__(self, settings: Settings) -> None
```

```text
OpenAICompatibleAdapter.complete(self, messages: Sequence[ChatMessage]) -> LLMResponse
```

```text
create_adapter(settings: Settings) -> LLMAdapter
```

### or_discovery.models

[源码](../src/or_discovery/models.py)

Validated data models and versioned JSON manifests, using only stdlib.

#### DatasetAsset

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
DatasetAsset.to_dict(self) -> dict[str, Any]
```

```text
DatasetAsset.from_dict(cls, data: object) -> DatasetAsset
```

装饰器：`classmethod`。

#### ResearchProject

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
ResearchProject.add_dataset(self, asset: DatasetAsset) -> None
```

```text
ResearchProject.to_dict(self) -> dict[str, Any]
```

```text
ResearchProject.from_dict(cls, data: object) -> ResearchProject
```

装饰器：`classmethod`。

### or_discovery.optimization.base

[源码](../src/or_discovery/optimization/base.py)

An enumerable finite-horizon model contract, independent of any solver.

#### Variable

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### Outcome

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### FiniteHorizonModel

基类：`Protocol`。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
FiniteHorizonModel.feasible_actions(self, period: int, state: Vector) -> Iterable[Vector]
```

```text
FiniteHorizonModel.outcomes(self, period: int, state: Vector, action: Vector) -> Iterable[Outcome]
```

```text
FiniteHorizonModel.transition(self, period: int, state: Vector, action: Vector, demand: Vector) -> Vector
```

```text
FiniteHorizonModel.stage_cost(self, period: int, state: Vector, action: Vector, demand: Vector) -> float
```

```text
FiniteHorizonModel.terminal_cost(self, state: Vector) -> float
```

```text
FiniteHorizonModel.describe(self) -> dict
```

```text
canonical(value) -> str
```

```text
digest(value) -> str
```

```text
integer(value, label, minimum=0)
```

```text
number(value, label, minimum=None)
```

```text
vector(value, size, label, minimum=None)
```

```text
model_hash(model: FiniteHorizonModel) -> str
```

Hash the declared mathematics, resolved parameters and distributions.

### or_discovery.optimization.distributions

[源码](../src/or_discovery/optimization/distributions.py)

Finite discrete demand; no sampling or implicit infinite-tail truncation.

#### FiniteDemand

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
FiniteDemand.from_spec(cls, spec)
```

装饰器：`classmethod`。

```text
FiniteDemand.to_spec(self)
```

```text
FiniteDemand.to_dict(self)
```

### or_discovery.optimization.dp

[源码](../src/or_discovery/optimization/dp.py)

Enumerate exact reachable layers, then solve the finite Bellman equations.

#### SolverLimitExceeded

基类：`ORDiscoveryError`。

#### SolverConfig

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
SolverConfig.to_dict(self)
```

```text
SolverConfig.from_dict(cls, data)
```

装饰器：`classmethod`。

#### DPSolution

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
DPSolution.initial_value(self)
```

装饰器：`property`。

```text
DPSolution.value_rows(self)
```

```text
DPSolution.policy_rows(self)
```

```text
DPSolution.state_space(self)
```

#### FiniteHorizonDP

类；构造与方法如下。

```text
FiniteHorizonDP.__init__(self, config: SolverConfig | None=None)
```

```text
FiniteHorizonDP.solve(self, model: FiniteHorizonModel) -> DPSolution
```

### or_discovery.optimization.inventory

[源码](../src/or_discovery/optimization/inventory.py)

Two-product periodic-review lost-sales inventory with shared order capacity.

#### InventoryParameters

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

#### TwoProductInventory

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
TwoProductInventory.horizon(self)
```

装饰器：`property`。

```text
TwoProductInventory.initial_state(self)
```

装饰器：`property`。

```text
TwoProductInventory.state_variables(self)
```

装饰器：`property`。

```text
TwoProductInventory.decision_variables(self)
```

装饰器：`property`。

```text
TwoProductInventory.is_feasible_action(self, period, state, action)
```

```text
TwoProductInventory.feasible_actions(self, period, state)
```

```text
TwoProductInventory.outcomes(self, period, state, action)
```

```text
TwoProductInventory.transition(self, period, state, action, demand)
```

```text
TwoProductInventory.stage_cost(self, period, state, action, demand)
```

```text
TwoProductInventory.terminal_cost(self, state)
```

```text
TwoProductInventory.configuration(self)
```

```text
TwoProductInventory.describe(self)
```

```text
create_inventory(spec)
```

### or_discovery.proof_execution.backends

[源码](../src/or_discovery/proof_execution/backends.py)

Audited upstream interfaces and a local file bridge, never a native runner.

```text
capabilities(backend)
```

```text
reject_native_execution(backend)
```

### or_discovery.proof_execution.cli

[源码](../src/or_discovery/proof_execution/cli.py)

M4.6 entry point; no M4.5 command or package is modified.

```text
parser()
```

```text
main(argv=None)
```

### or_discovery.proof_execution.config

[源码](../src/or_discovery/proof_execution/config.py)

M4.6 limits, read centrally; no credentials are needed or forwarded.

#### ExecutionSettings

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
load_settings(*, environ=None, env_file=Path('.env'))
```

### or_discovery.proof_execution.service

[源码](../src/or_discovery/proof_execution/service.py)

Automatic file collection followed by the unchanged M4.5 Lean authority.

#### ProofExecutionService

类；构造与方法如下。

```text
ProofExecutionService.__init__(self, settings=None)
```

```text
ProofExecutionService.dispatch(self, package, backend, output_root, *, allow_test_fixture=False)
```

```text
ProofExecutionService.receive(self, job, proof, *, allow_test_fixture=False)
```

```text
ProofExecutionService.collect(self, job, environment, *, wait_seconds=0, allow_test_fixture=False)
```

```text
ProofExecutionService.run(self, package, backend, proof, output_root, environment, *, allow_test_fixture=False)
```

```text
check_attestation(attempt, request, package, response)
```

### or_discovery.proof_execution.transport

[源码](../src/or_discovery/proof_execution/transport.py)

Exclusive local spool: immutable requests and proof files, explicit completion markers.

Hashes bind a response to one job and detect edits; they are not signatures.
Workers never confer proof authority. Only the independent Lean verifier can.

```text
digest(raw)
```

```text
seal(record)
```

```text
checked_record(raw, keys, record_type)
```

```text
read_policy(root, settings)
```

```text
binding(package)
```

```text
require_fixture_permission(package, allowed)
```

```text
render_handoff(package, job_id, backend)
```

```text
dispatch(package_path, backend, output_root, *, allow_test_fixture=False, settings=None)
```

```text
load_job(job_path, *, allow_test_fixture=False, settings=None)
```

```text
publish_proof(job_path, proof_path, *, allow_test_fixture=False, settings=None)
```

```text
read_response(root, request, package, settings)
```

### or_discovery.proof_preparation.attestation

[源码](../src/or_discovery/proof_preparation/attestation.py)

Read-only validation of immutable attestation artifacts and associated logs.

```text
show_attestation(path)
```

### or_discovery.proof_preparation.backends

[源码](../src/or_discovery/proof_preparation/backends.py)

Internal backend protocol. External agents are never proof authorities.

#### ProofBackend

基类：`Protocol`。

```text
ProofBackend.capabilities(self)
```

```text
ProofBackend.prepare_request(self, proof_package)
```

```text
ProofBackend.submit(self, request)
```

```text
ProofBackend.collect_result(self, submission)
```

#### DanusAdapter

基类：`_ManualAdapter`。

#### ArchonAdapter

基类：`_ManualAdapter`。

#### FakeProofBackend

类；构造与方法如下。

```text
FakeProofBackend.__init__(self, output_root)
```

```text
FakeProofBackend.capabilities(self)
```

```text
FakeProofBackend.prepare_request(self, proof_package)
```

```text
FakeProofBackend.submit(self, request)
```

```text
FakeProofBackend.collect_result(self, submission)
```

### or_discovery.proof_preparation.cli

[源码](../src/or_discovery/proof_preparation/cli.py)

Independent CLI; frozen root and conjecture CLIs remain unchanged.

```text
parser()
```

```text
main(argv=None)
```

### or_discovery.proof_preparation.environment

[源码](../src/or_discovery/proof_preparation/environment.py)

Explicit pinned core-Lean environment. No downloads, elan, arbitrary Lake files or plugins.

#### LeanEnvironment

类；构造与方法如下。

```text
LeanEnvironment.__init__(self, configuration)
```

```text
LeanEnvironment.validate(self)
```

```text
sha(path)
```

```text
environment_state(toolchain, project)
```

```text
initialize_environment(toolchain, project, version)
```

Only creates an empty local test environment using an already installed direct Lake binary.

### or_discovery.proof_preparation.lean_backend

[源码](../src/or_discovery/proof_preparation/lean_backend.py)

Exact restricted AST -> Lean proposition definitions; no generated proof holes.

#### LeanBackend

类；构造与方法如下。

```text
LeanBackend.capabilities(self)
```

```text
LeanBackend.translate(self, obligation, symbol_catalog=None)
```

### or_discovery.proof_preparation.models

[源码](../src/or_discovery/proof_preparation/models.py)

Strict, versioned M4.5 contracts; no numerical evidence upgrades.

#### PreparationError

基类：`ValueError`。

```text
PreparationError.__init__(self, code, status='unsupported')
```

#### ProofObligation

基类：`_Contract`。

#### FormalVerificationAttestation

基类：`_Contract`。

```text
rehash(record)
```

```text
read(path)
```

```text
record_ref(record)
```

```text
validate_candidate(candidate)
```

```text
validate_obligation(record)
```

```text
validate_attestation(record)
```

### or_discovery.proof_preparation.obligations

[源码](../src/or_discovery/proof_preparation/obligations.py)

Backend-neutral proof obligations, exact AST and explicit numerical taint.

#### ProofObligationBuilder

类；构造与方法如下。

```text
ProofObligationBuilder.build(self, candidate, snapshot, readiness)
```

```text
typed_nodes(ast, sources, catalog)
```

### or_discovery.proof_preparation.packages

[源码](../src/or_discovery/proof_preparation/packages.py)

Exclusive, fully hashed proof packages tied to live handoff authorization.

```text
authorization_snapshot(obligation)
```

```text
export_package(obligation, output_root)
```

```text
load_package(path, *, check_authorization=True)
```

### or_discovery.proof_preparation.process

[源码](../src/or_discovery/proof_preparation/process.py)

Bounded direct subprocesses with a minimal, secret-free environment.

```text
sterile_environment(executable, temporary_directory)
```

```text
run_bounded(executable, arguments, *, cwd, log_path, timeout=30, max_output_bytes=2 * 1024 * 1024)
```

### or_discovery.proof_preparation.readiness

[源码](../src/or_discovery/proof_preparation/readiness.py)

Strict proof-handoff permission and source-consistency gate; never writes M4.4.

#### ProofReadinessValidator

类；构造与方法如下。

```text
ProofReadinessValidator.__init__(self, registry)
```

```text
ProofReadinessValidator.inspect(self, project_id, conjecture_id, version)
```

```text
ProofReadinessValidator.validate(self, candidate, registry, evidence)
```

```text
checked_leaf_count(evaluation)
```

Count actual certificate leaves; empty quantified domains contribute zero.

```text
symbol_catalog(candidate)
```

```text
authorization_fingerprint(snapshot)
```

### or_discovery.proof_preparation.registry

[源码](../src/or_discovery/proof_preparation/registry.py)

Read-only views over actual M4.4 registries and explicitly isolated fixtures.

#### SnapshotRegistry

类；构造与方法如下。

```text
SnapshotRegistry.__init__(self, path, *, allow_test_fixture=False)
```

```text
SnapshotRegistry.snapshot(self, project, cid, version)
```

#### ExistingRegistry

类；构造与方法如下。

```text
ExistingRegistry.__init__(self, root, *, search_run=None)
```

```text
ExistingRegistry.snapshot(self, project, cid, version)
```

### or_discovery.proof_preparation.service

[源码](../src/or_discovery/proof_preparation/service.py)

Thin preparation coordinator. Blocked candidates produce diagnostics only.

#### ProofPreparationService

类；构造与方法如下。

```text
ProofPreparationService.__init__(self, registry)
```

```text
ProofPreparationService.prepare(self, project_id, conjecture_id, version, output_root)
```

### or_discovery.proof_preparation.symbols

[源码](../src/or_discovery/proof_preparation/symbols.py)

Read-only definition provenance. Numerical Python is never a Lean definition.

#### MathematicalDefinitionResolver

类；构造与方法如下。

```text
MathematicalDefinitionResolver.__init__(self, *, source_records=None, graph_store=None)
```

```text
MathematicalDefinitionResolver.resolve_function(self, function_id, model_scope)
```

```text
MathematicalDefinitionResolver.resolve_definition(self, definition_ref, project_id)
```

```text
MathematicalDefinitionResolver.resolve_theorem(self, theorem_ref, project_id, *, snapshot_id)
```

### or_discovery.proof_preparation.verification

[源码](../src/or_discovery/proof_preparation/verification.py)

Independent Lean checking, with closed proof grammar and native axiom inspection.

Only this local, pinned Lean invocation can issue an attestation. No backend claim,
injected runner, JSON success flag or string 'proof found' can do so.

#### ProofVerifier

类；构造与方法如下。

```text
ProofVerifier.__init__(self, environment)
```

```text
ProofVerifier.verify(self, package_path, proof_path, output_root, *, timeout=30)
```

```text
parse_proof(source, task)
```

```text
check_kernel_output(output, theorem, goal, exit_code)
```

### or_discovery.records

[源码](../src/or_discovery/records.py)

Self-contained, versioned research records with exclusive JSON saving.

#### ResearchRecord

类；构造与方法如下。

字段结构见[数据契约](data-contracts.md)的同名完整模块项。

```text
ResearchRecord.to_dict(self) -> dict[str, Any]
```

```text
ResearchRecord.from_dict(cls, data: object) -> ResearchRecord
```

装饰器：`classmethod`。

```text
save_record(path: str | Path, record: ResearchRecord) -> Path
```

```text
read_record(path: str | Path) -> ResearchRecord
```

### or_discovery.research

[源码](../src/or_discovery/research.py)

Additive research CLI: python -m or_discovery.research run/show.

```text
main(argv: Sequence[str] | None=None) -> int
```

### or_discovery.research_agent

[源码](../src/or_discovery/research_agent.py)

A sequential multi-turn research controller using existing LLM adapters.

#### ResearchAgent

类；构造与方法如下。

```text
ResearchAgent.__init__(self, memory: ResearchMemory, *, adapter: LLMAdapter | None=None, settings: Settings | None=None, context_builder: ResearchContextBuilder | None=None, critic: ResearchCritic | None=None) -> None
```

```text
ResearchAgent.ask(self, session_id: str, question: str, *, project_id: str | None=None) -> ResearchTurn
```

### or_discovery.research_context

[源码](../src/or_discovery/research_context.py)

Project evidence and session history under one final-message character cap.

#### ResearchContextBuilder

类；构造与方法如下。

```text
ResearchContextBuilder.__init__(self, budget: ContextBudget | None=None, *, registry: LibraryRegistry | None=None) -> None
```

```text
ResearchContextBuilder.build(self, session: ResearchSession, question: str, *, history: Sequence[ResearchTurn]=(), experiments: Sequence[ExperimentRecord]=()) -> ResearchContext
```

### or_discovery.research_critic

[源码](../src/or_discovery/research_critic.py)

Deterministic answer/evidence checks; never a mathematical proof checker.

#### ResearchCritic

类；构造与方法如下。

```text
ResearchCritic.evaluate(self, response: LLMResponse | str, context: ResearchContext) -> Critique
```

### or_discovery.research_memory

[源码](../src/or_discovery/research_memory.py)

Project-isolated, append-only sessions, turns and experiment records.

#### SessionBusy

基类：`ORDiscoveryError`。

#### ResearchMemory

类；构造与方法如下。

```text
ResearchMemory.__init__(self, root: str | Path='.or-discovery/research-memory') -> None
```

```text
ResearchMemory.create_session(self, project: ResearchProject, *, papers: Sequence[str | Path]=(), research_records: Sequence[str | Path]=(), libraries: Sequence[LibraryReference | str]=(), registry_path: str | Path | None=None, session_id: str | None=None) -> ResearchSession
```

```text
ResearchMemory.load_session(self, session_id: str, *, project_id: str | None=None) -> ResearchSession
```

```text
ResearchMemory.sessions(self, *, project_id: str | None=None) -> list[ResearchSession]
```

```text
ResearchMemory.session_lock(self, session_id: str) -> Iterator[None]
```

装饰器：`contextmanager`。

```text
ResearchMemory.turn_path(self, session_id: str, sequence: int) -> Path
```

```text
ResearchMemory.turns(self, session_id: str) -> list[ResearchTurn]
```

```text
ResearchMemory.save_turn(self, turn: ResearchTurn) -> ResearchTurn
```

```text
ResearchMemory.save_experiment(self, session_id: str, *, hypothesis: str, method: str, parameters: dict[str, Any], metrics: dict[str, Any], result: str, limitations: list[str], seed: int | None=None, research_record: str | Path | None=None, experiment_id: str | None=None) -> ExperimentRecord
```

```text
ResearchMemory.experiments(self, session_id: str) -> list[ExperimentRecord]
```

```text
ResearchMemory.get_experiment(self, session_id: str, experiment_id: str) -> ExperimentRecord
```

### or_discovery.storage

[源码](../src/or_discovery/storage.py)

JSON persistence with exclusive creation: existing outputs are preserved.

```text
write_json_new(path: str | Path, payload: dict[str, Any]) -> Path
```

```text
read_project(path: str | Path) -> ResearchProject
```

### or_discovery.workflow

[源码](../src/or_discovery/workflow.py)

A small sequential CSV -> statistics -> Mock LLM -> research record flow.

```text
run_research(csv_path: str | Path, *, question: str, output: str | Path, project_name: str | None=None, project: ResearchProject | None=None, description: str='', encoding: str='utf-8-sig', delimiter: str=',', settings: Settings | None=None) -> ResearchRecord
```

Complete and save one offline research run; never modify its inputs.

An existing project is cloned into the saved record. Reusing an unchanged
dataset keeps its ID. A different version of the same source needs a new
project. Failed runs do not create a completed record.

