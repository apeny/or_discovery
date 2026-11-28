"""One frozen-file check using existing manifests, not repository discovery."""
import ast
import hashlib
import json
from pathlib import Path
import re

from or_discovery.conjectures.patterns import source_hash
from or_discovery.storage import write_json_new

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
PREVIOUS=ROOT/'validation/m4-4-phase-1a'


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def test_result(name):
    path=OUT/name
    text=path.read_text(encoding='utf-8-sig')
    match=re.search(r'Ran (\d+) tests in ([0-9.]+)s',text)
    assert match and '\nOK' in text and 'FAILED (' not in text,name
    skipped=re.search(r'OK \(skipped=(\d+)\)',text)
    skipped=int(skipped[1]) if skipped else 0
    return {'total':int(match[1]),'passed':int(match[1])-skipped,'skipped':skipped,
            'failures':0,'errors':0,'seconds':float(match[2]),'log':str(path),'log_sha256':sha(path)}


base=test_result('baseline-tests.log'); final=test_result('final-tests.log')
targeted=test_result('targeted-final.log')
assert base['total']==467 and base['skipped']==2
new_tests=sum(isinstance(n,ast.FunctionDef) and n.name.startswith('test_') for name in
    ('test_conjecture_patterns.py','test_conjecture_ast.py')
    for n in ast.walk(ast.parse((ROOT/'tests'/name).read_text(encoding='utf-8'))))
assert targeted['total']==new_tests and final['total']==467+new_tests and final['skipped']==2
acceptance=json.loads((OUT/'acceptance.json').read_text(encoding='utf-8'))
assert acceptance['status']=='passed'

# All earlier expected hashes come from the delivered Phase 1A manifests.
expected=json.loads((PREVIOUS/'baseline-files.json').read_text(encoding='utf-8'))['files']
expected.update(json.loads((PREVIOUS/'new-files.json').read_text(encoding='utf-8'))['files'])
cli='src/or_discovery/conjectures/cli.py'
assert sha(OUT/'cli.py.before')==expected[cli]
missing=[]; changes=[]; unchanged=0
for name,before in expected.items():
    path=ROOT/name
    if not path.is_file(): missing.append(name); continue
    after=sha(path)
    if after!=before: changes.append({'path':name,'before_sha256':before,'after_sha256':after})
    else: unchanged+=1
assert not missing and [c['path'] for c in changes]==[cli],(missing,changes)
assert (OUT/'cli.patch').is_file()
freeze={'status':'passed','checked_existing_files':len(expected),'unchanged_files':unchanged,
        'allowed_incremental_changes':changes,'unexpected_changes':[],'missing_files':missing,
        'cli_backup':str(OUT/'cli.py.before'),'cli_patch':str(OUT/'cli.patch'),
        'scope':'Explicit Phase 1A baseline and new-file manifests, including five Phase 0 documents, existing business code, tests, stored records and reference assets. No whole-repository discovery; private config/venv/cache/independent archives were excluded by the original manifests.'}
write_json_new(OUT/'freeze-verification.json',freeze)

current_source_hash=source_hash()
for case in acceptance['cases']:
    assert sha(case['bundle_path'])==case['bundle_file_sha256']
    record=json.loads(Path(case['pattern_path']).read_text(encoding='utf-8'))
    assert record['payload']['miner_source_hash']==current_source_hash

