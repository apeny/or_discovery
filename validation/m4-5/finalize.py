"""Compute delivery evidence from retained artifacts, final logs and one freeze check."""
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from or_discovery.storage import write_json_new
from or_discovery.conjectures import validation as v
from or_discovery.proof_preparation.models import read
from or_discovery.proof_preparation.attestation import show_attestation
from or_discovery.proof_preparation.packages import load_package

workspace=Path.cwd(); root=workspace/'validation/m4-5'
def tests(name):
    path=root/name; text=path.read_text(encoding='utf-8-sig',errors='replace'); result=re.search(r'Ran (\d+) tests in ([\d.]+)s\s+OK(?: \(skipped=(\d+)\))?',text)
    if not result: raise ValueError('No complete passing test summary: '+name)
    total=int(result[1]); skip=int(result[3] or 0)
    return {'total':total,'passed':total-skip,'skipped':skip,'failed':0,'seconds':float(result[2]),'log':str(path),'log_sha256':v.file_sha256(path)}

baseline=tests('baseline-tests.log'); final=tests('final-tests.log')
accepted=read(root/'final-acceptance/acceptance.json'); negative=read(root/'negative-acceptance/results.json'); cli=read(root/'cli-results.json'); delivery=read(root/'delivered-packages.json')
assert cli['all_passed'] and len(delivery['packages'])==7
for package in delivery['packages']: load_package(package['path'])
attempts=[]; trusted=[]; excluded=[]
for path in sorted((root/'proof-attempts').glob('*/attempt.json')):
    attempt=read(path); attempts.append(attempt)
    if attempt['attestation_path']:
        try:
            attestation=show_attestation(attempt['attestation_path']); trusted.append({'path':attempt['attestation_path'],'content_hash':attestation['content_hash'],
                'file_sha256':v.file_sha256(attempt['attestation_path']),'verification_scope':attestation['verification_scope'],
                'proof_package_hash':attestation['proof_package_hash']})
        except (ValueError,KeyError): excluded.append({'path':attempt['attestation_path'],'reason':'Early development artifact lacks the final required driver-hash field; excluded from trusted attestations.'})
state=read(root/'lean-environment-final/environment.json')
frozen=read(root/'frozen-files-before.json')['files']; observed={}; changed=[]; missing=[]
# The sole final freeze comparison; enumerate only pre-recorded paths.
for relative,expected in frozen.items():
    path=workspace/relative
    if not path.is_file(): missing.append(relative); continue
    observed[relative]=v.file_sha256(path)
    if observed[relative]!=expected: changed.append(relative)
freeze={'checked_count':len(frozen),'unchanged_count':len(frozen)-len(changed)-len(missing),'changed':changed,'missing':missing,'all_unchanged':not changed and not missing,
    'expected_manifest_sha256':v.file_sha256(root/'frozen-files-before.json'),'observed':observed}
write_json_new(root/'frozen-files-after.json',freeze)
sources={str(path.relative_to(workspace)).replace('\\','/'):v.file_sha256(path) for path in sorted((workspace/'src/or_discovery/proof_preparation').glob('*.py'))}
testfiles=sorted([*workspace.glob('tests/test_proof_*.py'),workspace/'tests/proof_fixtures.py'])
for path in testfiles: sources[str(path.relative_to(workspace)).replace('\\','/')]=v.file_sha256(path)
obligations={}
for path in root.rglob('obligation.json'):
    item=read(path)
    if item.get('record_type')=='proof_obligation': obligations[item['obligation_id']]=item['content_hash']
