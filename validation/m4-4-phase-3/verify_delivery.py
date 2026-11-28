"""Final Phase 3 tests, real reports, simulated decisions and frozen-file audit."""
import ast
from contextlib import closing
import hashlib
import json
from pathlib import Path
import platform
import re
import sqlite3

from or_discovery.storage import write_json_new
from or_discovery.conjectures.review_registry import ReviewRegistry
from or_discovery.conjectures.review_models import CHECKS, WEIGHTS, CriticReport

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tests(name):
    path=OUT/name; text=path.read_text(encoding='utf-8-sig')
    match=re.search(r'Ran (\d+) tests in ([0-9.]+)s',text)
    assert match and '\nOK' in text and 'FAILED (' not in text,name
    skip=re.search(r'OK \(skipped=(\d+)\)',text); skipped=int(skip[1]) if skip else 0
    return {'total':int(match[1]),'passed':int(match[1])-skipped,'skipped':skipped,'failures':0,'errors':0,
            'seconds':float(match[2]),'log_path':str(path),'log_sha256':sha(path)}


baseline=tests('baseline-tests.log'); final=tests('final-tests.log'); targeted=tests('targeted-verified.log')
new_count=sum(isinstance(n,ast.FunctionDef) and n.name.startswith('test_') for filename in
              ('test_conjecture_review.py','test_conjecture_review_guards.py')
              for n in ast.walk(ast.parse((ROOT/'tests'/filename).read_text(encoding='utf-8'))))
assert baseline['total']==527 and baseline['skipped']==2
assert final['total']==527+new_count and final['skipped']==2 and targeted['total']==new_count
acceptance=json.loads((OUT/'acceptance.json').read_text(encoding='utf-8'))
assert acceptance['status']=='passed' and acceptance['actual_user_approvals_created']==0
assert sha(acceptance['source_registry_path'])==acceptance['source_registry_sha256']
reg=ReviewRegistry(acceptance['review_registry_path'])
for case in acceptance['real_cases']:
    result=reg.latest_critic(case['project_id'],case['conjecture_id']); CriticReport.from_dict(result['report'])
    p=result['report']['payload']; candidate=reg.get_candidate(case['project_id'],case['conjecture_id'])['payload']
    assert p['verdict']=='reject' and p['checks']['counterexample_conflict']['status']=='fail'
    assert candidate['candidate_content_hash']==case['candidate_content_hash'] and candidate['status']=='critic_reviewed'
    assert set(case['counterexample_refs'])<=set(candidate['contradicting_evidence']) and candidate['formal_verification'] is False
    assert result['quality']['score_interpretation']=='rule_completeness_not_probability_of_truth'
with closing(sqlite3.connect(reg.path.as_uri()+'?mode=ro',uri=True)) as db:
    assert db.execute('PRAGMA foreign_key_check').fetchall()==[]
    counts={name:db.execute('SELECT COUNT(*) FROM '+name).fetchone()[0] for name in
            ('records','candidates','events','review_critics','review_decisions','review_events','review_commands')}
    assert counts['review_decisions']==0
fixture=ReviewRegistry(acceptance['test_fixture']['registry_path'])
fc=fixture.get_candidate(acceptance['real_cases'][0]['project_id'],acceptance['test_fixture']['conjecture_id'])
assert fc['payload']['status']=='rejected' and fc['payload']['formal_verification'] is False
expected=json.loads((OUT/'frozen-files-before.json').read_text(encoding='utf-8'))['files']
changed=[]; missing=[]
for name,expected_hash in expected.items():
    path=ROOT/name
    if not path.is_file(): missing.append(name)
    elif sha(path)!=expected_hash: changed.append(name)
assert not changed and not missing,(changed,missing)
freeze={'status':'passed','checked_existing_files':len(expected),'unchanged_files':len(expected),'changed_files':changed,
    'missing_files':missing,'manifest_path':str(OUT/'frozen-files-before.json'),
    'scope':'Explicit previously delivered public manifests through Phase 2; no unrelated repository discovery, private config reads or original database writes.'}
write_json_new(OUT/'freeze-verification.json',freeze)

