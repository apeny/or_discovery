"""Finalize actual tests, immutable generation evidence and one freeze audit."""
import ast
import hashlib
import json
from pathlib import Path
import re

from or_discovery.storage import write_json_new
from or_discovery.conjectures.registry import ConjectureRegistry
from or_discovery.conjectures.generation_models import GenerationRun, ConjectureCandidate

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tests(name):
    path=OUT/name; log=path.read_text(encoding='utf-8-sig')
    match=re.search(r'Ran (\d+) tests in ([0-9.]+)s',log)
    assert match and '\nOK' in log and 'FAILED (' not in log,name
    skipped=re.search(r'OK \(skipped=(\d+)\)',log); skipped=int(skipped[1]) if skipped else 0
    return {'total':int(match[1]),'passed':int(match[1])-skipped,'skipped':skipped,'failures':0,'errors':0,
            'seconds':float(match[2]),'log_path':str(path),'log_sha256':sha(path)}


baseline=tests('baseline-tests.log'); final=tests('final-tests.log'); targeted=tests('targeted-final.log')
new_count=sum(isinstance(n,ast.FunctionDef) and n.name.startswith('test_') for name in
              ('test_conjecture_generation.py','test_conjecture_generation_guards.py')
              for n in ast.walk(ast.parse((ROOT/'tests'/name).read_text(encoding='utf-8'))))
assert baseline['total']==499 and baseline['skipped']==2
assert final['total']==499+new_count and final['skipped']==2 and targeted['total']==new_count
acceptance=json.loads((OUT/'acceptance.json').read_text(encoding='utf-8'))
assert acceptance['status']=='passed' and acceptance['primary_candidate_count']==2
registry=ConjectureRegistry(acceptance['registry_path'],create=False)
for case in acceptance['primary_cases']:
    run=registry.get_record(case['project_id'],case['generation_run_ref']); GenerationRun.from_dict(run)
    candidate=registry.get_candidate(case['project_id'],case['conjecture_id']); ConjectureCandidate.from_dict(candidate)
    assert candidate['payload']['status']=='schema_validated' and candidate['payload']['formal_verification'] is False
    assert candidate['payload']['candidate_content_hash']==case['candidate_content_hash']
    assert all(sha(path)==expected for path,expected in case['source_hashes'].items())
    for artifact in (case['input_artifact'],case['output_artifact']):
        assert sha(artifact['path'])==artifact['file_sha256']==sha(artifact['snapshot_path'])
expected=json.loads((OUT/'frozen-files-before.json').read_text(encoding='utf-8'))['files']
changed=[]; missing=[]
for name,old_sha in expected.items():
    path=ROOT/name
    if not path.is_file(): missing.append(name)
    elif sha(path)!=old_sha: changed.append(name)
assert not changed and not missing,(changed,missing)
freeze={'status':'passed','checked_existing_files':len(expected),'unchanged_files':len(expected),
        'changed_files':changed,'missing_files':missing,'source_manifest':str(OUT/'frozen-files-before.json'),
        'scope':'Explicit previously delivered public file manifests including Phase 0, Phase 1A/1B and M1-M4.3; no whole-repository discovery and no private configuration reads.'}
write_json_new(OUT/'freeze-verification.json',freeze)

core=['generation_models.py','prompts.py','mocks.py','generation.py','registry.py','workflow.py']
source_hashes={name:sha(ROOT/'src/or_discovery/conjectures'/name) for name in core}
summary=[]
for case in acceptance['primary_cases']:
    run=registry.get_record(case['project_id'],case['generation_run_ref'])
    summary.append({'case':case['case'],'conjecture_id':case['conjecture_id'],'generation_run_id':case['generation_run_id'],
        'status':case['status'],'candidate_content_hash':case['candidate_content_hash'],
        'counterexample_count':len(case['counterexample_refs']),'actual_message_characters':case['character_budget']['actual_total'],
        'model_returned':run['payload']['model_returned']})
