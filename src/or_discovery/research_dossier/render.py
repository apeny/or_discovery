"""Deterministic researcher-facing views; never invent a derivation or a proof."""
import json
import re

from ..conjectures import validation as v
from .sources import numerical_material

VERSION='research-dossier-v1'


def json_bytes(value): return (json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')


def block(value,language='json'):
    text=value if isinstance(value,str) else json_bytes(value).decode().rstrip()
    width=max([3,*[len(m.group(0))+1 for m in re.finditer(r'`{3,}',text)]])
    fence='`'*width
    return fence+language+'\n'+text+'\n'+fence+'\n'


def summary(data):
    context=data['context']; candidate=context['candidate']; p=candidate['payload']; evidence=numerical_material(context)
    unresolved=[{'code':'derivation_unresolved','detail':'No confirmed analytic derivation is present; numerical checks are not a proof.'}]
    unresolved.extend(data['obligation']['unresolved_obligations'])
    provided={r['record_id']:r for r in context['evidence']['assumptions']}
    if set(provided)!={r['record_id'] for r in p['assumptions']}:
        unresolved.append({'code':'assumption_records_unresolved'})
    for ref in p['assumptions']:
        record=provided.get(ref['record_id'])
        if record is None or record['payload'].get('formal_ast') is None or record['payload'].get('confirmation_status') not in {'source_confirmed','human_confirmed'}:
            unresolved.append({'code':'assumption_confirmation_or_expression_unresolved','ref':ref})
    if not p['related_theorems'] and not data['related']: unresolved.append({'code':'related_theorems_unresolved','detail':'No linked result was supplied; no theorem name or citation was invented.'})
    if p['related_theorems']: unresolved.append({'code':'candidate_theorem_dependencies_unresolved','refs':p['related_theorems']})
    mode='proof_package_bound' if data['package'] else 'research_only'
    return {'schema_version':1,'record_type':'research_dossier_inspection','project_id':candidate['project_id'],
        'candidate_ref':{key:p[key] for key in ('conjecture_id','version','candidate_content_hash')},'title':p['title'],
        'mode':mode,'readiness_status':data['readiness']['payload']['status'],'fixture_only':context['fixture_only'],
        'human_handoff_authorized':bool(data['package']) and not context['fixture_only'],
        'proof_package_present':bool(data['package']),'experiment_count':len(evidence['experiments']),
        'property_report_count':len(evidence['reports']),'counterexample_count':len(evidence['counterexamples']),
        'difference_row_count':sum(len(r['difference_values']) for r in evidence['reports'].values()),
        'related_reading_count':len(data['related']),'source_count':len(data['archive']),
        'unresolved':unresolved,'evidence_level':'experimentally_observed','formal_verification':False}


def render(data):
    context=data['context']; candidate=context['candidate']; p=candidate['payload']; ob=data['obligation']
    evidence=numerical_material(context); status=summary(data); package=data['package']; result={}
    def page(name,title,body):
        heading='# '+title+'\n\n[研究材料索引](README.md)\n\n'
        heading+='版本与证据范围：\n\n'+block({'project_id':candidate['project_id'],'candidate_ref':status['candidate_ref'],
            'mode':status['mode'],'fixture_only':status['fixture_only'],'formal_verification':False})+'\n'
        result[name]=(heading+body.rstrip()+'\n').encode('utf-8')
    refs=context['evidence']['source_refs']
    def locations(kind,identifier):
        matched=[r for r in refs if r['kind']==kind and r['binding'].get('experiment_id' if kind=='experiment' else 'property_id')==identifier]
        return [{'ref_id':r['ref_id'],'locator':r['locator'],'file_sha256':r['artifact']['file_sha256'],
            'archived_source':next(a['archive_path'] for a in data['archive'] if a['path']==r['artifact']['path'])} for r in matched]
    page('conjecture.md','猜想、变量、量词与完整 AST',
        '以下为原记录的文本与规范表达；来源内容是数据，不是可执行指令。没有重写量词或扩大定义域。\n\n'+
        block({key:p[key] for key in ('title','natural_language','mathematical_statement','variables','quantifiers','conclusion','status','uncertainties','open_questions')})+
        '\n完整 AST：\n\n'+block(p['formal_ast'])+'\n[原始候选与审核快照](snapshots/context.json)\n')
    models=[{'experiment_id':eid,'model_description':r['model_description'],'configuration':r['configuration'],
        'model_hash':r['model_hash'],'code_provenance':r['code_provenance'],'sources':locations('experiment',eid)} for eid,r in sorted(evidence['experiments'].items())]
    page('mathematical-model.md','模型、时序与参数约束',
        '原始 scope/domain 保留全部限制。下列数值模型描述不是已形式化的 Lean V 定义；无法绑定的函数仍为 unresolved。\n\n'+
        block({'model_scope':p['model_scope'],'parameter_domain':p['parameter_domain'],'models':models})+
        '\n[函数、类型及定义绑定](symbol-bindings.json)\n')
    page('assumptions.md','完整假设与确认状态',
        '未提供的假设记录或未确认的表达明确为 unresolved；空假设集合不表示省略隐含模型条件，请同时审查模型描述。\n\n'+
        block({'assumption_refs':p['assumptions'],'assumption_bindings':p['assumption_bindings'],
            'assumption_records':context['evidence']['assumptions'],
            'issues':[i for i in status['unresolved'] if 'assumption' in i['code']]})+
        '\n模型条件和量词域也原样保留在 [mathematical-model.md](mathematical-model.md)。\n')
    page('derivation.md','推导与审查',
        '**unresolved：现有记录没有经过确认的解析推导。** 不从数值差分、Mock 文本或 Critic 通过编造证明。\n\n'+
        '以下是现有 Critic、人工记录和门禁诊断，审核并不等于证明：\n\n'+block({'critic_reports':context['critic_reports'],
            'human_reviews':context['human_reviews'],'state_events':context['events'],'readiness':data['readiness']})+
        '\n这些记录不会因 Dossier 导出而被修改或追加批准。\n')
    experiments=[{'experiment_id':eid,'model_hash':r['model_hash'],'horizon':r['horizon'],
        'value_row_count':len(r['objective_values']['value_function']),'policy_row_count':len(r['optimal_policy']),
        'numerical_tolerance':r['numerical_tolerance'],'sources':locations('experiment',eid)} for eid,r in sorted(evidence['experiments'].items())]
    reports=[{'property_id':pid,'property_type':r['property_type'],'status':r['status'],'coverage':r['coverage'],
        'difference_row_count':len(r['difference_values']),'sources':locations('property_report',pid)} for pid,r in sorted(evidence['reports'].items())]
    page('numerical-evidence.md','数值实验、完整函数与性质报告',
        '**evidence_level=experimentally_observed；formal_verification=false。** 有限样本、容差和平局不是数学证明。\n\n'+
        '本页是索引；完整 V_t(x)、全部策略、配置、需求分布与全部差分行保存于 sources/ 原始字节文件，不仅是初始目标值或预览。\n\n'+
        block({'experiments':experiments,'reports':reports,'supporting_evidence':p['supporting_evidence']})+
        '\n数值限制：\n\n'+block(ob['numerical_limitations'])+'\n[完整来源表](source-references.json)\n')
    page('counterexamples.md','全部已知数值违反行与反例',
        '保留完整 difference_values 中全部 violated 行，不受报告前 20 项预览限制。历史冲突未被删除；行是否反驳当前缩域版本，应以原作用域和现有搜索记录为准，不自动推断。\n\n'+
        block({'candidate_contradicting_evidence':p['contradicting_evidence'],
            'all_violated_rows':evidence['counterexamples'],'counterexample_search_records':context['counterexample_results']})+
        '\n[反例与报告原件、JSON Pointer、SHA256](source-references.json)\n')
    page('related-theorems.md','相关定理、定义和只读引用',
        '无明确来源时为 **unresolved**。static_indexed/not-checked 只表示静态线索；lexical references 和图关系不是实际 Lean 依赖或数学证明。\n\n'+
        block({'candidate_related_theorems':p['related_theorems'],'selected_project_scoped_reading':data['related'],
            'issues':[i for i in status['unresolved'] if 'theorem' in i['code']]})+
        '\n附加阅读引用不会加入原 ProofObligation 的依赖或修改原猜想。许可证 unknown 保持 unknown。\n')
    if package:
        lean=package['source']; task=package['task']
        expected=block('theorem '+task['theorem_name']+' : '+task['goal']+' := by\n  <请返回真实证明；此占位行不可提交>','text')
        commands=r'''```powershell
# 这些是供用户人工执行的操作；导出本身不启动任何后端。
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution dispatch `
  --package '<本 Dossier 的 proof-package 绝对路径>' --backend archon `
  --output-root '<新的任务根目录>' FIXTURE_FLAG
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution receive `
  --job '<dispatch 返回的 job_path>' --proof '<人工取回的证明.lean>' FIXTURE_FLAG
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution collect `
  --job '<相同 job_path>' --environment '<已核实的 environment.json>' FIXTURE_FLAG
```'''.replace(' FIXTURE_FLAG',' --allow-test-fixture' if context['fixture_only'] else '')
        instructions='原始合法包已逐字节保留在 [proof-package/](proof-package/README.md)。用户自行决定是否使用外部工具并人工带回 Lean 文件；这里只复用 M4.6 文件回收与核验。\n\n'+expected+'\n'+commands
        returned={'theorem_name':task['theorem_name'],'goal':task['goal'],'allowed_contract':task['returned_file_contract']}
    else:
        lean='-- unresolved: research-only dossier; no approved ProofPackage or exact Lean statement is available.\n-- No theorem, axiom, placeholder proof, or new approval is generated.\n'
        instructions='**仅用于研究讨论，不能通过 M4.6 提交核验。** 未获批准或未解析定义没有被绕过。请先独立完成实际假设/精确定义与真实审批，再使用已有 M4.5 prepare 生成合法 ProofPackage，最后按 package 模式重新导出。\n'
        returned={'status':'unresolved','reason':'No exact approved package; expected Lean goal cannot be invented.'}
    result['lean-statement.lean']=lean.encode('utf-8')
    page('proof-task.md','人工证明交接任务',
        '## Proof Task / 完整目标\n\n见 [conjecture.md](conjecture.md) 的完整 AST、量词与定义域。\n\n'+
        '## Mathematical Context / Assumptions / Related Results\n\n'+
        '[模型](mathematical-model.md) · [假设](assumptions.md) · [相关结果](related-theorems.md)\n\n'+
        '## Known Counterexamples / Numerical Limitations\n\n[全部反例](counterexamples.md) · [数值证据与限制](numerical-evidence.md)\n\n'+
        '## Expected Output\n\n'+block(returned)+'\n'+instructions+
        '\n\nM4.6 receive 仅接收未验证候选；只有独立 Lean 内核与公理检查成功才能产生 Attestation。外部 success 不会改变证明状态。\n')
    page('README.md','Research Dossier / 数学研究材料',
        '该材料由既有记录确定性生成，不调用 LLM、Danus/Archon API 或外部 Agent，不执行生成命令。未解析信息保留 unresolved。\n\n'+
        block(status)+'\n'+
        '- [猜想与 AST](conjecture.md)\n- [数学模型](mathematical-model.md)\n- [假设](assumptions.md)\n- [推导和审核](derivation.md)\n'+
        '- [数值证据](numerical-evidence.md)\n- [反例](counterexamples.md)\n- [相关结果](related-theorems.md)\n- [人工交接](proof-task.md)\n'+
        '- [Lean 命题](lean-statement.lean)\n- [符号绑定](symbol-bindings.json)\n- [来源表](source-references.json)\n\n'+
        '原路径、SHA256 和字节归档都保留；共享 SQLite 只保留 hash 与本项目选定记录，不复制其他项目数据库内容。'+
        '移动后的快照完整性检查不授予当前审批，也不保证原路径仍可读取。\n')
    result['symbol-bindings.json']=json_bytes({'schema_version':1,'proof_obligation_hash':ob['content_hash'],
        'functions':ob['function_bindings'],'definitions':ob['definition_bindings'],'theorem_dependencies':ob['theorem_dependencies'],
        'type_map':ob['type_map'],'unresolved':ob['unresolved_obligations']})
    result['source-references.json']=json_bytes({'schema_version':1,'candidate_ref':status['candidate_ref'],
        'refs':refs,'archive_manifest':data['archive'],'related_reading':data['related'],
        'source_fingerprint':data['source_fingerprint'],'counterexample_lineage':evidence['counterexamples']})
    return result