report=ROOT/'M4_4_PHASE_3_IMPLEMENTATION.md'
lines=['**OR-Discovery M4.4 Phase 3：Conjecture Critic + Human Review 实施结果**',
    '', '日期：2026-11-28（Asia/Shanghai）。已实现确定性 Critic、质量评分、人工接受/拒绝/修改请求入口和独立 Registry v2 副本。没有删除或改写反例；没有定理、证明或 formally_verified 状态。真实用户审批记录为 0，验收中的人工动作全部明确标记 TEST ONLY。',
    '', '| 新增文件 | 实际职责 |','| --- | --- |',
    '| src/or_discovery/conjectures/review_models.py | 冻结契约对应的 CriticReport / HumanReviewRecord、扩展状态投影、独立质量 JSON 与确定性评分 |',
    '| src/or_discovery/conjectures/critic.py | 九项检查、受限已有模板匹配、来源/反例适用性、量词、模型假设、文本一致性和范围检查 |',
    '| src/or_discovery/conjectures/review_registry.py | 原 Phase 2 DB 的新副本迁移、追加审查记录/事件、CAS 和幂等命令；复用原连接和基础表 |',
    '| src/or_discovery/conjectures/review.py | 审查工作流、接受前重新检查、人工本地身份声明和独立 CLI |',
    '| tests/test_conjecture_review.py、test_conjecture_review_guards.py | 手工已知语义、两个真实反例、域外见证、并发、回滚、stale、引用和人工门禁测试 |',
    '| validation/m4-4-phase-3/acceptance.py、verify_delivery.py | 实际 CLI、真实候选 Critic、测试夹具审核和冻结验收 |',
    '', '未修改 M1–M4.3、Phase 0 文档、Phase 1A/1B、Phase 2 源码或旧数据库。原 ConjectureRegistry v1 继续可读；新的 ReviewRegistry 只接受新建并完成迁移认证的 v2 副本。没有重新设计架构或重建原工程。',
    '', '数据契约沿用 CONJECTURE_DATA_CONTRACT.md：CriticReport 的九项 CheckResult、Finding、verdict 和版本/哈希全部必需；method=deterministic_rules、evidence_level=experimentally_observed、formal_verification=false。质量评分没有塞进封闭 CriticReport，而是单独存为 schema_version=1 的 quality JSON，绑定该 CriticReport 与精确候选 VersionRef。',
    '', '| 检查 | 权重 |','| --- | --- |']
for check in CHECKS: lines.append(f'| {check} | {WEIGHTS[check]} |')
lines+=['', '评分为规则完备度 0–100：pass / 有明确理由的 not_applicable 获得该项分数，fail / inconclusive 为 0；存在 blocking 时总分上限 39，存在未决项时上限 59。分类为 numerical_conflict、invalid、ready_for_human_review、insufficient_evidence 或 needs_revision。分数不是真值概率，不能覆盖 blocker，也不能授权证明或替代人工决定。',
    '', '反例检查仅匹配已有 AST 有限 stencil 模板与真实 PropertyReport 已保存判断，不调用 CounterexampleSearch、不执行通用 AST、不运行新的优化或性质实验。匹配包括原实验结果/模型身份、期数、实际状态点、系数、方向及容差。ForAll 的同域违反项形成数值冲突；Exists 有一个失败点不等于被反驳，必须考虑全部明确有限候选项。域外/谓词不同的原见证明确记录为不适用，但仍保留在候选 lineage 和原 Bundle。无法匹配改变后的动作选择量词时返回 inconclusive。',
    '', '检查原件时必须提供 approved_source_roots。只验证快照而没有当前原件检查时 freshness 未知，不能自动 pass；原件哈希改变阻断接受。模型定义缺少独立需求、时序、丢失销售等必要来源条件时阻断，额外未确认假设保持未决。引用不存在的定理或把 Lean 静态索引说成已形式化验证会被拒绝，不访问或执行 EconCSLib。',
    '', '数学显示、variables、quantifiers、conclusion 复用权威 AST 投影和渲染器核对。受控自然语言模板 `Unproved conjecture on the listed finite domain: <精确渲染文本>` 可以确定比较；普通自然语言仅做明确量词、严格/epsilon、全域和证明宣称检测，其余返回 inconclusive，不假称通用语义等价已经解决。明确否定“未经证明、不能外推”的句子不会按肯定声明处理。',
    '', '真实案例结果（原始 Phase 2 内容、版本哈希与反例数组保持不变）：',
    '', '| 案例 | Conjecture ID | Critic verdict / 分数 / 分类 | 存储状态 |','| --- | --- | --- | --- |']
