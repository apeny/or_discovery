"""Build reference appendices from inspected repository AST and CLI snapshots."""
import ast
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent; DOCS=ROOT/'docs'
modules=json.loads((OUT/'source-index.json').read_text(encoding='utf-8')); commands=json.loads((OUT/'cli-index.json').read_text(encoding='utf-8'))
def table(text): return str(text).replace('|','\\|').replace('\n','<br>')
def update_marker(path,marker,content):
    original=path.read_text(encoding='utf-8'); assert original.count(marker)==1
    path.write_text(original.replace(marker,content),encoding='utf-8',newline='\n')

api=[]; public_count=0
for module in modules:
    classes=[c for c in module['classes'] if not c['name'].startswith('_')]
    if not classes and not module['functions']: continue
    api+=['### '+module['module'],'','[源码](../'+module['path']+')','']
    if module['doc']: api+=[module['doc'].strip(),'']
    for c in classes:
        api+=['#### '+c['name'],'','基类：`'+', '.join(c['bases'])+'`。' if c['bases'] else '类；构造与方法如下。','']
        if c['fields']: api+=['字段结构见[数据契约](data-contracts.md)的同名完整模块项。','']
        for f in c['methods']:
            decorated=', '.join(f['decorators']); signature=c['name']+'.'+f['signature']; public_count+=1
            api+=['```text',signature,'```','']
            if decorated: api+=['装饰器：`'+decorated+'`。','']
            if f['doc']: api+=[f['doc'].strip(),'']
    for f in module['functions']:
        public_count+=1; api+=['```text',f['signature'],'```','']
        if f['doc']: api+=[f['doc'].strip(),'']
update_marker(DOCS/'python-api.md','<!-- GENERATED_API -->','\n'.join(api))

fields=[]; dataclass_count=0
for module in modules:
    for c in module['classes']:
        if c['name'].startswith('_') or not c['fields']: continue
        dataclass_count+=1; fields+=['### '+module['module']+'.'+c['name'],'','[源码](../'+module['path']+')','','| 字段 | Python 类型 | 源码默认表达式 |','| --- | --- | --- |']
        for f in c['fields']: fields+=['| `'+f['name']+'` | `'+table(f['type'])+'` | '+('`'+table(f['default'])+'`' if f['default'] is not None else '无默认；通常为构造必填')+' |']
        fields+=['']
fields+=['### 核心闭合字段集','','下列名称均从当前源码常量直接读取；具体字段类型、不变量和嵌套契约由链接的校验器执行。','']
from or_discovery.conjectures import validation as validation
from or_discovery.conjectures import patterns
from or_discovery.conjectures.counterexample_search import models as search_models
from or_discovery.proof_preparation import models as proof_models
from or_discovery.proof_execution import transport
objects=[(validation,'ENVELOPE_KEYS'),(validation,'BUNDLE_KEYS'),(patterns,'PATTERN_KEYS'),(patterns,'COVERAGE_KEYS'),
    (search_models,'SPEC_KEYS'),(search_models,'COMMON'),(proof_models,'OBLIGATION_KEYS'),(proof_models,'ATTESTATION_KEYS'),
    (transport,'REQUEST_KEYS'),(transport,'RESPONSE_KEYS')]
for module,name in objects:
    path=Path(module.__file__).relative_to(ROOT).as_posix()
    fields+=['#### '+module.__name__+'.'+name,'','[校验源码](../'+path+')','','```text',', '.join(sorted(getattr(module,name))),'```','']
# Also extract payload field lists from actual strict _obj calls in core validators.
for relative in ('conjectures/generation_models.py','conjectures/review_models.py','conjectures/refinement/models.py'):
    path=ROOT/'src/or_discovery'/relative; tree=ast.parse(path.read_text(encoding='utf-8'))
    for fn in [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name.startswith('validate_')]:
        for call in ast.walk(fn):
            if not isinstance(call,ast.Call) or not isinstance(call.func,ast.Attribute) or call.func.attr!='_obj' or len(call.args)<3: continue
            try: names=ast.literal_eval(call.args[1]); label=ast.literal_eval(call.args[2])
            except (ValueError,TypeError): continue
            if not isinstance(names,set) or not isinstance(label,str) or len(names)<9: continue
            fields+=['#### '+relative+' / '+label,'','[校验源码](../'+path.relative_to(ROOT).as_posix()+')','','```text',', '.join(sorted(names)),'```','']
update_marker(DOCS/'data-contracts.md','<!-- GENERATED_FIELDS -->','\n'.join(fields))