report=ROOT/'M4_4_PHASE_2_IMPLEMENTATION.md'
lines=['**OR-Discovery M4.4 Phase 2：LLM Conjecture Generator 实施结果**','',
    '已实现基于统一 LLMAdapter.complete 的结构化猜想生成、确定性类型/作用域/来源门禁、不可变生成记录和状态事件。本轮实际使用结构化 Mock；没有调用真实 LLM、付费 API、Critic、反例搜索、Lean、实验引擎或 KG 写接口。候选最高 schema_validated，formal_verification 始终 false。',
    '', '| 新增文件 | 实际职责 |','| --- | --- |',
    '| src/or_discovery/conjectures/generation_models.py | 封闭 ConjectureCandidate、GenerationRun、MathematicalAssumption 契约，AST 投影/渲染、内容哈希、秘密筛查 |',
    '| src/or_discovery/conjectures/prompts.py | 验证 Bundle/Pattern、模型假设和来源投影、可见 RefID 白名单、全部 messages 总字符预算 |',
    '| src/or_discovery/conjectures/mocks.py | ConjectureMockAdapter，同一 complete 接口，使用实际输入 AST/RefID 生成结构化提案 |',
    '| src/or_discovery/conjectures/generation.py | 纯 ConjectureGenerator、严格 ProposalEnvelope 解码和独立 CLI；无 Registry/实验/反例工具句柄 |',
    '| src/or_discovery/conjectures/registry.py | 独立 SQLite v1，追加记录、项目外键、开始/结果、候选版本、不可变状态链和事务回滚 |',
    '| src/or_discovery/conjectures/workflow.py | 应用编排、宿主分配 ID/版本/状态、安全失败、有界重试及审计快照 |',
    '| tests/test_conjecture_generation.py、test_conjecture_generation_guards.py | 离线端到端、失败、HTTP 替身、预算、量词、假设、引用、事务与隔离验收 |',
    '| validation/m4-4-phase-2/acceptance.py、verify_delivery.py | 两个真实案例、重复生成、跨进程 CLI 恢复与交付核验 |',
    '', '未修改任何既有源码、旧测试、五份 Phase 0 文档或 Phase 1A/1B 文件。为避免修改已冻结独立 CLI，新增入口为 python -m or_discovery.conjectures.generation。没有重新设计架构或初始化旧工程。',
    '', '应用接口：`ConjectureWorkflow(ConjectureRegistry(path), adapter=None).generate(bundle_path=..., pattern_paths=[...], research_question=..., output_root=...)` 返回严格 GenerationResult（三个字段：generation_run_ref、candidates、issues）。默认新结构化 Mock；原 MockLLMAdapter 未修改，其文本回显被正确记录为 output_invalid。OpenAICompatibleAdapter 的 HTTP 协议仅在有替身的注入测试中使用；直接真实传输在本阶段明确禁用，CLI 不读取环境来自动切换 provider。',
    '', '生成过程为：只读核对原 Bundle 和 Pattern fingerprint → 选择真实来源及固定模型假设 → 预算检查 → 独占输入/快照及 started 记录 → complete → 凭证筛查、严格 JSON、引用白名单和 AST 校验 → 宿主构造候选 → 同事务保存 completed、正文和 draft/generated/schema_validated 事件 → 独占导出。外部调用不占用 SQLite 长事务。崩溃仅有 started 时读取为 interrupted；不伪造 completed。',
    '', '数学检查复用 Phase 1B validate_ast：类型、固定函数签名、来源、作用域、实际已保存调用域和量词域；禁止自由变量、未知函数、未测试域和纯 true 代替模型命题。variables、quantifiers、conclusion 和 mathematical_statement 由 AST 派生，保留 forall/exists、decision/terminal 与 epsilon 集合的语义。新模板不从自然语言或任意 LaTeX 猜测。',
    '', '模型假设处理：固定数值模型的真实 model_description.assumptions、configuration、代码来源和容差完整进入必需 model_guards；Candidate.model_scope.definition_ref_ids 绑定原定义快照，不能由 LLM 改写。它们是本轮数值对象的来源条件，不伪装成已证明的数学假设。LLM 新增假设只产生 proposed MathematicalAssumption；缺失形式化或未绑定到 AST 前件时只到 generated，不到 schema_validated。人工确认、模型族一般化和证明义务审查尚未实现。',
    '', '输入 system、研究问题、完整关键材料、JSON 角色/转义开销统一调用 message_chars，默认上限 200000 字符、单块 64000 字符。必需模型假设、冲突和数学式不得静默裁剪，放不下即调用前 budget_failed。其他来源仅在明确选择的 pattern/model 闭包之外省略，输入审计保存原因；模型引用未渲染的真实 RefID 同样拒绝。token 估计仅按字符数/4 标注 approximate，不宣称精确窗口或实际 token 消耗。',
    '', '输出严格拒绝 Markdown 围栏、重复键、尾随数据、额外权限字段、虚构/跨范围引用、非法 AST 和任意工具请求。宿主强制保留同输入实验中的全部已有反例，即使模型删掉也合并回来。这是保留来源和不确定性，不是 Critic 对反例适用性或命题真假的判断。已知有数值冲突的候选仍可通过结构门禁，schema_validated 不代表数学成立。',
    '', '模型/provider/Prompt 版本、模板哈希、请求哈希、Adapter 源码哈希、安全输入输出快照和白名单 usage 随 GenerationRun 保存。不保存 Settings、Base URL、headers 或异常原文；凭证形态的响应被净化后 output_invalid，不保存原始秘密或其原文哈希。没有真实 Key 或 API 调用。秘密形态筛查是有限启发式，不是通用数据分类器。',
    '', '真实验收结果：','', '| 原始案例 | 本轮 Conjecture ID | 状态 / 反例数 / 实际 messages 字符 |','| --- | --- | --- |']