report=ROOT/'M4_4_PHASE_1B_IMPLEMENTATION.md'
lines=['**OR-Discovery M4.4 Phase 1B + 最小 1C 实施结果**','',
    '已完成确定性 Pattern Miner、受限 AST、独立 CLI 和不可变 JSON 验收产物；本轮停止，不进入 Phase 2。',
    '', '新增核心文件：`src/or_discovery/conjectures/property_mapping.py`、`ast.py`、`patterns.py`。',
    '新增测试：`tests/test_conjecture_patterns.py`、`tests/test_conjecture_ast.py`。',
    '必要增量仅修改独立 `src/or_discovery/conjectures/cli.py`；原字节备份和可审查差异为 `validation/m4-4-phase-1b/cli.py.before` 与 `cli.patch`。根 CLI、Phase 1A contracts/validation/evidence 和 M1–M4.3 均未改动。',
    '', '直接复用 EvidenceBundle、严格 JSON/Record 哈希校验、EvidenceClosureService.revalidate 和 SourcePolicy。矿工只接收已保存且通过 Phase 1A 复核的 Bundle；内存对象还必须给出 bundle_path，并与其文件一致。partial Bundle 不生成候选，缺失 coverage 输出审计问题，不把未知计数写成零。',
    '', '接口：`MathematicalPatternMiner().mine(bundle_or_path, config) -> list[PatternCandidate]`；`save(bundle_or_path, output_root, config)` 独占输出。config 只接受 bundle_path、varying_axes、approved_source_roots、experiments_roots。输出严格使用 `Record<"pattern_candidate", ...>`，包含冻结契约全部字段；fingerprint 是 payload 去掉 pattern_id 与 pattern_fingerprint 的 canonical SHA256。新 ID/时间不参与 fingerprint。',
    '', '| 模板 | 实际语义与边界 |','| --- | --- |',
    '| monotonicity | 明确 axis/direction，使用实际正步长，不补造单位邻点 |',
    '| discrete_convexity | 仅真实单位三点的坐标二阶差分 |',
    '| submodularity / supermodularity | 仅真实单位方格交叉差分，符号方向分别保留 |',
    '| threshold_structure | own_order、cross_substitution、cross_complement 的全部 epsilon 最优动作比较；不把线内存在选择诊断转换为全局 exists |',
    '| parameter_sensitivity | 明确 varying_axes 与原报告一致，仅保留真实已运行配置点；其余固定条件、来源和实际测试域仍需相同 |',
    '', 'unsupported：未知结构类型/缺失必要 metadata 不按公式字符串猜测；order_threshold 的不变性/歧义结构暂不转换 AST；严格最优集合不能冒充原 detector 的 epsilon 语义；派生需求矩轴的模型族映射暂不支持。几何不匹配、未知数值谓词、AST 超过当前 64 个子句或冻结深度/节点数上限时保留可追溯记录、formal_ast=null 和原因，不进入可生成列表。缺少可确定 coverage 时不生成 PatternCandidate。',
    '', 'AST 实现当前有限模板需要的 Constant、Variable、Tuple、FiniteSet、ForAll、Exists、算术、比较、逻辑、FunctionApplication、IndexedVariable 和 SetMembership。严格校验封闭字段、来源别名、固定函数签名、已保存调用域、类型、变量及量词作用域；不执行 AST。未用到的 Interval、符号参数等语法安全拒绝。观测小数保留来源和 observation_taint；Nat 相减提升 Int。epsilon=0 也保持 epsilon 集合标签。',
    '', '分组依据包含 model_hash（参数族仅在显式变化轴下例外）、原配置/需求、模型版本/假设、代码来源、solver、源容差及比较容差、axis/direction/mode、量词、期数角色和实际参与状态域。组内不同检查子集取真实 stencil 并集，AST 只量化这些列出的 stencil；不把 participating states 当作完整网格。多实验 sensitivity 切片保留原报告状态和逐实验行 lineage，同组相同报告按最强冲突状态归类。',
    '', '去重键固定为 experiment_model_period_state_stencil_tolerance。相同模型/配置/代码及完整结果哈希的复制或复现视为同一观测，保留全部实验、报告、行 Pointer 与反例 RefID。checked_stencil_count、participating_state_count、决策/终端计数和 tested_periods 按去重后真实行计算；不按报告数投票。missing 只用已知计数或完整缺失见证计算，重叠截断预览无法确定时拒绝该组。有限参数点不做区间外推或笛卡尔积。',
    '', '真实案例只读取用户指定两份 Phase 1A Bundle：',
    '', '| Bundle | PatternCandidate | 支持 / 冲突 / 混合 / 未决 | 差分检查 / 反例 Ref |',
    '| --- | --- | --- | --- |']
for case in acceptance['cases']:
    lines.append(f"| {case['bundle_id']} | {case['pattern_id']} | 0 / 1 / 0 / 0 | {case['coverage']['checked_stencil_count']} / {len(case['counterexample_ref_ids'])} |")