for case in acceptance['real_cases']:
    lines.append(f"| {case['case']} | {case['conjecture_id']} | {case['verdict']} / {case['score']} / {case['classification']} | {case['status']} |")
lines += ['', '两份真实候选都包含同域数值反例，因此 Critic 建议 reject，并阻断人工接受。critic_reviewed 只表示已经审查，未擅自以真人名义拒绝或批准。这两个真实候选的 review_decisions 行数为 0。原始输入数据库仍为 v1，原件 SHA256 与迁移前一致。',
    '', '测试夹具另存于 validation/m4-4-phase-3/test-fixtures/：使用明确标注 TEST ONLY 的 Mock，把有限外层量词改为 Exists，并采用与 AST 一致的受控表述；两条已保存比较满足、一条不满足，因此单个原违反项不反驳该有限存在性命题。模拟审核人 TEST_REVIEWER_SIMULATED 依次 request_changes、accept、reject，分别保留 critic_reviewed、进入 human_reviewed、撤回到 rejected。三条记录不是用户真实批准；所有原见证与数学内容哈希不变，formal_verification=false。',
    '', '人工入口只提供 review_for_testing：accept 必须绑定当前内容哈希、最新 CriticReport、正确 event_seq 和明确数值不等于证明的 acknowledgement；所有检查必须通过且无 blocker。接受前重新检查原件、规则版本与 Critic 语义，变化即拒绝。reject 追加 rejected 事件。request_changes 只保存 JSON Pointer/意见，不修改正文或自动升级；实际新版本和 RefinementRecord 按原计划留在 Phase 4。身份为 local_assertion，不伪装成已认证身份。proof_handoff 和定理状态均不可进入。',
    '', '存储复用旧 records、record_links、candidates 和原事件表，并在新副本增加 review_critics、review_decisions、review_events、review_commands、review_migration_receipts。旧表及新表均拒绝 UPDATE/DELETE；新状态事件延续旧候选的全局递增序号和哈希链，candidate_content_hash 不随状态投影改变。Critic/人工记录、状态事件和幂等命令在同一事务提交。CAS 拒绝并发过期审批；相同 key/相同命令返回历史结果，不同命令拒绝。幂等重放返回该次 as_of_event_seq 投影；当前状态用 show 查询。',
    '', '工作流接口：', '', '```python',
    'registry = ReviewRegistry.migrate(source_v1, new_target_v2)',
    'service = ReviewService(registry)',
    'result = service.critic(project_id, conjecture_id, bundle_path=bundle,',
    '    approved_source_roots=roots, expected_sequence=3, idempotency_key="review-001")',
    '# service.decide(...): decision=accept/reject/request_changes，必须填写精确哈希、序号、身份和 acknowledgement。',
    '```','', 'PowerShell 入口：', '', '```powershell',
    '.\\.venv\\Scripts\\python.exe -m or_discovery.conjectures.review --help',
    '.\\.venv\\Scripts\\python.exe -m or_discovery.conjectures.review migrate `',
    "  --source '.\\validation\\m4-4-phase-2\\demo\\registry.sqlite3' `",
    "  --target '.\\my-new-reviews\\registry-v2.sqlite3'",'```','',
    'critic 命令需要 --registry、--project-id、--conjecture-id、--bundle、--expected-event-seq、--idempotency-key；--approved-source-root 可重复，用来核对当前原件。--output-root 可指定尚不存在的目录导出 CriticReport、quality 和结果。show 命令显示候选投影、完整事件链、最新报告和最多 100 条人工意见。',
    '', 'decide 命令另需 --critic-id、--critic-hash、--candidate-hash（使用 payload.candidate_content_hash）、--decision、--reviewer-id、--reviewer-name、--comments 及 --acknowledge-numerical-evidence-is-not-proof。修改请求用 --request-change "/natural_language=修改意见"，可重复。所有命令的实际实参、stdout、stderr 和预期退出码位于 validation/m4-4-phase-3/cli/；真实阻断审批返回 2，报告中 verdict=reject 的成功审查命令返回 0（表示审查完成，不表示猜想通过）。',
    '', f"实际基线 **{baseline['total']} 项，{baseline['passed']} 通过、{baseline['skipped']} 跳过，{baseline['seconds']} 秒**。新增 **{new_count} 项定向测试全部通过**。最终完整 unittest **{final['total']} 项，{final['passed']} 通过、{final['skipped']} 个既有 PDF/Parquet 可选测试跳过，0 失败/错误，{final['seconds']} 秒**。旧 CSV、Research Agent、Library Hub、KG、M4 数值工作流和 Phase 1A/1B/2 均包含在该次回归内。实际 CLI 16 条均符合预期，涵盖副本迁移、真实 Critic、阻断接受、显示、三种模拟人工决定和旧入口。",
    '', f"冻结检查逐一核对既有显式清单中的 **{len(expected)} 个文件，全部未变**，修改/缺失均为 0。没有扫描全仓库或全部 183 份性质报告；没有修改工业项目、归档、私有配置、旧报告、原研究数据或第三方源码。",
    '', '产物：M4_4_PHASE_3_IMPLEMENTATION.md；validation/m4-4-phase-3/verification.json、acceptance.json、freeze-verification.json；demo/review-v2.sqlite3；real-cases/monotonicity 和 submodularity 的 critic-report.json、quality.json、result.json。测试前红灯、对量词/异常输入/否定句的失败与修复证据和完整日志均保留，没有覆盖旧报告。',
    '', '已知限制：不是一般数学逻辑解释器、自然语言等价证明器或全域反例搜索器；未支持的模板/混合动作量词返回未决。归档匹配预算为 200000 次候选 stencil/保存行匹配，超限返回 inconclusive，不截断后声称通过。只读哈希核对是检查当时的完整性，不是外部签名或跨文件原子锁。对已接受/已关闭版本，重新审查/修订需要明确撤回或后续新版本流程；不会悄悄把旧批准转给新内容。没有真实 LLM API、Lean、Counterexample Service 或新优化实验。Phase 3 完成后停止，未进入 Phase 4。']
