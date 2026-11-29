"""Publish M4.7 evidence only after the actual regression and freeze checks."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'validation/m4-7'
REPORT = ROOT / 'M4_7_IMPLEMENTATION.md'
VERIFICATION = OUT / 'verification.json'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def test_result(name):
    path = OUT / name
    text = path.read_text(encoding='utf-8-sig')
    matches = list(re.finditer(r'Ran (\d+) tests? in ([\d.]+)s', text))
    match = matches[-1] if matches else None
    terminal = text.rstrip().splitlines()[-1]
    if not match or not re.fullmatch(r'OK(?: \(skipped=\d+\))?', terminal):
        raise AssertionError('A completed passing test log is required: ' + name)
    skips = re.fullmatch(r'OK \(skipped=(\d+)\)', terminal)
    total = int(match[1]); skipped = int(skips[1]) if skips else 0
    return {'log': str(path), 'total': total, 'passed': total - skipped,
            'skipped': skipped, 'failed': 0, 'errors': 0, 'seconds': float(match[2]), 'sha256': sha(path)}


def links_in(path, text):
    outside = []; fence = None
    for line in text.splitlines():
        token = re.match(r'^\s*(`{3,}|~{3,})', line)
        if token:
            marker = token[1]
            if fence is None: fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence): fence = None
            continue
        if fence is None: outside.append(line)
    checks = []
    for target in re.findall(r'\[[^\]\n]*\]\(([^)\n]+)\)', '\n'.join(outside)):
        target = unquote(target.strip().strip('<>').split('#', 1)[0])
        if not target or re.match(r'^[a-zA-Z][\w+.-]*://', target): continue
        destination = (path.parent / target).resolve()
        checks.append({'from': str(path), 'target': target,
                       'exists': destination.exists() or destination in {REPORT, VERIFICATION}})
    return checks


if REPORT.exists() or VERIFICATION.exists():
    raise FileExistsError('Final deliverables must be new files.')
full = test_result('final-tests.log')
targeted = test_result('targeted-all.log')
baseline_tests = test_result('focused-baseline.log')
assert full['total'] == 711 + targeted['total'], full
assert targeted['total'] == 25 and targeted['skipped'] == 0
assert baseline_tests['total'] == 54
assert 'ModuleNotFoundError' in (OUT / 'tdd-red.log').read_text(encoding='utf-8-sig')
acceptance = read(OUT / 'acceptance.json')
cli = read(OUT / 'cli-results.json')
assert cli['count'] == 14 and cli['all_passed']

baseline = read(OUT / 'baseline-files.json')
changed = []; missing = []
for relative, expected in baseline['files'].items():
    file = ROOT / relative
    if not file.is_file(): missing.append(relative)
    elif sha(file) != expected: changed.append(relative)
freeze = {'baseline': str(OUT / 'baseline-files.json'), 'checked_files': len(baseline['files']),
          'changed': changed, 'missing': missing,
          'unchanged': len(baseline['files']) - len(changed) - len(missing),
          'scope': 'All previously tracked files plus the existing knowledge SQLite and original industrial-agent.rar.',
          'passed': not changed and not missing}
assert freeze['passed'], freeze
git = subprocess.run(['git', '-c', 'safe.directory=' + ROOT.as_posix(), 'status', '--porcelain', '--untracked-files=no'],
                     cwd=ROOT, capture_output=True, encoding='utf-8', check=True)
assert not git.stdout.strip(), git.stdout

source_files = sorted((ROOT / 'src/or_discovery/research_dossier').glob('*.py'))
test_files = sorted((ROOT / 'tests').glob('test_research_dossier*.py'))
assert len(source_files) == 6 and len(test_files) == 3
audit_sources = [
    'AGENTS.md', 'M4_5_IMPLEMENTATION.md', 'M4_6_IMPLEMENTATION.md',
    'src/or_discovery/proof_preparation/service.py', 'src/or_discovery/proof_preparation/models.py',
    'src/or_discovery/proof_preparation/packages.py', 'src/or_discovery/proof_preparation/obligations.py',
    'src/or_discovery/proof_preparation/readiness.py', 'src/or_discovery/proof_preparation/registry.py',
    'src/or_discovery/proof_preparation/symbols.py', 'src/or_discovery/proof_preparation/attestation.py',
    'src/or_discovery/proof_execution/service.py', 'src/or_discovery/proof_execution/transport.py',
    'src/or_discovery/proof_execution/backends.py', 'src/or_discovery/proof_execution/cli.py',
    'src/or_discovery/proof_preparation/verification.py', 'src/or_discovery/knowledge_graph/store.py',
    'src/or_discovery/conjectures/ast.py', 'src/or_discovery/conjectures/critic.py',
    'src/or_discovery/conjectures/paths.py', 'tests/proof_fixtures.py',
    'tests/test_proof_handoff.py', 'tests/test_proof_obligations.py',
    'tests/test_proof_execution.py', 'tests/test_proof_execution_native.py',
]
assert all((ROOT / item).is_file() for item in audit_sources)
dossiers = [item['export'] for item in acceptance['real_research_dossiers']]
dossiers += [acceptance['isolated_dossier'], cli['dossier']]
archive_checks = []; link_checks = []; cases = []
for dossier in dossiers:
    path = Path(dossier['path']); hashes = read(path / 'hashes.json')
    for relative, expected in hashes['file_hashes'].items():
        assert sha(path / relative) == expected, (path, relative)
    refs = read(path / 'source-references.json')
    copies = [item for item in refs['archive_manifest'] if item['archive_path'] is not None]
    omissions = [item for item in refs['archive_manifest'] if item['archive_path'] is None]
    for item in copies: assert sha(path / item['archive_path']) == item['file_sha256']
    archive_checks.append({'path': str(path), 'dossier_hash': dossier['dossier_hash'],
                           'source_entries': len(refs['archive_manifest']), 'byte_copied_sources': len(copies),
                           'shared_sqlite_hash_only': len(omissions), 'hashed_output_files': len(hashes['file_hashes']),
                           'all_hashes_match': True})
    for file in path.glob('*.md'):
        link_checks.extend(links_in(file, file.read_text(encoding='utf-8')))
for case in acceptance['real_research_dossiers']:
    item = case['export']
    assert item['mode'] == 'research_only' and item['formal_verification'] is False
    cases.append({key: item[key] for key in ('path', 'candidate_ref', 'mode', 'readiness_status', 'experiment_count',
        'property_report_count', 'difference_row_count', 'counterexample_count', 'source_count', 'dossier_hash', 'unresolved')})
success, failure = [item['collection'] for item in acceptance['manual_returns']]
assert success['status'] == 'proof_kernel_verified' and success['verification_scope'] == 'isolated_test_fixture'
assert failure['status'] == 'proof_compile_failed' and failure['attestation_path'] is None
assert not success['research_formal_verification'] and not failure['research_formal_verification']
attestation = read(success['attestation_path'])


def local(file):
    relative = file.relative_to(ROOT).as_posix()
    return f'[{relative}]({relative})'


now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
rows = '\n'.join('| ' + case['case'] + ' | ' + str(case['export']['candidate_ref']['version']) +
                 ' | ' + str(case['export']['difference_row_count']) + ' | ' + str(case['export']['counterexample_count']) +
                 ' | `' + case['export']['dossier_hash'] + '` |' for case in acceptance['real_research_dossiers'])
case_links = '\n'.join('- ' + local(Path(item['export']['path']) / 'README.md') for item in acceptance['real_research_dossiers'])
new_files = '\n'.join('- ' + local(file) for file in [*source_files, *test_files])
checked_sources = '\n'.join('- ' + local(ROOT / path) for path in audit_sources)
mono = Path(acceptance['real_research_dossiers'][1]['export']['path']).relative_to(ROOT).as_posix()
package = Path(acceptance['isolated_source']['path']).relative_to(ROOT).as_posix()
test_dossier = Path(acceptance['isolated_dossier']['path']).relative_to(ROOT).as_posix()
environment = Path(acceptance['environment']).relative_to(ROOT).as_posix()
proof = 'validation/m4-7/TEST_ONLY-returned.lean'
search = Path(acceptance['real_research_dossiers'][1]['source']['search_run']).relative_to(ROOT).as_posix()

report = rf'''# OR-Discovery M4.7：Mathematical Research Dossier & Human-in-the-Loop Handoff

实际完成时间：{now}。Python 3.12.9；使用当前 `.venv/Scripts/python.exe`。本次只新增独立包、测试和验证产物，M1–M4.6 业务代码、CLI、配置、历史审批和 Attestation 均未改动。

## 1. 已有 ProofPackage 能力审查

先阅读真实源码和测试，再运行 54 项 M4.5/M4.6 定向基线，全部通过。当前既有全项目测试集合为 711 项；本次新增 25 项，最后完整回归实际运行 {full['total']} 项。没有重新实现审批、AST 翻译、证据闭包、文件传输或 Lean 验证器。

| 检查项 | 既有能力及真实位置 | M4.7 处理 |
| --- | --- | --- |
| 数学猜想及完整 AST | `proof_preparation/obligations.py::ProofObligationBuilder.build` 保存 `formal_ast` 和候选版本绑定 | 原样输出完整 AST 与原记录，不重写表达 |
| 变量、量词和作用域 | `models.py`、`obligations.py`、`conjectures/ast.py::validate_ast` | 复用校验；输出 variables/quantifiers/type_map |
| 模型及参数约束 | IR 保留 `model_scope`、`parameter_domain`；完整数值模型在 ExperimentRecord 中 | 新增模型说明视图、完整实验原件归档；精确定义缺失保留 unresolved |
| 全部数学假设 | IR 已有 assumptions；readiness 校验确认状态及 AST 前件 | 保留引用、bindings、真实记录；缺失或未确认项明确呈现，不补造 |
| 函数及定义绑定 | `symbols.py::MathematicalDefinitionResolver`、IR function/definition bindings | 复用；数值 V 不会变成精确 Lean 定义 |
| 数值实验与反例 | 包中已有 evidence_refs；真实实验、完整差分和搜索材料通过外部路径引用 | 新增完整原始字节副本和研究者索引；保留所有 violated 行及历史冲突 |
| Critic | `registry.py` 可读真实 Critic，包授权绑定其指纹 | 保存完整选中版本审查快照、按原文展示 |
| 人工审批 | registry/readiness/package 已校验真实版本与授权 | 只读保留；不创建新审批、不扩大 review_for_testing 为 proof_handoff |
| EconCSLib 引用 | 既有 resolver 支持项目及 snapshot 隔离、来源哈希和 static_indexed 状态；并非每个包都有此依赖 | 可显式附加同项目已有节点作为阅读材料；不得变成已验证依赖 |
| Lean 声明 | `packages.py` 输出未证明的 Prop 定义和对应 proof-task，并非已证明 theorem | 合法包声明逐字节保留；研究讨论模式仅写 unresolved 注释 |
| 文件和 SHA256 | 既有包为 8 个有效载荷文件加 hashes.json，共 9 文件；校验 live authorization | 新增整个 Dossier 的文件哈希、来源副本、来源清单与复核 |
| 数值与形式证明区分 | `verification.py`、`attestation.py`、M4.6 collect 已落实内核及公理策略 | 全部 Dossier 始终 `formal_verification=false`；证明状态只由原验证服务决定 |

需要补齐的是研究者材料视图和完整来源携带；现有内核核验、回收与审批能力已经存在。

## 2. 新增模块和实际接口

```mermaid
flowchart TD
  R[真实候选 Registry / 已审批 ProofPackage] --> C[复用 M4.5 只读快照及来源校验]
  K[显式选择的同项目 KG 引用] --> C
  C --> D[M4.7 确定性 Research Dossier]
  D --> H[用户人工检查并决定外部证明工具]
  H --> F[人工取回 Lean 文件]
  F --> E[既有 M4.6 receive / collect]
  E --> L[已有 Lean 内核与公理检查]
  L --> A[成功才生成原 FormalVerificationAttestation]
  L --> B[失败保留日志与失败状态]
```

模块路径：`src/or_discovery/research_dossier/`。`sources.py` 复用既有 registry、AST、EvidenceRef、版本及来源检查；`render.py` 生成只读 Markdown/JSON；`service.py` 实现独占导出及核验；`cli.py` 与 `__main__.py` 是独立入口，根 CLI 和 pyproject.toml 保持冻结。

```python
from or_discovery.research_dossier.service import ResearchDossierService
service = ResearchDossierService()
source = {{"kind": "proof_package", "path": "<已有合法 ProofPackage>"}}
service.inspect(source)
service.export(source, "<新的导出根目录>")
service.verify("<Dossier 路径>")
# 仅核对移动后的快照；不代表原来源或授权当前有效
service.verify("<Dossier 路径>", check_current_sources=False)
```

Registry 来源必须显式给定 `kind=registry`、path、project_id、conjecture_id、version、search_run（无搜索文件时为 null）。仅测试来源使用 `kind=test_snapshot`，必须显式 `allow_test_fixture=True`，不能把测试审批转换为真实审批。可选参数 `graph_db` 与 `graph_references=[{{"snapshot_id": "...", "node_id": "..."}}]` 必须同时提供，最多 20 项，复用现有项目隔离 resolver。

两种导出模式：

- `proof_package_bound`：只接受已有且通过实时授权和哈希检查的包。复制原包全部 9 文件，并保留完整候选、Critic、人工记录及原始来源。测试包继续带 TEST_ONLY/fixture_only，不能验证真实研究。
- `research_only`：允许将已存在、尚未达到证明交接条件的真实猜想导出供数学研究讨论；不生成 ProofPackage，不绕过门禁，不编造 Lean 声明或解析推导。

## 3. 文件、来源与完整性

每个 `<output-root>/<conjecture_id>/<version>/` 包含：

```text
README.md                       conjecture.md
mathematical-model.md            assumptions.md
derivation.md                   numerical-evidence.md
counterexamples.md              related-theorems.md
lean-statement.lean             proof-task.md
symbol-bindings.json            source-references.json
manifest.json                   hashes.json
snapshots/                      sources/
proof-package/                  # 仅绑定已有合法包时存在
```

`snapshots/` 保存候选与审查来源上下文、readiness、诊断 IR、请求、附加阅读引用、来源归档表和原包元数据。`sources/<sha256>.<原类型>` 保存完整原始字节，包括 V_t(x)、全部最优策略、实验参数、完整 PropertyReport 和搜索相关材料。共享 SQLite 只保留 SHA256 与本项目选定记录，明确记录原数据库字节省略原因，不复制其他项目数据库内容。

`source-references.json` 保留 RefID、项目、原路径、快照路径、JSON Pointer、原始字节 SHA256、选中 payload hash、全部违反行及 lineage。`hashes.json` 记录所有其他文件的 SHA256、manifest_sha256 和规范 file map 的 dossier_hash，不把自身纳入循环哈希。

核验不仅重算文件哈希，还校验归档与真实记录绑定、原包 IR/任务/声明绑定，并由快照重新生成视图逐字节比对；直接改页面后重写 hashes 也会被拒绝。默认进一步回读当前来源和授权指纹。`--snapshot-only` 只返回 `snapshot_integrity_checked`，明确 `source_check=not_checked`，不授予当前审批或任何证明状态。

目标版本目录使用 `mkdir(exist_ok=False)`，文件使用独占二进制创建。冲突拒绝；中途失败仅保留新的不完整目录供检查，没有 hashes.json 就不算完成，不能覆盖重试。输入/输出重叠、路径穿越、符号链接、未纳入哈希的额外文件、过期来源和被篡改 ProofPackage 均拒绝。

## 4. 真实研究导出案例

来源项目：`85720e4a-767f-4ea2-9688-a336ab0b6e75`，原 Phase 4B refinement registry 与真实 Phase 4A/4B 搜索结果；没有创建新猜想、实验、报告或审批。

| 案例 | 版本 | 完整差分行 | 保留违反行 | Dossier SHA256 |
| --- | --- | --- | --- | --- |
{rows}

{case_links}

三个案例均为 `research_only`、readiness=`blocked`。v1/v2 分目录独立保存；单调性 v2 继续保留原报告的历史违反行，明确该历史冲突是否反驳缩域版本应依据原作用域与搜索结果判断，没有删除反例。真实数据未具备精确 V 定义、有效 proof_handoff 批准与确认解析推导；相关内容保持 unresolved。

现有 EconCSLib 实际只读引用样本属于另一个项目，不能自动拼接到上述候选。真实导出中相关定理缺失明确写 unresolved；新增测试使用同项目临时 Lean 只读节点验证真实 resolver、unknown license、static_indexed/not-checked 保留与跨项目拒绝，不执行仓库代码。

## 5. Windows PowerShell 使用与人工交接

在工程根目录执行。以下检查命令已实际运行：

```powershell
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier --help
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier inspect `
  --registry .\validation\m4-4-phase-4b\registry `
  --project-id 85720e4a-767f-4ea2-9688-a336ab0b6e75 `
  --conjecture-id 761b04a9-6219-4732-b378-ba15c34abd87 --version 2 `
  --search-run .\{search.replace('/', chr(92))}
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier verify `
  --dossier .\{mono.replace('/', chr(92))}
```

重新导出应先选择新目录，避免覆盖已验收文件：

```powershell
$dossierOutput = Join-Path $PWD ('research-dossier-' + [guid]::NewGuid())
& .\.venv\Scripts\python.exe -m or_discovery.research_dossier export `
  --registry .\validation\m4-4-phase-4b\registry `
  --project-id 85720e4a-767f-4ea2-9688-a336ab0b6e75 `
  --conjecture-id 761b04a9-6219-4732-b378-ba15c34abd87 --version 2 `
  --search-run .\{search.replace('/', chr(92))} `
  --output-root $dossierOutput
```

CLI `inspect`/`export` 支持互斥的 `--package`、`--registry`、`--test-snapshot`；`--package` 身份已经绑定，不能额外覆盖 project/candidate/version。可选 `--graph-db` 与可重复的 `--related SNAPSHOT_UUID:NODE_UUID` 仅附加原有同项目阅读材料。`verify` 使用 `--dossier`，可显式 `--snapshot-only`；仅测试记录需要 `--allow-test-fixture`。成功退出 0，冲突、非法或过期输入退出 2，错误不回显秘密。

用户阅读 proof-task.md、模型、完整假设、相关结果、全部反例及数值限制，自行决定是否交给 Danus/Archon 等工具。材料中的命令只是人工说明，不会执行。用户应返回符合原 proof-task 目标和契约的 Lean 文件，外部“证明成功”文本不被接受为内核结果。

已经合法绑定 ProofPackage 的材料继续使用原 M4.6 `dispatch → receive → collect`。`--backend archon` 只选择既有本地文件交接描述，不启动 Archon；也可选择 danus。下面是本次真实跑通的**隔离测试夹具**的可重复操作示例，不能用来声称库存猜想获得证明：

```powershell
$jobOutput = Join-Path $PWD ('manual-proof-' + [guid]::NewGuid())
$job = & .\.venv\Scripts\python.exe -m or_discovery.proof_execution dispatch `
  --package .\{test_dossier.replace('/', chr(92))}\proof-package `
  --backend archon --output-root $jobOutput --allow-test-fixture | ConvertFrom-Json
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution receive `
  --job $job.job_path --proof .\{proof.replace('/', chr(92))} --allow-test-fixture
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution collect `
  --job $job.job_path --environment .\{environment.replace('/', chr(92))} --allow-test-fixture
```

未提供 `--native`。真实研究必须先满足实际假设、定义和审批条件，由原 M4.5 prepare 产生合法包；不得去掉 fixture 标记冒充真实批准。接收不等于核验；只有原 collect 调用 Lean 内核并检查依赖、公理、声明及文件绑定后才可能产生 Attestation。

## 6. 实际测试与核验结果

| 检查 | 实际结果 | 证据 |
| --- | --- | --- |
| 冻结功能定向基线 | 54 通过 | [focused-baseline.log](validation/m4-7/focused-baseline.log) |
| TDD 初始失败 | 新包未实现时 ModuleNotFoundError，随后实现 | [tdd-red.log](validation/m4-7/tdd-red.log) |
| 新增定向验收 | {targeted['total']} 通过、0 跳过 | [targeted-all.log](validation/m4-7/targeted-all.log) |
| 全项目 unittest | {full['total']} 项：{full['passed']} 通过，{full['skipped']} 可选依赖跳过，0 失败/错误；{full['seconds']} 秒 | [final-tests.log](validation/m4-7/final-tests.log) |
| 实际 CLI | 14 项通过，包含新入口、冲突、快照模式、旧根入口、控制台版本、M4.6 帮助 | [cli-results.json](validation/m4-7/cli-results.json) |
| 真实研究案例 | 3 个完整 Dossier；均保留数值/未证明标记 | [acceptance.json](validation/m4-7/acceptance.json) |
| 人工返回正确 Lean 文件 | 原内核返回 proof_kernel_verified；scope=isolated_test_fixture | [本次 Attestation]({Path(success['attestation_path']).relative_to(ROOT).as_posix()}) |
| 人工返回错误 Lean 文件 | proof_compile_failed，无 Attestation | [失败 collection]({Path(failure['record_path']).relative_to(ROOT).as_posix()}) |
| 来源冻结 | {freeze['checked_files']} 文件 SHA256 一致，0 修改/缺失；Git 无已跟踪差异 | [baseline-files.json](validation/m4-7/baseline-files.json) |
| 机器汇总 | 来源/输出哈希、链接、测试与限制 | [verification.json](validation/m4-7/verification.json) |

25 个新增测试覆盖完整 AST、数学假设缺失、定义未解析、原 Lean 声明一致、全部反例（含第 21 项以后）、源文件与归档/ProofPackage 篡改、重新写哈希后的视图修改、不同版本隔离、冲突不覆盖、共享库跨项目隔离、unknown 许可证、current/snapshot-only 区分、返回 Lean 成功/失败及无 LLM/Agent 调用。手工路径适配中修复了一项 Windows 临时目录短路径/长路径断言；未修改既有代码来规避失败。

沿用现有固定 Lean 环境，未安装工具链。成功记录的 proof SHA256=`{success['proof_sha256']}`，Attestation content hash=`{success['attestation_hash']}`。成功夹具核验的 formal_verification 只适用于 isolated_test_fixture；`research_formal_verification=false`，三个真实研究候选及其 Dossier 始终未证明。

## 7. 新增文件清单

{new_files}

- 本报告：`M4_7_IMPLEMENTATION.md`。
- `validation/m4-7/`：独占创建的 baseline-files.json、TDD/定向/全量测试日志、acceptance.py、check_cli.py、finalize.py、acceptance.json、cli-results.json、verification.json。
- 真实材料：`validation/m4-7/research-dossier/` 三个版本目录。
- 隔离夹具与回收日志：`validation/m4-7/TEST_ONLY-dossier/`、`cli/`、`manual-return-jobs/`、`TEST_ONLY-returned.lean`、`TEST_ONLY-wrong.lean`。
- 机器汇总记录本次产物完整文件路径、字节数和 SHA256；自身不纳入自引用哈希。早期定向失败日志也保留，未被覆盖。

没有修改或删除任何既有文件；未修改根 CLI、README、历史报告、EconCSLib、私有配置或既有知识库。未创建新 KG 节点或正式 Theorem，未更改猜想/审批/旧 Attestation。

## 8. 限制与技术决策

- 材料整理是确定性视图，不负责数学证明、缺失解析推导、假设发明或从实验表推导精确 V；未解析项明确阻止形成伪造证明任务。
- 相关定理只接受显式已有、同项目 snapshot/node，不全库扫描；静态索引和 unknown 许可证不被升级。
- 单来源沿用 SourcePolicy 64 MiB、总来源/输出各 128 MiB 上限；超限报错，没有截断反例后声称完整导出。
- live 验证需要原来源路径；移动后的 snapshot-only 保证快照和视图绑定，不验证现时授权。共享 SQLite 原始字节省略且记录原因，选中项目记录仍完整保留。数据库任意变动会保守判为来源变化。
- 哈希是完整性与溯源校验，不是签名或独立的形式证明。Attestation 仍由已存在的可信验证路径产生。
- 现有 M4.6 核验器沿用受审查的 Lean core 封闭 tactic 白名单和文件契约（如 intro、rfl、constructor、decide）；不支持任意 mathlib 工程或外部 Agent 生成的任意代码。本次没有扩大执行边界。
- 本地已安装固定 Lean 环境可用于人工返回文件核验；未安装 Danus/Archon，不调用其 API，不启动外部 Agent，不执行生成命令，不调用付费 LLM。

本次完成后停止，等待人工验收；下一步应由研究者审查真实候选的模型定义、假设与反例，再独立决定证明工具和正式交接。

## 9. 实际检查的既有文件

{checked_sources}
'''

link_checks.extend(links_in(REPORT, report))
assert all(item['exists'] for item in link_checks), [item for item in link_checks if not item['exists']]
with REPORT.open('x', encoding='utf-8', newline='\n') as stream: stream.write(report)
artifacts = []
files = [REPORT, *source_files, *test_files]
files += [file for file in OUT.rglob('*') if file.is_file() and '__pycache__' not in file.parts]
for file in sorted(set(files)):
    artifacts.append({'path': str(file), 'bytes': file.stat().st_size, 'sha256': sha(file)})
record = {
    'schema_version': 1, 'record_type': 'milestone_4_7_verification', 'created_at': now, 'status': 'passed',
    'workspace': str(ROOT), 'python_version': sys.version.split()[0], 'venv': str(ROOT / '.venv'),
    'base_revision': baseline['head'], 'business_code_changes': [], 'frozen_sources': freeze,
    'tests': {'frozen_focused_baseline': baseline_tests, 'new_targeted': targeted, 'full_regression': full,
              'cli': cli['count'], 'cli_all_passed': cli['all_passed']},
    'real_cases': cases, 'archive_verification': archive_checks,
    'links': {'checked': len(link_checks), 'broken': [], 'checks': link_checks},
    'manual_returns': [item['collection'] for item in acceptance['manual_returns']],
    'proof_package_reused_without_modification': True, 'kernel_validation_reused': 'M4.6 ProofExecutionService.collect',
    'paid_api_calls': 0, 'external_agent_executions': 0, 'real_approvals_created': 0,
    'research_theorems_created': 0, 'research_formal_verification': False, 'formal_verification': False,
    'existing_attestations_modified': 0, 'new_success_attestation_scope': attestation['verification_scope'],
    'audit_source_files': [str(ROOT / item) for item in audit_sources],
    'new_python_files': [str(file) for file in [*source_files, *test_files]],
    'limitations': ['Real research candidates remain unresolved and not proof-handoff authorized.',
        'Unlinked EconCSLib material is not automatically attached across projects.',
        'Source paths are required for live authorization; snapshot-only does not grant it.',
        'Shared SQLite bytes are omitted; selected project records and database hashes are preserved.',
        '64 MiB per source and 128 MiB source/output limits fail instead of truncating.',
        'The existing Lean core closed-tactic policy is reused; arbitrary Lean/mathlib projects are not accepted.',
        'Hashes are not signatures or mathematical proof.'],
    'report': str(REPORT), 'artifacts': artifacts,
}
with VERIFICATION.open('x', encoding='utf-8', newline='\n') as stream:
    json.dump(record, stream, ensure_ascii=False, indent=2, allow_nan=False); stream.write('\n')
print(json.dumps({'status': record['status'], 'tests': full, 'new_tests': targeted['total'],
                  'freeze': freeze, 'links': len(link_checks), 'artifacts': len(artifacts),
                  'report': str(REPORT), 'verification': str(VERIFICATION)}, ensure_ascii=False, indent=2))