lines += ['', '两个主验收案例共 **2 个 PatternCandidate，0 支持、2 冲突、0 混合、0 未决**；均有 AST，没有 unsupported。另一次确定性重跑产生 1 个新 ID 的不可变产物，fingerprint 与原运行一致，不算新增独立发现。全部反例来自完整 difference_values RefID，保留第 21 项及以后反例的行为由 26 项 fixture 测试验证。',
    '', '真实产物位于 `validation/m4-4-phase-1b/real-cases/<monotonicity|submodularity>/patterns/`，各有 audits/pattern-mining-audit.json 和 verification.json。汇总验收为同阶段根目录 verification.json；逐命令实参、stdout/stderr 在 cli/。所有输入 Bundle 字节保持不变。默认 CLI 仅复核冻结快照，当前原件未重新授权读取，original_source_checks=not_requested、freshness=unavailable；不声称原件此刻 current。',
    '', 'PowerShell 示例（output-root 必须尚不存在）：', '','```powershell',
    ".\\.venv\\Scripts\\python.exe -m or_discovery.conjectures patterns mine `",
    "  --bundle '.\\validation\\m4-4-phase-1a\\real-cases\\monotonicity\\bundles\\9d271f42-799e-454c-a950-0086f429647e.json' `",
    "  --output-root '.\\my-new-pattern-output'",'```','',
    '敏感性报告另需重复 `--varying-axis capacity` 等显式轴。未知模板/coverage 问题返回 partial 和审计，CLI 退出 2；正常验收退出 0；目录碰撞退出 2 且不覆盖。旧 evidence 命令、根模块和控制台入口均已检查。',
    '', f"本轮只运行一次当前完整基线：{base['total']} 项，{base['passed']} 通过、{base['skipped']} 跳过，{base['seconds']} 秒。TDD 红灯和必要定向测试日志均保留；新增 {new_tests} 项定向测试全部通过。唯一一次最终完整 unittest：**{final['total']} 项，{final['passed']} 通过、{final['skipped']} 项原有 PDF/Parquet 可选测试跳过，0 失败/错误，{final['seconds']} 秒**。旧 CSV、Research Agent 多轮恢复、Library Hub、KG 和 Phase 1A 回归均包含在该次完整运行中。实际 CLI 共 7 条符合预期，包括两真实案例、一次重复运行和一次输出碰撞。",
    '', f"一次冻结核对读取既有清单中的 {len(expected)} 个文件：{unchanged} 个未变；唯一允许变化是上述独立 CLI，已验证备份等于原哈希；未授权变化和缺失均为 0。五份 Phase 0 文档、M1–M4.3、原报告/实验/Bundle、原测试和第三方参考源码保持原哈希。没有遍历全仓库或扫描全部报告；只对明示清单做最终哈希核对。",
    '', '最小契约适配：M4.3 实际反例 RefID 位于 EvidenceBundle，原 PropertyReport 只有最多 20 个 counterexamples 预览，因此矿工按原 property_id/row_index 解析 Bundle 全部引用；策略容差字段实际为 action_values[*].precision.absolute_tolerance。Phase 0 契约未改写。',
    '', '限制：这是有限数值证据的确定性归组，不是证明。evidence_level 始终 experimentally_observed，formal_verification 始终 false。没有 LLM、外部 API、新 DP/性质报告、CounterexampleSearch、新 KG 节点或 Registry SQLite；不会进入 Phase 2。']
with report.open('x',encoding='utf-8',newline='\n') as stream: stream.write('\n'.join(lines)+'\n')

created=[str(p.relative_to(ROOT)).replace('\\','/') for p in sorted(OUT.rglob('*')) if p.is_file()]
created += ['src/or_discovery/conjectures/'+n for n in ('property_mapping.py','ast.py','patterns.py')]
created += ['tests/test_conjecture_patterns.py','tests/test_conjecture_ast.py',report.name]
result={'status':'passed','baseline_tests':base,'final_tests':final,
        'new_tests':{'total':new_tests,'passed':new_tests,'skipped':0},'related_tests':targeted,
        'real_cases':acceptance['cases'],'primary_pattern_count':2,'repeat_pattern_count':1,
        'evidence_status_counts':acceptance['evidence_status_counts'],'determinism':acceptance['determinism'],
        'cli_command_count':7,'freeze':freeze,'miner_version':'1.0.0','miner_source_hash':current_source_hash,
        'added_files':created,'modified_files':[cli],'implementation_report':str(report),
        'formal_verification':False,'evidence_level':'experimentally_observed',
        'phase_2_started':False,'registry_created':False,'new_experiments':False,'llm_called':False}
write_json_new(OUT/'verification.json',result)
print(json.dumps({'status':'passed','tests':final,'frozen_files':len(expected),'allowed_cli_changes':1,
                  'primary_patterns':2,'determinism':'passed'},ensure_ascii=True))