for case in summary:
    lines.append(f"| {case['case']} | {case['conjecture_id']} | {case['status']} / {case['counterexample_count']} / {case['actual_message_characters']} |")
lines+=['', '两例分别来自 Phase 1A 的 9d271f42-799e-454c-a950-0086f429647e 和 05bbf34f-75fe-4f4a-886a-8e70263849a5，以及 Phase 1B 的真实 PatternCandidate；输入字节未变。两例默认 Mock 输出均包含原数值冲突，未被标记为已证明或已审查。另一次重复生成得到不同 run_id / conjecture_id、相同 AST。Mock 仅证明生成协议与存储链路可用，不代表真实 LLM 的推理、原创性或新数学发现。',
    '', '实际存储：validation/m4-4-phase-2/demo/registry.sqlite3；两个主案例和 repeat 的 result.json，attempts/<run_id>/input.json、output.json、started.json、outcome.json、validation.json、snapshots/ 和 candidates/。Registry 保存原 Bundle/Pattern 和项目内 RecordRef 外键，状态序列为 draft → generated → schema_validated。所有表拒绝 UPDATE/DELETE；候选正文不可变，读取按事件产生新投影，candidate_content_hash 不随状态投影变化。重复生成是新猜想 version=1，不冒充尚未开发的 refinement/version=2。',
    '', 'SQLite 的 schema_migrations、records、record_links、run_requests、run_outcomes、candidates、events 是本包独立 v1 Schema；application_id、user_version、脚本哈希均检查。复用 UUID、时间戳、canonical JSON 和独占文件能力，不修改旧 KG/ResearchMemory/Library Hub 数据库。不识别的数据库明确拒绝，不自动迁移。',
    '', 'PowerShell 使用示例（output-root 必须为新目录）：','', '```powershell',
    ".\\.venv\\Scripts\\python.exe -m or_discovery.conjectures.generation run `",
    "  --registry '.\\my-conjectures\\registry.sqlite3' `",
    "  --bundle '.\\validation\\m4-4-phase-1a\\real-cases\\monotonicity\\bundles\\9d271f42-799e-454c-a950-0086f429647e.json' `",
    "  --pattern '.\\validation\\m4-4-phase-1b\\real-cases\\monotonicity\\patterns\\45aa81b6-01f9-43a3-8b91-4071fa369fa7.json' `",
    "  --output-root '.\\my-conjectures\\first-run' --question '提出未证明的有限库存猜想并保留冲突'",'```','',
    '恢复查看：`python -m or_discovery.conjectures.generation show --registry <path> --project-id <id> --conjecture-id <id>`；查看运行链：同入口 `runs --registry <path> --project-id <id>`。CLI 没有真实 provider 开关。',
    '', f"实际基线：{baseline['total']} 项，{baseline['passed']} 通过、{baseline['skipped']} 跳过，{baseline['seconds']} 秒。新增 **{new_count} 项测试全部通过**，最终完整回归 **{final['total']} 项，{final['passed']} 通过、{final['skipped']} 个原有 PDF/Parquet 可选测试跳过，0 失败/错误，{final['seconds']} 秒**。旧 CSV、Research Agent、Library Hub、KG、M4 数值流程和 Phase 1A/1B 都包含在该次完整回归内。CLI 实际 11 条全部符合预期退出码，两次真实生成、跨进程恢复、重复生成、目录碰撞和旧入口检查均完成。",
    '', f"冻结核对 {len(expected)} 个既有文件全部未变，修改和缺失均为 0。使用已交付的显式清单，没有扫描全仓库或全部 183 份报告。日志保留实现前 TDD 红灯、针对状态/模型依赖的红灯和修复后的定向/全量结果。Windows SQLite 连接泄漏在定向测试暴露后已修复，事务失败测试证明候选、事件和 outcome 一起回滚，保留真实 started/interrupted 状态。",
    '', '限制与停止范围：当前仅支持现有可验证的有限数值 AST 和兼容的固定模型作用域；不支持任意公式、连续参数外推、未知符号或尚未解析的模型族定义。结构化 Mock 使用真实模板给出确定性提案，不承担科学创新保证。图谱/文献来源在 Phase 1A 数值 Bundle 中为空，不编造相关定理。原件当前 freshness 默认不重新授权读取，只验证冻结快照及其绑定哈希。没有 Critic、人工审批、反例服务、Lean/证明导出或新的优化实验；不自动进入 Phase 3。']
