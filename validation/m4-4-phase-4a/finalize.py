"""Finalize once, after full regression: known frozen paths + this new tree only."""
import json
from pathlib import Path
import re
import sys

from or_discovery.conjectures import validation as v
from or_discovery.conjectures.counterexample_search.storage import verify_run
from or_discovery.storage import write_json_new

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent


def load(path): return json.loads(Path(path).read_text(encoding='utf-8'))


def test_result(path):
    text=path.read_text(encoding='utf-8-sig')
    match=re.search(r'Ran (\d+) tests in ([\d.]+)s',text)
    if not match or not re.search(r'^OK(?: \(skipped=\d+\))?\s*$',text,re.M): raise AssertionError('Tests incomplete or failed')
    total=int(match[1]); skipped=re.search(r'^OK \(skipped=(\d+)\)',text,re.M)
    skipped=int(skipped[1]) if skipped else 0
    return {'total':total,'passed':total-skipped,'skipped':skipped,'failed':0,'seconds':float(match[2]),
        'log':str(path),'log_sha256':v.file_sha256(path)}


def main():
    if (ROOT/'M4_4_PHASE_4A_IMPLEMENTATION.md').exists() or (OUT/'verification.json').exists():
        raise FileExistsError('Phase 4A delivery already exists; never overwrite it.')
    baseline=test_result(OUT/'baseline-tests.log'); final=test_result(OUT/'final-tests-validated.log')
    new_count=final['total']-baseline['total']
    new_test_files=sorted((ROOT/'tests').glob('test_conjecture_search_*.py'))
    test_names=re.findall(r'^(test_\w+) \((test_conjecture_search_\w+\.[^)]+)\) \.\.\. ok\s*$',
        (OUT/'final-tests-validated.log').read_text(encoding='utf-8-sig'),re.M)
    assert len(test_names)==new_count and new_count>0
    accepted=load(OUT/'final-acceptance/acceptance.json'); saved=[]; all_witnesses=[]
    implementation={p.name:v.file_sha256(p) for p in sorted((ROOT/'src/or_discovery/conjectures/counterexample_search').glob('*.py'))}
    for row in accepted['search_runs']:
        integrity=verify_run(row['run_path']); assert integrity['valid'],integrity
        run=load(row['run_path'])
        assert run['source_hashes']['search_implementation']==implementation
        saved.append({**row,'artifact_integrity':integrity,'search_domain_hash':run['search_domain_hash'],
            'search_spec_hash':run['search_spec_hash'],'result_hash':run['result_hash'],
            'determinism_fingerprint':run['payload']['determinism_fingerprint']})
        all_witnesses.extend(load(ref['path']) for ref in run['payload']['witness_refs'])
    primary=[row for row in saved if row['purpose']=='primary_historical_diagnostic']
    frozen=load(OUT/'frozen-files-before.json')['files']; observed={}; changed=[]; missing=[]
    # The single final frozen-byte check, over explicit previous manifest entries.
    for relative,expected in frozen.items():
        path=ROOT/relative
        if not path.is_file(): missing.append(relative); observed[relative]=None
        else:
            observed[relative]=v.file_sha256(path)
            if observed[relative]!=expected: changed.append(relative)
    freeze={'count':len(frozen),'all_unchanged':not changed and not missing,'changed':changed,'missing':missing,
        'expected':frozen,'observed':observed}
    write_json_new(OUT/'frozen-file-check.json',freeze)
    assert freeze['all_unchanged'],{'changed':changed,'missing':missing}
    package=ROOT/'src/or_discovery/conjectures/counterexample_search'
    code_files=[*sorted(package.glob('*.py')),ROOT/'src/or_discovery/conjectures/search.py',*new_test_files]
    source_hashes={str(p.relative_to(ROOT)).replace('\\','/'):v.file_sha256(p) for p in code_files}
    model_hashes=sorted({row['model_hash'] for row in saved})
    table='\n'.join(f"| {row['case']} | `{row['candidate_id']}` | `{row['run_id']}` | {row['violations'][0]['left']} > {row['violations'][0]['right']} |"
        for row in primary)
    mono_run=Path(primary[0]['run_path']).relative_to(ROOT).as_posix()
    code_list='\n'.join(f'- `{p.relative_to(ROOT).as_posix()}`' for p in code_files)
    report=f'''# OR-Discovery M4.4 Phase 4A 实施结果

已完成确定性有限域数值反例搜索；只新增代码、测试和隔离验收产物。没有修改候选正文、版本、Phase 3 审核结论或旧模块，也未开始 Phase 4B。

## 实际新增文件

{code_list}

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
{table}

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
  --run {mono_run}
.venv/Scripts/python.exe -m or_discovery.conjectures.search show `
  --run {mono_run}
```

`show --witness <path>` 查看完整反例及 verification；`show --audit <path>` 查看审计。`verify` 仅检查已存产物的哈希、类型和范围，不再求解、不授予证明状态。run 正常数值结果退出 0，未决/unsupported/stale/failed 或路径冲突退出 2。原根 CLI 没有修改。

## 验证结果

- 基线：{baseline['total']} 项，{baseline['passed']} 通过、{baseline['skipped']} 项原有可选依赖跳过（{baseline['seconds']}s）。
- 新增 {new_count} 项 unittest，全部通过。TDD 初始缺模块失败与缺验证字段/CLI 失败均保留日志，定向测试及真实 DP 集成随后通过。
- 首次完整回归 593 项通过后，输入复查发现 Int/Rational 覆盖域接受浮点赋值的类型边界，已新增拒绝与精确有理数恢复测试再修复。整数域只接收整数；有理数覆盖域使用整数或 exact_rational 分子/分母对象，不能暗中转换 float。
- 最终代码完整回归：{final['total']} 项，{final['passed']} 通过、{final['skipped']} 项原有可选依赖跳过，0 失败（{final['seconds']}s），日志 `final-tests-validated.log`。该修复使最终回归多运行一次，历史日志 `final-tests.log` 保留未覆盖。
- 最终真实模型/CLI 产物位于 `final-acceptance/`，含两案例和一次确定性重复；修复前的三份运行也原样保留，机器验收计数仅统计最终三份运行。
- CLI run/verify/show、重复运行、根模块/控制台入口、旧 Phase 1 和 Phase 3 入口均实际执行通过；失败预算、撤销授权、source stale、浮点边界、量词、动作平局、输出冲突和产物篡改均有测试。
- {len(frozen)} 个既有文件哈希全部保持一致（复用 Phase 3 冻结清单与其显式新增列表；不含虚拟环境和缓存）。详见 `frozen-file-check.json`。没有扫描整个仓库或全部历史性质报告。

## 限制与停止点

目前支持现有双产品独立随机需求库存模型、单个固定源配置，以及显式有限参数枚举。多个不同固定模型绑定、安全 catalog 未登记的状态转移/目标函数符号、任意 LaTeX、无限/连续域、无语义的 stencil 扩展均不支持；不猜测或修复候选正文。当前 AST 把性质写成已列 stencil 的有限公式，因此参数扩展只能重算这些已声明公式，不能宣称检验了新模型的所有状态。

结果是 IEEE-754 数值证据，没有认证误差界。`witness_validated` 不等于数学证明，`no_counterexample_in_tested_domain` 不表示猜想为真；所有 formal_verification 均为 false。没有创建 Theorem、Lean 导出、猜想新版本或 Phase 4B 修订。Phase 4A 到此停止，等待审查。
'''
    report_path=ROOT/'M4_4_PHASE_4A_IMPLEMENTATION.md'
    with report_path.open('x',encoding='utf-8',newline='\n') as stream: stream.write(report)
    additions=[*code_files,report_path,*sorted(OUT.rglob('*'))]
    additions=sorted({p.relative_to(ROOT).as_posix() for p in additions if p.is_file() and '__pycache__' not in p.parts})
    additions.append('validation/m4-4-phase-4a/verification.json')
    result={'status':'completed_phase_4a','python_version':sys.version.split()[0],
        'baseline_tests':baseline,'final_tests':final,'new_tests':{'total':new_count,'passed':new_count,'test_names':test_names},
        'search_runs':saved,'witnesses_found':len(all_witnesses),
        'witnesses_validated':sum(w['payload']['status']=='validated_numerical_witness' for w in all_witnesses),
        'unique_historical_witnesses':2,'original_conjecture_new_witnesses':0,
        'incomplete_searches':sum(r['search_status']=='inconclusive' for r in saved),
        'unsupported_cases':sum(r['search_status']=='unsupported' for r in saved),
        'count_scope':'Three saved real-model runs including one determinism repeat; boundary/unsupported cases additionally exercised in temporary unittest outputs.',
        'source_hashes':source_hashes,'model_hashes':model_hashes,
        'frozen_file_hashes':{'count':len(frozen),'all_unchanged':True,'changed':[],'missing':[],
            'manifest_path':str(OUT/'frozen-files-before.json'),'result_path':str(OUT/'frozen-file-check.json'),
            'result_sha256':v.file_sha256(OUT/'frozen-file-check.json')},
        'determinism':accepted['determinism'],'cli_checks_passed':True,'candidate_projections_unchanged':accepted['candidates_unchanged'],
        'added_files':additions,'modified_files':[],'deleted_files':[],'new_dependencies':[],
        'formal_verification':False,'real_api_calls':0,'theorems_created':0,'phase_4b_started':False,
        'implementation_report':str(report_path),'report_sha256':v.file_sha256(report_path)}
    write_json_new(OUT/'verification.json',result)
    print(json.dumps({'status':result['status'],'baseline':baseline,'final':final,'new_tests':new_count,
        'saved_runs':len(saved),'unique_historical_witnesses':2,'new_original_witnesses':0,
        'frozen_files_unchanged':len(frozen),'report':str(report_path)},ensure_ascii=False,indent=2))


if __name__=='__main__': main()