with report.open('x',encoding='utf-8',newline='\n') as stream: stream.write('\n'.join(lines)+'\n')
core=('review_models.py','critic.py','review_registry.py','review.py')
added=['src/or_discovery/conjectures/'+name for name in core]+['tests/test_conjecture_review.py','tests/test_conjecture_review_guards.py',report.name]
added += [p.relative_to(ROOT).as_posix() for p in sorted(OUT.rglob('*')) if p.is_file()]
added.append('validation/m4-4-phase-3/verification.json')
result={'status':'passed','python_version':platform.python_version(),'baseline_tests':baseline,'final_tests':final,
    'new_tests':{'total':new_count,'passed':new_count,'skipped':0},'targeted_tests':targeted,'acceptance':acceptance,
    'quality_rubric':{'version':'nine-check-completeness-v1','weights':WEIGHTS,'probability_of_truth':False},
    'frozen_file_check':freeze,'added_files':added,'modified_files':[],
    'source_hashes':{name:sha(ROOT/'src/or_discovery/conjectures'/name) for name in core},'review_database_counts':counts,
    'source_registry_unchanged':True,'actual_user_approvals_created':0,'formal_verification':False,
    'real_api_calls':0,'new_optimization_experiments':False,'counterexample_search_executed':False,
    'theorems_created':0,'phase_4_started':False,'implementation_report':str(report)}
write_json_new(OUT/'verification.json',result)
print(json.dumps({'status':'passed','tests':final,'new_tests':new_count,'frozen_files':len(expected),
                  'real_critic_reports':2,'actual_user_approvals':0,'theorems_created':0},ensure_ascii=True))