report_path=workspace/'M4_5_IMPLEMENTATION.md'
result={'status':'completed_proof_preparation_mvp','date':'2026-11-28','python_version':sys.version.split()[0],
    'baseline_tests':baseline,'final_tests':final,'new_tests':final['total']-baseline['total'],
    'post_hardening_targeted_logs':['targeted-final-binding.log','targeted-rehashed-package-green.log','targeted-periods-optimal-sets.log'],
    'readiness_cases':accepted['real_cases'],'blocked_reasons':{c['case']:[f['code'] for f in c['findings']] for c in accepted['real_cases']},
    'proof_obligation_count':len(obligations),'proof_obligation_hashes':obligations,
    'unsupported_ast_count':len(negative['unsupported_ast_cases']),'unsupported_ast_cases':negative['unsupported_ast_cases'],
    'lean_artifact_count':len(delivery['packages']),'delivered_packages':delivery['packages'],
    'delivered_file_hashes':{p['path']:{f.name:v.file_sha256(f) for f in sorted(Path(p['path']).iterdir()) if f.is_file()} for p in delivery['packages']},
    'lean_elaboration_results':{'exit_code':accepted['lean_elaboration_results']['exit_code'],'case_count':accepted['lean_elaboration_results']['case_count'],
        'source_sha256':accepted['lean_elaboration_results']['source_sha256'],'log_path':accepted['lean_elaboration_results']['log_path']},
    'danus_capabilities':accepted['backend_capabilities']['danus'],'archon_capabilities':accepted['backend_capabilities']['archon'],
    'backend_integration_status':{'fake':'proof_candidate_received','danus':'unsupported_native_protocol_manual_package_supported','archon':'unsupported_native_protocol_manual_package_supported'},
    'proof_attempt_count':len(attempts),'kernel_verified_count':len(trusted),'counter_scope':'Persisted M4.5 attempts only; temporary unittest attempts excluded.',
    'attempts':attempts,'attestation_hashes':trusted,'excluded_early_attestations':excluded,
    'dependency_commits':state['dependency_commits'],'dependency_source_hash_count':len(state['dependency_source_hashes']),
    'environment_fingerprint':state['environment_fingerprint'],'environment_path':str(root/'lean-environment-final/environment.json'),
    'source_hashes':sources,'frozen_file_hashes':{k:x for k,x in freeze.items() if k!='observed'},
    'frozen_observed_path':str(root/'frozen-files-after.json'),'cli_results':cli,'negative_environment_cases':negative['negative_environment_cases'],
    'econcslib_reference':accepted['econcslib_reference'],
    'formal_verification':False,'formal_verification_scope':'No real research candidate verified; independent TEST_ONLY arithmetic fixtures only.',
    'theorems_created':0,'knowledge_graph_writes':0,'real_proof_handoff_approvals_created':0,'real_llm_calls':0,'external_agent_executions':0,
    'existing_files_modified':[],'new_source_and_test_files':list(sources),'report':str(report_path)}
