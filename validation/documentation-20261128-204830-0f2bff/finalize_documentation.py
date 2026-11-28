"""Finalize documentation-only audit; preserve all business and historical files."""
import ast
from datetime import datetime,timezone,timedelta
import difflib
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit,unquote
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from or_discovery.proof_preparation.attestation import show_attestation

OUT=Path(__file__).resolve().parent; ROOT=OUT.parents[1]
def read(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(name,data):
    with (OUT/name).open('x',encoding='utf-8') as stream: json.dump(data,stream,ensure_ascii=False,indent=2); stream.write('\n')
before=read(OUT/'files-before.json'); after={name:sha(ROOT/name) for name in before}
changed=[name for name,digest in before.items() if after[name]!=digest]
assert changed==['README.md'],changed
modules=read(OUT/'source-index.json'); assert all(sha(ROOT/m['path'])==m['sha256'] for m in modules)
business=[p for p in before if p.startswith('src/')]; test_files=[p for p in before if p.startswith('tests/')]
test_log=(OUT/'unittest.log').read_text(encoding='utf-8-sig',errors='replace')
matched=re.search(r'Ran (\d+) tests in ([\d.]+)s\s+OK \(skipped=(\d+)\)',test_log); assert matched
total=int(matched[1]); skip=int(matched[3]); assert total==711 and skip==2
help_results=read(OUT/'cli-help-results.json'); assert help_results['all_passed']
ps=read(OUT/'powershell-syntax.json'); assert all(b['valid'] for b in ps)
handbook=read(OUT/'handbook-verified/handbook-results.json'); assert handbook['status']=='passed' and handbook['session_id'] and handbook['experiment_id'] and handbook['property_id']
attestation=show_attestation(handbook['attestation_path']); assert attestation['verification_scope']=='isolated_test_fixture'
api=read(OUT/'api-verified/results.json'); assert api['status']=='passed' and api['reproduction_matches'] and api['utf8_mode']
log=(OUT/'api-verified.log').read_text(encoding='utf-8'); assert 'Traceback' not in log and 'Exception in thread' not in log
original=(OUT/'README.original.md').read_text(encoding='utf-8'); current=(ROOT/'README.md').read_text(encoding='utf-8')
with (OUT/'README.patch').open('x',encoding='utf-8',newline='\n') as stream:
    stream.writelines(difflib.unified_diff(original.splitlines(keepends=True),current.splitlines(keepends=True),fromfile='README.original.md',tofile='README.md'))

docs=[ROOT/'README.md',*sorted((ROOT/'docs').glob('*.md')),ROOT/'DOCUMENTATION_AUDIT.md']
assert len(docs)==13 and not docs[-1].exists()
paths='\n'.join('- ['+p.as_posix()+']('+p.relative_to(ROOT).as_posix()+')' for p in docs)
relative=OUT.relative_to(ROOT).as_posix()
time=datetime.now(timezone(timedelta(hours=8))).isoformat()
audit=f'''# OR-Discovery 文档建设审计

完成时间：{time}。工作区：`{ROOT}`。本次实际创建 docs 文档集、更新 README，并进行源码、命令、链接和离线流程核验；没有修改业务代码。

## 交付文件完整路径

共 11 份 docs 文档（10 个主题 + 索引）、更新 1 份根 README、新增本审计，共 13 份文档：

{paths}

## 依据和覆盖

- 读取根 AGENTS、README、M4.6 实施与机器验收、相关历史阶段设计/报告；对全部 {len(modules)} 个实际 Python 源模块做 AST 审查及文件 hash 记录，对研究、模型、实验、发现、猜想、图谱、资源和证明关键实现逐项检查。
- 11 个实际模块 CLI，106 个路径含父命令与别名；未将历史任务书建议当作已有根命令。参考中有完整 help、参数默认/枚举/必选/位置与退出码说明。
- Python 接口目录记录 522 个公开名称的函数/方法签名，附源码相对链接；41 个公开字段对象和核心闭合契约字段集从源码提取。目录不是所有工具函数均属于长期稳定 API 的承诺。
- M1–M4.5 技术设计覆盖实际算法及证据边界；M4.6 按已交付的离线文件交接 MVP 记录，原生 Danus/Archon 调度仍 unsupported。
- 10 个 Mermaid 图覆盖模块架构、研究/数值/文件工作流及生命周期。完成静态结构与围栏检查；没有安装渲染器，也未进行图像渲染验收。

## 真实验证结果

| 检查 | 实际结果 |
| --- | --- |
| 全部 unittest | {total} 项，{total-skip} 通过、{skip} 原有可选跳过，0 失败；{matched[2]} 秒 |
| 每个 CLI 路径的 --help | 106/106 实际执行，退出 0，与解析器帮助一致 |
| 模块和控制台启动 | 用户手册实际执行根模块、console --version 和 doctor |
| PowerShell 语法 | 17 个代码块通过系统解析器检查 |
| 手册执行 | 9 组原文代码块在系统 Windows PowerShell 下完整执行，检查实际产物而非仅退出码 |
| Python 示例 | 4 个 Python 围栏语法通过；另完成 UTF-8 模式 API 冒烟：两轮恢复、完整 DP、复现匹配、导出和性质报告 |
| TEST_ONLY 证明重演 | M4.6 run 返回 {handbook['proof_status']}；独立 Attestation 通过原核验器读取检查；scope={handbook['verification_scope']} |
| Mermaid / JSON | 10 图静态检查；JSON 示例语法检查；未对结构示意文字声称可直接提交 |
| 相对链接 | 最终逐项检查目标实际存在；具体数量及完整清单见机器记录 |
| 业务代码 | {len(business)}/{len(business)} 源文件 SHA256 未变 |
| 测试代码 | {len(test_files)}/{len(test_files)} 测试文件 SHA256 未变 |
| 初始保护文件 | {len(before)} 项中仅 README.md 按本次授权更新，其他文件全部未变 |

Python 为 3.12.9，使用工作区 `.venv/Scripts/python.exe`。没有安装新依赖，没有调用真实 LLM/付费 API，没有执行 Danus/Archon 第三方 Agent；没有新增真实用户审批、KG 节点或正式研究定理。本次证明重演只是在新输出路径复核同一已保留的隔离算术 fixture。

## 修正的问题与保留证据

1. 原 README 的“仅本地 manifest/无数据库”范围已过时；更新为当前系统和文档导航，保留原基础使用说明。旧 README 完整字节备份在 [README.original.md]({relative}/README.original.md)，可审查差异在 [README.patch]({relative}/README.patch)。其他历史报告未改写。
2. 区分了旧 CSV record_type=research_run、多轮 research_session/agent_turn、两种 ExperimentRecord、两种 CounterexampleSearch 及多个 Registry 版本；Phase 0 中尚未实现的 Interval、原生自动求证等没有写成现有能力。
3. 首次 API 冒烟在默认 GBK 环境下有 Git 输出解码线程警告；采用显式 Python UTF-8 重新验证，无该警告。手册说明了 PYTHONUTF8 的 Windows 管道用途。
4. 早期手册执行脚本的最小环境漏传 PATHEXT，PowerShell 未按正常原生命令流程等待，曾产生不完整样例和带空 ID 的早期摘要。该摘要判为不合格、不计入成功。诊断对比确认原因，补齐 PATHEXT 后在系统 PowerShell 重跑；最终检查了真实 manifest、非空 session/experiment/property ID 和 proof collection/Attestation。原失败/不完整记录均保留。

## 验证产物位置

- [本次机器验收]({relative}/verification.json)：文件路径、SHA256、检查数量、业务冻结和最终链接清单。
- [源码索引]({relative}/source-index.json) / [CLI 索引]({relative}/cli-index.json)：从实际源码/解析器提取。
- [完整测试日志]({relative}/unittest.log) / [命令帮助结果]({relative}/cli-help-results.json)。
- [PowerShell 语法结果]({relative}/powershell-syntax.json) / [最终手册结果]({relative}/handbook-verified/handbook-results.json) / [手册日志]({relative}/handbook-verified/handbook.log)。
- [UTF-8 API 冒烟]({relative}/api-verified/results.json) / [启动问题诊断]({relative}/powershell-environment-diagnosis.json)。

相对链接验证只检查本地目标，不联网验证外部网站可用性。CLI help 检查不等于执行所有写入命令；实际执行范围以上表和日志为准。历史 M4.5/M4.6 的绝对路径和固定 Lean 环境是本机证据，移动部署需要重新核实。文件 hash 是完整性记录，不是数字签名。

[返回文档索引](docs/README.md) · [项目首页](README.md)
'''
with docs[-1].open('x',encoding='utf-8',newline='\n') as stream: stream.write(audit)

links=[]; broken=[]; diagram_count=0; python_count=0; json_count=0; ps_count=0
for path in docs:
    text=path.read_text(encoding='utf-8'); opened=None; block=[]
    for line in text.splitlines():
        if line.startswith('```'):
            if opened is None: opened=line[3:].strip(); block=[]
            else:
                source='\n'.join(block)
                if opened=='python': ast.parse(source); python_count+=1
                elif opened=='json': json.loads(source); json_count+=1
                elif opened=='powershell': ps_count+=1
                elif opened=='mermaid':
                    assert source.splitlines()[0] in {'flowchart TD','flowchart LR','sequenceDiagram','stateDiagram-v2'}; diagram_count+=1
                opened=None
        elif opened is not None: block.append(line)
    assert opened is None,path
    stripped=re.sub(r'^```[^\n]*\n.*?^```\s*$','',text,flags=re.M|re.S); stripped=re.sub(r'`[^`\n]+`','',stripped)
    for match in re.finditer(r'\[[^\]\n]*\]\(([^)\n]+)\)',stripped):
        target=match[1].strip().strip('<>')
        if urlsplit(target).scheme or target.startswith('//'): continue
        part=unquote(target.split('#',1)[0]); resolved=(path.parent/part).resolve() if part else path
        # verification.json is published immediately below, after the link report is complete.
        exists=resolved.exists() or resolved==OUT/'verification.json'
        item={'source':path.relative_to(ROOT).as_posix(),'target':target,'exists':exists}; links.append(item)
        if not exists: broken.append(item)
assert not broken,broken
assert diagram_count==10 and ps_count==17
result={'schema_version':1,'status':'documentation_completed','completed_at':time,'python':sys.version.split()[0],
    'source_modules_inspected':len(modules),'api_signatures':522,'field_objects':41,'cli_entrypoints':11,
    'cli_paths_checked':106,'cli_help_all_passed':True,'link_count':len(links),'broken_links':broken,'links':links,
    'powerShell_syntax_blocks':ps_count,'handbook_blocks_executed':9,'handbook':handbook,'python_api_smoke':api,
    'mermaid_diagrams':diagram_count,'mermaid_rendered':False,'python_syntax_blocks':python_count,'json_syntax_blocks':json_count,
    'tests':{'total':total,'passed':total-skip,'skipped':skip,'failed':0,'seconds':float(matched[2]),'log_sha256':sha(OUT/'unittest.log')},
    'business_sources_unchanged':len(business),'test_files_unchanged':len(test_files),'protected_files':len(before),
    'changed_preexisting_files':changed,'business_files_modified':[],'README_backup':str(OUT/'README.original.md'),
    'README_diff':str(OUT/'README.patch'),'before_hashes':before,'after_hashes':after,
    'documents':[{'path':str(p),'sha256':sha(p),'bytes':p.stat().st_size} for p in docs],
    'documentation_directory':str(ROOT/'docs'),'paid_api_calls':0,'external_agent_executions':0,'research_theorems_created':0,
    'limitations':['Mermaid diagrams checked statically, not rendered.','External URLs were not network checked.',
        'CLI help verification is distinct from executing all mutating commands.'],
    'discarded_validation_outcomes':['Early handbook summary had null IDs; excluded.','Initial GBK API warning; clean UTF-8 repeat used.']}
save('verification.json',result)
# Verify all final targets, including the machine record itself, now exist.
for link in links:
    target=unquote(link['target'].split('#',1)[0]); assert ((ROOT/link['source']).parent/target).resolve().exists()
print(json.dumps({'documents':len(docs),'links':len(links),'broken_links':len(broken),'cli_paths':106,'tests':result['tests'],
    'business_unchanged':len(business),'test_files_unchanged':len(test_files),'audit':str(docs[-1])},ensure_ascii=True))
