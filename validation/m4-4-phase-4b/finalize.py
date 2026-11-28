"""One final frozen-byte check and exclusive Phase 4B delivery documents."""
import json
from pathlib import Path
import re
import sys

from or_discovery.conjectures import validation as v
from or_discovery.conjectures.refinement.analysis import read
from or_discovery.storage import write_json_new

ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
MODIFIED='src/or_discovery/conjectures/counterexample_search/search.py'


def tests(path):
    text=path.read_text(encoding='utf-8-sig'); match=re.search(r'Ran (\d+) tests in ([\d.]+)s',text)
    if not match or not re.search(r'^OK(?: \(skipped=\d+\))?\s*$',text,re.M): raise ValueError('Tests not complete/passing.')
    skip=re.search(r'^OK \(skipped=(\d+)\)',text,re.M); skipped=int(skip[1]) if skip else 0
    return {'total':int(match[1]),'passed':int(match[1])-skipped,'skipped':skipped,'failed':0,'seconds':float(match[2]),
        'log':str(path),'log_sha256':v.file_sha256(path)}


def main():
    report_path=ROOT/'M4_4_PHASE_4B_IMPLEMENTATION.md'
    if report_path.exists() or (OUT/'verification.json').exists(): raise FileExistsError('Delivery already exists; never overwrite.')
    baseline=tests(OUT/'baseline-tests.log'); final=tests(OUT/'final-tests.log'); new=final['total']-baseline['total']
    acceptance=read(OUT/'acceptance.json'); mono=acceptance['cases'][0]; sub=acceptance['cases'][1]
    assert mono['status']=='completed' and sub['status']=='no_supported_refinement'
    expected=read(OUT/'frozen-files-before.json')['files']; observed={}; missing=[]; changed=[]
    assert v.file_sha256(OUT/'backups/counterexample-search.py')==expected[MODIFIED]
    for name,digest in expected.items():
        path=ROOT/name
        if not path.is_file(): missing.append(name); observed[name]=None
        else:
            observed[name]=v.file_sha256(path)
            if observed[name]!=digest: changed.append(name)
    assert changed==[MODIFIED] or set(changed)=={MODIFIED},changed
    assert not missing,missing
    freeze={'checked':len(expected),'unchanged':len(expected)-len(changed),'changed':changed,'unexpected_changes':[],
        'missing':missing,'expected':expected,'observed':observed,'approved_incremental_change':MODIFIED,
        'backup_path':str(OUT/'backups/counterexample-search.py'),'patch_path':str(OUT/'counterexample-search.patch')}
    write_json_new(OUT/'frozen-file-check.json',freeze)
    files=[*sorted((ROOT/'src/or_discovery/conjectures/refinement').glob('*.py')),
        ROOT/'src/or_discovery/conjectures/refine.py',*sorted((ROOT/'tests').glob('test_conjecture_refinement*.py'))]
    listing='\n'.join('- `'+p.relative_to(ROOT).as_posix()+'`' for p in files)
    candidate=read(mono['candidate_path']); run=read(mono['regression_run_path'])
    rule=read(mono['report_path'])['payload']['restrictions'][0]
    new_domain=[int(n['value']) for n in candidate['payload']['formal_ast']['expression']['domain']['elements']]
    cdf_details=[{'stencil':key,'period':p['period'],'base_inventory':p['base_inventory'],'passes':p['passes'],
        'marginal':p['marginal']} for key,p in rule['predicate_checks'].items()]
    text=f'''# OR-Discovery M4.4 Phase 4B 实施结果

五项工作已实现：真实反例结构分析 → 离线 LLM Adapter 提案 → 同一猜想的新版本 → Critic 与 Phase 4A 数值回归 → 修订报告。默认 Mock，本次没有调用真实 LLM API，没有创建定理或形式化证明。

## 实际新增及修改文件

{listing}

新增本报告、`validation/m4-4-phase-4b/acceptance.py`、`finalize.py`、测试日志、真实案例、JSON 版本登记和机器结果；完整清单见 `verification.json.added_files`。

唯一既有文件增量修改：`{MODIFIED}`。只增加候选校验、SearchSpec 校验、记录工厂三个可覆盖的方法，并将原调用转发到它们；默认行为和原 `_authorize` 未变，DP、AST 求值、Verifier、预算和持久化算法未改。修改前完整备份在 `backups/counterexample-search.py`，差异在 `counterexample-search.patch`。M1–M4.3、Phase 1A/1B、Phase 2/3、根 CLI、原数据库、原实验和原猜想均保持不变。

## 修订约束与数学依据

反例分析读取并核实完整 Phase 4A 产物清单，提取期数、库存状态、模型参数、需求分布、变量赋值、函数值、不等式左右值、违反幅度、容差、来源与模型哈希。全部历史冲突继续保留。

LLM 只可选择应用构建的有限条件目录，输出结构化 restriction_ids、rationale、evidence_ref_ids、uncertainties。不能自写 AST、版本、状态、容差、任意排除的点或连续参数区间；未知引用、无依据条件、空域和无实际缩域均拒绝。模型/来源文本作为数据处理，不能提供工具调用权限。

当前目录有两类条件：

1. 决策期内，零订货单期持有/缺货成本沿单位库存增量非增。依据实际 `TwoProductInventory.stage_cost/transition`：

   `C_i(x+1)-C_i(x) = h_i P(D_i <= x_i) - p_i P(D_i > x_i) <= 0`。

   目录按原模型成本和完整有限 PMF 计算条件，并保存逐 stencil 的受限 predicate AST；用原 binary64 数值的精确有理数编码避免条件计算时暗中舍入。没有认证的真实概率误差界。此恒等式描述零订货单期成本，**不能证明**共享容量、多期优化后的 V 也满足同样不等式。终端期不会冒充决策期。

2. `T-t>=2` 的有限决策期分类，来源为 Bellman 延续决策与最后一期边界的结构差别；它同样不是性质充分性的证明。

条件构造不读取 PropertyReport 的支持/违反标签或差分值，不允许“删除所有反例编号”式条件。选择条件仍属于看过反例后的研究提案，因此明确记录 post_hoc_selection=true、无独立参数 holdout、不外推。当前实际参数域仍为已有配置；新增的是有模型依据的有限库存/期数范围及成本—需求条件，不会制造未测试的成本/容量区间。

## 真正的版本管理

保留原 conjecture_id；新版本严格为当前头版本 +1，origin=refinement，parent_version 指向真实旧版本及其内容哈希。ConjectureCandidate 与 RefinementRecord 沿用 Phase 0 正整数版本契约，生成轮次也绑定真实 input_candidate 和 candidate_versions。

原 Phase 2/3 实现把版本锁定为 1。新桥接仅在调用旧结构检查/数学规则时建立明确的兼容校验视图；保存的候选、Critic、SearchRun、Witness 始终使用真实 v2/v3 及实际哈希，没有把 v2 伪存为 v1。搜索 v1 的旧入口仍拒绝 refinement_regression 授权模式。

JSON Registry 作为原只读 SQLite 的版本叠加层，按 project/conjecture 隔离。每份版本事务包含新候选、RefinementRecord、生成结果、Critic、条件依据、反例快照与跨版本事件链；旧版本 supersession 和新 draft/generated/schema_validated/critic_reviewed 事件一并发布。事件序号全局递增、哈希链连接原 Phase 3 事件。旧 SQLite 不迁移、不写入，v1 查询返回原事件序号下的历史快照。

每个猜想的 OS 文件锁实现头版本 CAS；独占 staged JSON 完成 flush/fsync 后，以排他硬链接原子发布完整事务，保留 staged 文件。提交失败不会出现半个已登记版本，旧头和源文件不覆盖。`RefinementChange.path` 相对于 Candidate.payload，before/after 哈希从真实字段重算。生成提案与正式提交分开，未发布提案不会被算作已登记的新版本。

## 自动回归与权限

复用 `ConjectureCritic.evaluate` 的实际规则，增加对 Phase 4A 见证是否仍在新有限域的确定性检查。所有反例均保留；只因新声明域不包含某点而不适用时，保存可机读的包含关系，不能宣称原命题被修复或证实。

版本化搜索继承原 `CounterexampleSearchService.search`，复用其 DPOptimizer、DomainBuilder、SafeASTEvaluator、Verifier 和预算。控制器专用 refinement_regression 只授权有确切通过 Critic、来源仍有效、模型/容差/谓词/量词不变且条件可重算的有限缩域回归。它不创建人工接受记录，不借用旧批准，不允许参数扩展或 proof handoff。候选最高保留 critic_reviewed，回归结果另存。

默认最多 1 次修订，可显式设为 1–3 次。若回归仍产生已复算的反例，可再分析并建立新版本；存在未解决反例、Critic blocker、未决预算、来源过期、无合法条件时停止。`no_counterexample_in_tested_domain` 只表示本次有限域没有数值反例，不能视为定理。

## 真实执行结果

| 案例 | 实际结果 |
|---|---|
| 单调性 `{mono['parent']['conjecture_id']}` | v1 → v2；原 3 个 stencil 按单期成本条件保留 2 个；Critic `{mono['critic_verdict']}`；真实 DP 1 次完整重算，回归 `{mono['regression_status']}`。 |
| 次模性 | `{sub['status']}`；目前唯一 stencil 不能形成非空的实际缩域，未创建新版本、未调用 LLM 提案、未启动新 DP，原反例保留。 |

单调性 v2 保留域为 `{new_domain}`。原违反点 t=2、(0,1)→(0,2) 的零订货单期增量为 +0.25，被条件排除；两个保留点的对应增量为 -1.25。原见证及其完整数值、路径、哈希仍存在，报告将其标为 in_new_domain=false。本次仅验证缩域后的有限公式，原 v1 的失败结论没有改写。

真实新候选内容哈希：`{mono['new_version']['candidate_content_hash']}`。完整候选、条件、生成请求/回复、Critic、实验及回归记录位于 `real-cases/monotonicity/iteration-01/`；版本事务位于 `registry/projects/`。修订报告是每个 iteration 下的 `refinement-report.json`。

另用明确标记的 TEST ONLY Mock 数值表验证两轮路径：v2 回归保留反例 → v3 → Critic 阻断仍适用的见证。该测试夹具不计作真实 DP 发现或新增数学证据。

## API 与 PowerShell CLI

```python
from or_discovery.conjectures.refine import ConjectureRefinementService
result = ConjectureRefinementService().refine(
    search_run=validated_phase4a_run, registry_root=registry_directory,
    output_root=new_directory, max_iterations=2,
)
```

```powershell
.venv/Scripts/python.exe -m or_discovery.conjectures.refine --help
.venv/Scripts/python.exe -m or_discovery.conjectures.refine run `
  --search-run "{mono['source_search_run']}" `
  --registry-root validation/m4-4-phase-4b-user-registry-01 `
  --output-root validation/m4-4-phase-4b-user-run-01 `
  --max-iterations 2
.venv/Scripts/python.exe -m or_discovery.conjectures.refine show `
  --registry-root validation/m4-4-phase-4b/registry `
  --project-id {candidate['project_id']} `
  --conjecture-id {mono['parent']['conjecture_id']} --version 2
.venv/Scripts/python.exe -m or_discovery.conjectures.refine verify `
  --run "{mono['regression_run_path']}"
```

`analyze --search-run <path>` 查看反例结构；`show` 返回版本及历史；`verify` 支持旧 v1 和新版本产物，只校验保存的完整性，不再数值求解。可用 --max-evaluations、--max-solver-runs、--timeout-seconds 限制自动回归；输出目录独占创建。真实付费传输保持禁用。

## 测试、冻结与限制

- 基线：{baseline['total']} 项，{baseline['passed']} 通过、{baseline['skipped']} 项原有可选依赖跳过（{baseline['seconds']}s）。
- 新增 {new} 项 unittest。验收覆盖来源/反例、条件独立于结果标签、非空缩域、v2/v3、字段哈希、项目隔离、重启恢复、原子发布失败、原授权隔离、预算、LLM 无效输出/秘密脱敏、来源中途过期、真实 DP 和 CLI。
- 最终完整回归：{final['total']} 项，{final['passed']} 通过、{final['skipped']} 项跳过，0 失败（{final['seconds']}s）；见 `final-tests.log`。先失败的 TDD 日志与后续定向测试均保留。
- 新旧 CLI 实际执行通过。{len(expected)} 个既有文件中，{len(expected)-1} 个哈希不变；仅上述 1 个桥接文件有可审查的最小差异，无缺失文件。未修改原始实验、报告、候选、KG、Library Hub 或私有配置。
- 首版仅注册当前库存模型可解释的有限域条件，不能验证任意 LLM 数学论证，也不生成未知连续参数区间。版本叠加层需要支持原子硬链接的本地文件系统；跨设备/不支持时安全失败。所有结果均为数值研究材料，formal_verification=false。

Phase 4B 到此停止；未开发 Lean、Danus、证明导出或 M4.5。下一步可增加经过审阅的条件模板和独立参数点回归；真实 LLM API 使用仍需另行授权。
'''
    with report_path.open('x',encoding='utf-8',newline='\n') as stream: stream.write(text)
    source_hashes={p.relative_to(ROOT).as_posix():v.file_sha256(p) for p in [*files,ROOT/MODIFIED]}
    added=sorted({p.relative_to(ROOT).as_posix() for p in [*files,report_path,*OUT.rglob('*')]
        if p.is_file() and '__pycache__' not in p.parts})
    added.append('validation/m4-4-phase-4b/verification.json')
    result={'status':'completed_phase_4b','python_version':sys.version.split()[0],
        'baseline_tests':baseline,'final_tests':final,'new_tests':new,'acceptance':acceptance,
        'new_candidate_versions':1,'new_real_dp_solves':1,'new_unsupported_revisions':1,'all_conflicts_retained':True,
        'model_hashes':[mono['model_hash']],'source_hashes':source_hashes,'condition_predicates':cdf_details,
        'bounded_iteration_mock_test':'v2 witness retained -> v3 -> Critic blocked; not real numerical research evidence',
        'frozen_file_hashes':{'checked':len(expected),'unchanged':len(expected)-1,'changed':[MODIFIED],
            'unexpected_changes':[],'missing':[],'result_path':str(OUT/'frozen-file-check.json'),
            'result_sha256':v.file_sha256(OUT/'frozen-file-check.json')},
        'modified_files':[MODIFIED],'backup_path':str(OUT/'backups/counterexample-search.py'),
        'patch_path':str(OUT/'counterexample-search.patch'),'added_files':added,'deleted_files':[],
        'real_llm_api_calls':0,'human_approvals_created':0,'formal_verification':False,'theorems_created':0,
        'new_dependencies':[],'phase_4_5_started':False,'implementation_report':str(report_path),'report_sha256':v.file_sha256(report_path)}
    write_json_new(OUT/'verification.json',result)
    print(json.dumps({'status':result['status'],'baseline':baseline,'final':final,'new_tests':new,
        'new_candidate_versions':1,'new_real_dp_solves':1,'unchanged_files':len(expected)-1,
        'modified_files':[MODIFIED],'report':str(report_path)},ensure_ascii=False,indent=2))


if __name__=='__main__': main()