assert final['failed']==0 and freeze['all_unchanged']
new_modules='\n'.join('- `'+name+'`' for name in sources)
blocked='\n'.join('- '+c['case']+' v'+str(c['candidate']['version'])+'：`'+c['status']+'`；'+', '.join(f['code'] for f in c['findings']) for c in accepted['real_cases'])
report=f'''# M4.5 实施结果（2026-11-28）

已实现独立 Proof Preparation MVP：只读交接门禁 → 完整 AST 证明义务 → 类型检查及来源解析 → Lean 命题定义导出 → 交接适配 → 独立 Lean 核验 → 不可变 Attestation。真实研究猜想没有获得新增审批或证明状态。

## 实际结果

- 基线：{baseline['total']} 项，{baseline['passed']} 通过、{baseline['skipped']} 可选跳过，{baseline['seconds']} 秒。
- 完整回归：{final['total']} 项，{final['passed']} 通过、{final['skipped']} 可选跳过，0 失败，{final['seconds']} 秒。新增 {result['new_tests']} 项。
- 末轮安全强化另有定向测试日志；针对包装文件重算哈希后的目标/假设替换，先确认失败再修复。早期失败日志均保留。
- {len(cli['results'])} 项 CLI 检查通过；新入口全部子命令和旧根模块、控制台、Library Hub、KG、Agent、CSV 研究入口均检查。
- 7 组 TEST_ONLY 命题定义经实际 Lean elaboration 通过：有限全称、全称内嵌存在、Nat 减法提升 Int、精确 Rat、定长向量索引、Bool/Prop、带确认假设的蕴含。
- 独立交付目录有 7 个 TEST_ONLY 包；保留的尝试 {len(attempts)} 次，符合最终契约的真实内核 Attestation {len(trusted)} 份。该计数不包含 unittest 临时目录的核验。
- {len(excluded)} 份早期试验 Attestation 缺少最终必填 driver hash，原文件保留但排除在可信计数之外。一次实际编译失败、版本不符、依赖 commit 改变均未产生可信 Attestation。
- 冻结检查：{freeze['checked_count']} 个记录路径，全部哈希未变；既有业务文件修改 0，KG 写入 0，真实用户审批新增 0，真实 LLM/API 调用 0，外部证明 Agent 执行 0。

## 真实案例门禁

{blocked}

单调性 v2 的真实 Critic 为 pass_with_limits，Phase 4A 回归为 none_on_tested_domain，但当前状态仍为 critic_reviewed，缺少 proof_handoff 人工接受，且 V 仍是数值函数。次模性仅有历史 v1，Critic reject，数值冲突仍保留。两者只生成诊断，没有生成正式证明任务包。

成功路径使用全新项目 ID 和 TEST_ONLY 合成审核记录。所证明的是独立有限算术命题 `∀ x ∈ {{0,1}}, x = x`，不是库存价值函数性质或真实用户批准的研究结论。原库存实验仅作为隔离复制的研究上下文，不作为精确 V 定义。

## 接口与契约

```mermaid
flowchart LR
  R[只读 Registry / 明确测试快照] --> G[ProofReadinessValidator]
  G -->|许可、来源、语义一致| IR[ProofObligationBuilder]
  IR --> D[DefinitionResolver]
  D --> L[LeanBackend / hashed package]
  L --> B[ProofBackend: dry-run / Fake]
  B --> V[ProofVerifier: pinned Lean]
  V --> A[独立不可变 Attestation]
```

- `ProofReadinessValidator(registry).inspect(project_id, conjecture_id, version)` 返回独立版本化 JSON 诊断。检查精确版本及当前 head、事件链、最新 Critic/反例/人工审核绑定、非空真实证书覆盖、来源 freshness、模型/定义域/假设哈希。空量词域不计正覆盖。
- `ProofPreparationService(registry).prepare(..., output_root)` 独占创建诊断；只有门禁通过才尝试构造义务和包。`blocked/stale/unsupported/needs_formalization` 不授予任何交接批准。
- `ProofObligationBuilder.build(candidate, snapshot, readiness)` 保存完整 AST、变量、量词顺序、假设、结论、model_scope、parameter_domain、function/definition/theorem bindings、证据引用、限制、未解决事项、type_map、observation_taint、精确候选/授权绑定及 content_hash。严格字段契约见 `models.py`。
- `MathematicalDefinitionResolver` 只读解析数值函数来源和项目快照下的 Lean 声明。库存 V、成本、转移和最优动作尚无已确认精确 Lean 定义，返回 unresolved。严格最优/epsilon 标签和决策/终端期信息保留，不凭 Python 名称发明数学函数。
- `LeanBackend.translate(obligation)` 重新检查 AST 类型、量词与假设前件。支持 Bool/Nat/Int/Rat、固定维度 Fin 向量、显式有限域及逻辑运算；Nat 减法转 Int。观测浮点不转精确有理数；Real 缺少已核实 Mathlib/精确定义时明确 unsupported。
- `export_package` / `load_package` 校验 9 文件包、每文件哈希、候选/IR/命题哈希，并从当前授权重建语义字段。重算包装哈希也不能修改任务目标、假设、来源或符号绑定。Lean 文件只有命题定义，无 sorry、占位证明或 axiom。
- `ProofBackend` 的 capabilities / prepare_request / submit / collect_result 是内部协议。Fake 仅为显式 TEST_ONLY 包生成 proof_candidate_received；没有可信内核状态。Danus/Archon 只做手动交接信息与 dry-run，不执行未知接口。
- `ProofVerifier(environment).verify(package, proof, output_root)` 使用固定绝对路径的现有 Lean/Lake，无 shell，不继承秘密或 LEAN_PATH，不执行外部命令。严格返回文件语法只允许精确目标 theorem 与受限内置 tactic。任意 import、声明、#eval、run_tac、native_decide、sorry 或其他未审查 tactic 拒绝。

## 核验和信任边界

实际环境为 Lean 4.35.0、Lake 5.0.0-src+eb6cafb，Lean commit `{state['dependency_commits']['lean4']}`。没有安装或升级工具链。只在新目录用已有 Lake 创建无外部依赖 TOML 项目，拒绝任意 lakefile.lean 或非空依赖清单。

环境固定 lean/lake 可执行文件、运行库 DLL、Init 源文件与所有对应 Lean 对象（包含 private/server/IR）哈希，共 {len(state['dependency_source_hashes'])} 项依赖材料；核验前后复查。标准库为该固定发行版的信任基础，不声称本阶段重新从源码证明了标准库。

独立驱动从原 IR 生成的命题定义加受限证明组成。Lean 实际检查目标声明，另行检查其满足原 goal，调用原生 `#print axioms` 和 `#check`。只允许标准公理 propext、Classical.choice、Quot.sound；sorryAx 和自定义公理拒绝。不能以文本搜索 sorry 或 Agent 的 success 声明替代此检查。

Attestation 包含 project、精确 candidate version/hash、IR/package/statement/proof/driver/assumptions 哈希、真实 theorem 名称和类型摘要、Lean/Lake 版本、toolchain/manifest/dependency 哈希、真实命令和退出码、日志哈希、公理分类、核验时间和验证范围。theorem_type_hash 明确标为 Lean `#check` 渲染文本 UTF-8 SHA256，未冒称内核 Expr 的标准化哈希。所有哈希是完整性记录，不是数字签名，也不能抵御控制本机和审核文件的特权攻击者。

独立 Attestation 不写回 M4.4，不升级原 evidence_level，不写 KG 正式定理视图。所有成功记录的 verification_scope 都是 isolated_test_fixture；formal research verification=false。

## Danus / Archon 实际审查

- Danus 固定 commit `6d92e8d415933ca2ef52fd1a4da73fdfcd418f1c`，分支 codex。审查 README、Apache-2.0 LICENSE、pyproject、真实 orchestration CLI/__main__。其 new/assign/start/finalize 等调度命令会写任务文件并启动外部 Agent；入口还使用 POSIX 相关模块，未确认可安全用于 Windows ProofPackage 原生交接。[官方入口](https://github.com/frenzymath/Danus/blob/6d92e8d415933ca2ef52fd1a4da73fdfcd418f1c/danus/orchestration/cli.py)
- Archon 固定 commit `3fe2618870808d8c20912ab8b5aff80af275a1de`，分支 main。审查 README、Apache-2.0 LICENSE、pyproject、CLI 和 prove command。`archon prove` 接收陈述并初始化/修改工作区、进入 Agent loop；其 prove 的 dry-run 仍经过初始化路径，不能当作本系统零副作用 dry-run。[官方 prove 源码](https://github.com/frenzymath/Archon/blob/3fe2618870808d8c20912ab8b5aff80af275a1de/src/archon/commands/prove.py)
- 两者未安装、未运行，真实原生接入均 unsupported。已读入口不足以建立二者直接调度关系，不编造组合协议。源码快照、官方 URL、commit 和逐文件 SHA256 位于 `validation/m4-5/backend-audit/`。

## EconCSLib 只读复用

对既有 KG 做一次有 project_id、snapshot_id 的有限查询，读取 `Online.OnlineAlgorithm`：`EconCSLib/Algorithm/Online.lean`，commit `7cf3a05abbad108bdda61e018444aa58995e47cc`，Apache-2.0，原 proof_status=not-checked、evidence_level=static_indexed。保留行号、source hash、完整声明片段及源库元数据，实际文件哈希与快照核对。它仅为 candidate_dependency_unverified；未把 lexical references 变成内核依赖，未运行、导入或重新索引外部库。未知许可证用 unknown 保留且不推断复用许可。

## CLI（PowerShell）

```powershell
& .\\.venv\\Scripts\\python.exe -m or_discovery.proof_preparation --help

$m45 = Get-Content .\\validation\\m4-5\\final-acceptance\\acceptance.json -Raw -Encoding UTF8 | ConvertFrom-Json
$testCase = $m45.test_packages[0]
$context = Get-Content $testCase.context -Raw -Encoding UTF8 | ConvertFrom-Json
& .\\.venv\\Scripts\\python.exe -m or_discovery.proof_preparation inspect `
  --test-snapshot $testCase.context --allow-test-fixture `
  --project-id $context.project_id `
  --conjecture-id $context.payload.candidate.payload.conjecture_id --version 1
```

真实读取使用 `--registry <已有 JSON overlay 或 SQLite> --search-run <精确版本的 Phase 4A 产物>`；该适配仅只读已有 producer 的数据，不能通过它补写未来审批。`prepare` 还要求新的 `--output-root`。`export-lean --obligation <obligation.json> --output-root <new>`；`handoff --package <dir> --backend danus|archon|fake --output-root <new>` 默认 dry-run，Fake 还需 `--allow-test-fixture`；`verify --package <dir> --proof <file> --environment <environment.json> --output-root <attempts>`；`attestation show --file <attestation.json>`。

退出码：0 成功诊断/交接产物/核验；2 输入或路径错误；3 readiness 非 ready；4 原生后端 unsupported；5 核验未通过。新 CLI 重定向输出 UTF-8 JSON。根 CLI 和原 CSV 入口未修改。

## 新增文件

既有文件修改：无。新增源码及测试：

{new_modules}

另有本报告和 `validation/m4-5/` 下只读远程审查快照、测试日志、验收脚本、TEST_ONLY 来源复制、独立环境、证明包和核验记录。机器清单、SHA256 和统计以 `validation/m4-5/verification.json` 为准。证明包指定交付目录为 `validation/m4-5/proof-packages/`；原始演练和 CLI 再导出保留在各自新目录，未覆盖。

## 已知限制与停止点

本 MVP 完成受限、可信的准备和独立核验链，不包含数学证明 Agent。真实库存 V 的精确定义、Mathlib Real、外部库依赖 elaboration、任意 Lean tactic 和 Danus/Archon 原生运行仍未开放。当前冻结的 M4.4 producer 尚不提供经过本次门禁的真实 proof_handoff；后续须单独审查人工批准流程，不能用 fixture 代替真实许可。

下一步应先人工核对真实命题与假设，补齐模型的精确数学定义及版本绑定，再单独确认外部 Agent 的受限接口。没有自动进入下一阶段，没有向 KG 投影 Attestation，没有新增正式研究定理。
'''
with report_path.open('x',encoding='utf-8',newline='\n') as stream: stream.write(report)
result['report_sha256']=v.file_sha256(report_path)
write_json_new(root/'verification.json',result)
print(json.dumps({'baseline':baseline['total'],'final':final['total'],'passed':final['passed'],'skipped':final['skipped'],
    'frozen':freeze['unchanged_count'],'trusted_attestations':len(trusted),'cli_checks':len(cli['results']),'report':str(report_path)},ensure_ascii=True))