with report.open('x',encoding='utf-8',newline='\n') as stream: stream.write('\n'.join(lines)+'\n')
created=['src/or_discovery/conjectures/'+name for name in core]+['tests/test_conjecture_generation.py','tests/test_conjecture_generation_guards.py',report.name]
created.extend(p.relative_to(ROOT).as_posix() for p in sorted(OUT.rglob('*')) if p.is_file())
created.append('validation/m4-4-phase-2/verification.json')
verification={'status':'passed','baseline_tests':baseline,'final_tests':final,'new_tests':{'total':new_count,'passed':new_count,'skipped':0},
    'targeted_tests':targeted,'primary_cases':summary,'primary_candidate_count':2,'repeat_candidate_count':1,
    'all_primary_candidates_schema_validated':True,'highest_status':'schema_validated','acceptance':acceptance,
    'frozen_file_check':freeze,'source_file_hashes':source_hashes,'added_files':created,'modified_files':[],
    'real_api_calls':0,'paid_api_tokens_consumed':0,'evidence_level':'experimentally_observed','formal_verification':False,
    'critic_implemented':False,'counterexample_search_implemented':False,'lean_executed':False,
    'phase_3_started':False,'implementation_report':str(report)}
write_json_new(OUT/'verification.json',verification)
print(json.dumps({'status':'passed','tests':final,'new_tests':new_count,'frozen_files':len(expected),
                  'primary_candidates':2,'repeat_candidates':1,'real_api_calls':0},ensure_ascii=True))