intro='''# 完整 CLI 命令参考

[文档索引](README.md) · [Windows 手册](windows-user-guide.md) · [数据契约](data-contracts.md)

本参考由当前源码的 argparse 解析器生成；包含 11 个模块入口和 106 个命令路径（计入父命令及 ask/continue、history/show 等别名）。每个路径均另外以真实 `python -m ... --help` 执行检查。帮助列出精确的位置参数、必选项、枚举、默认值和互斥形式；这不等于所有具有副作用的命令都在文档任务中实际执行。

## 入口与参数位置

在项目根目录，以 PowerShell `& .\\.venv\\Scripts\\python.exe -m <模块> ...` 调用。唯一安装的 console script 是 `or-discovery`，等价根 `or_discovery`；其他阶段使用模块入口，不能凭空写成根子命令。

| 入口 | 用途 |
| --- | --- |
| or_discovery / or-discovery | 项目、导入、LLM、Library Hub、Agent、KG |
| or_discovery.research | 兼容旧单次 CSV run/show |
| or_discovery.experiments | DP 单次、网格、复现、比较、导出、关联 |
| or_discovery.discovery | 实际点性质、动作集合、反例、敏感性、报告 |
| or_discovery.conjectures | evidence inspect-report/close/verify；patterns mine |
| or_discovery.conjectures.generation | 离线 Mock 候选 run/show/runs |
| or_discovery.conjectures.review | 新 review 库迁移、Critic、人工 decide、show |
| or_discovery.conjectures.search | Phase 4A run/verify/show |
| or_discovery.conjectures.refine | Phase 4B run/analyze/show/verify |
| or_discovery.proof_preparation | 门禁、IR/包、dry-run handoff、Lean verify、Attestation |
| or_discovery.proof_execution | M4.6 capabilities/dispatch/receive/collect/run |

根入口 `--env-file` 放在 `agent`、`llm` 等子命令前；research/proof_execution 各自的 --env-file 也放在子命令前。`agent --memory`、`library --registry`、`graph --db` 应放在对应 group 后；这些配置也有源码保留的子命令隐藏复写参数。experiments/discovery 的 --root 等根选项也允许其保留的隐藏复写形式。下面隐藏参数表会明确列出，不把它误当成帮助遗漏的实现能力。

所有写入命令需明确新文件/新目录或追加记录身份，禁止覆盖已有记录。引用 ID、哈希、批准来源及复杂 JSON 需要来自真实产物，帮助能被调用不表示任意参数组合都合法。生成和修订默认 Mock，反例搜索为数值证据。

## 退出码

大部分根、CSV、实验、发现、猜想入口：0 为操作成功，2 为无效/过期输入、输出冲突或未完成结果；在模式特有状态下应同时读 JSON。argparse 帮助为 0，语法错误为 2。

| 入口 | 特殊返回码 |
| --- | --- |
| proof_preparation | 3=readiness 非 ready；4=原生后端 unsupported；5=核验未通过；2=输入/路径异常 |
| proof_execution | 3=waiting_for_proof（dispatch 正常发布也返回 3）；4=请求 native 被拒绝；5=返回拒绝/失效/核验失败；2=输入/输出冲突 |

proof_execution 的 capabilities 返回 native_execution_supported=false；`--native` 不执行真实 Agent。M4.5 handoff 默认 dry_run=true 且没有关闭 dry-run 的命令开关；它不等同于 M4.6 自动文件接收。

## 源码提取的完整命令帮助

下面 `text` 围栏是实际解析器帮助，不是可直接执行的 PowerShell 脚本。把其命令替换为 `.venv` Python 调用并填入真实参数；方括号是帮助语法，不要逐字当参数。互斥组和父命令的全局选项应结合对应父级帮助阅读。

'''
parts=[intro]; entries=[]
for item in commands:
    if item['entry'] not in entries:
        entries.append(item['entry']); parts+=['### 入口 '+item['entry'],'','[对应源码](../src/'+item['module'].replace('.','/')+'.py) + 上述参数位置约定。','']
    label=item['entry']+(' '+' '.join(item['command']) if item['command'] else '（根帮助）')
    parts+=['#### '+label,'','```text',item['help'].rstrip(),'```','']
    hidden=[a for a in item['arguments'] if a['help']==argparse.SUPPRESS]
    if hidden:
        parts+=['保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：','']
        parts+=['- `'+', '.join(a['options'])+'` → `'+a['dest']+'`。' for a in hidden]; parts+=['']
with (DOCS/'cli-reference.md').open('x',encoding='utf-8',newline='\n') as stream: stream.write('\n'.join(parts))
print(json.dumps({'api_signatures':public_count,'field_objects':dataclass_count,'cli_paths':len(commands)},ensure_ascii=True))
