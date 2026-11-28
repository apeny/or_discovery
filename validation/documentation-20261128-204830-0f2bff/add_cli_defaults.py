"""Attach exact argument metadata, including defaults absent from argparse help."""
import json
from pathlib import Path

OUT=Path(__file__).resolve().parent; ROOT=OUT.parents[1]
path=ROOT/'docs/cli-reference.md'; text=path.read_text(encoding='utf-8')
commands=json.loads((OUT/'cli-index.json').read_text(encoding='utf-8'))
def cell(value): return str(value).replace('|','\\|').replace('\n','<br>')
for item in commands:
    label=item['entry']+(' '+' '.join(item['command']) if item['command'] else '（根帮助）')
    needle='#### '+label+'\n\n```text\n'+item['help'].rstrip()+'\n```\n'
    assert text.count(needle)==1,label
    rows=['','参数元数据（源码默认值，环境覆盖规则见配置指南）：','','| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |','| --- | --- | --- | --- | --- | --- |']
    for a in item['arguments']:
        if a['dest']=='help': continue
        name=', '.join(a['options']) or a['dest']
        kind=a['type'] or {'_StoreTrueAction':'布尔开关','_StoreFalseAction':'布尔开关','_AppendAction':'可重复文本','_VersionAction':'版本退出'}.get(a['kind'],'文本')
        default='不设置；沿用父值（若有）' if a['default']=='==SUPPRESS==' else '必须提供' if a['required'] else json.dumps(a['default'],ensure_ascii=False)
        choices='—' if a['choices'] is None else json.dumps(a['choices'],ensure_ascii=False)
        rows.append('| `'+cell(name)+'` | '+cell(kind)+' | '+('是' if a['required'] else '否')+' | `'+cell(a['nargs'])+'` | '+cell(default)+' | '+cell(choices)+' |')
    text=text.replace(needle,needle+'\n'.join(rows)+'\n')
text=text.replace('帮助列出精确的位置参数、必选项、枚举、默认值和互斥形式','帮助及参数元数据表列出精确的位置参数、必选项、枚举、默认值和互斥形式')
path.write_text(text,encoding='utf-8',newline='\n')
print('Added defaults/choices tables for',len(commands),'command paths.')
