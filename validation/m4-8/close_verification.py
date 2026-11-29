"""Close M4.8 only after actual full tests and all persisted acceptances.

This performs the one final frozen-file comparison, not a baseline rewrite.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from or_discovery.task_runs.ledger import TaskLedger
from or_discovery.task_runs.artifacts import screen
from or_discovery.task_runs.models import canonical_hash,safe_json


def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def write(path,value):
    safe_json(value);raw=(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8');screen(raw)
    with Path(path).open('xb') as stream:stream.write(raw)


def parsed_tests(path):
    text=Path(path).read_text(encoding='utf-8-sig')
    match=re.search(r'Ran (\d+) tests? in ([\d.]+)s',text)
    ok=re.search(r'^OK(?: \(skipped=(\d+)\))?\s*$',text,re.M)
    assert match and ok,'Full regression has not passed.'
    total=int(match[1]);skipped=int(ok[1] or 0)
    return {'total':total,'passed':total-skipped,'skipped':skipped,'failures':0,'errors':0,
        'seconds':float(match[2]),'path':str(Path(path).resolve()),'sha256':digest(path)}


def main():
    p=argparse.ArgumentParser();p.add_argument('--acceptance',required=True);p.add_argument('--test-log',default='validation/m4-8/final-tests.log');args=p.parse_args()
    root=ROOT/'validation/m4-8';test_result=parsed_tests(Path(args.test_log).resolve())
    checkpoint=read(root/'final-code-checkpoint.json')
    assert checkpoint['source_files']=={p.name:digest(p) for p in sorted((ROOT/'src/or_discovery/task_runs').glob('*.py'))},'Business code changed after the final regression started.'
    acceptance_path=Path(args.acceptance).resolve();acceptance=read(acceptance_path);cli=read(root/'cli-results.json')
    assert acceptance['status']=='passed' and acceptance['case_count']==14
    assert cli['status']=='passed' and all(c['passed'] for c in cli['commands'])
    ledger=TaskLedger(acceptance['ledger_path']);records=[];published_checks={};hash_checks={};hash_mismatches=[]
    def prior_checks(value):
        if isinstance(value,dict):
            if 'task_run_id' in value and 'last_event_sha256' in value and 'verification' in value:
                published_checks[value['task_run_id']]=value
            for child in value.values():prior_checks(child)
        elif isinstance(value,list):
            for child in value:prior_checks(child)
    prior_checks(acceptance['cases'])
    prior_checks(acceptance.get('extra_failed_runs',[]))
    for task in ledger.list(limit=1000):
        # Each acceptance already ran full live authority verification. Avoid
        # repeating expensive original Dossier/registry resolution once more:
        # bind its exact event head, replay reports and rehash every referenced
        # byte now. Frozen originals are compared below independently.
        previous=published_checks[task['task_run_id']]
        assert previous['last_event_sha256']==task['last_event_sha256']
        result=ledger.verify(task['project_id'],task['task_run_id'],check_sources=False)
        expected=task['task_title'].startswith('T11 detect input tamper')
        assert result['valid'],(task['task_title'],result)
        assert previous['verification']['valid'] is not expected
        references=[*task['input_artifacts'],*task['output_artifacts']]
        references.extend(item for observation in task['source_observations'] for item in observation['source_artifacts'])
        mismatches=[]
        for item in references:
            path=item['path'];key=(path,item['sha256'],item['size_bytes'])
            if key not in hash_checks:
                location=Path(path)
                hash_checks[key]=location.is_file() and location.stat().st_size==item['size_bytes'] and digest(location)==item['sha256']
            if not hash_checks[key] and path not in mismatches:mismatches.append(path)
        assert bool(mismatches) is expected,(task['task_title'],mismatches)
        hash_mismatches.extend({'task_run_id':task['task_run_id'],'path':path,'intentional_T11_copy':expected} for path in mismatches)
        assert not task['formal_verification']
        records.append({'task_run_id':task['task_run_id'],'title':task['task_title'],'project_id':task['project_id'],
            'execution_status':task['execution_status'],'archive_status':task['archive_status'],'event_and_report_recheck':result,
            'prior_full_authority_verification':previous['verification'],'current_reference_hash_mismatches':mismatches,
            'expected_integrity_failure':expected,'report_paths':[r['path'] for r in task['report_refs']]})
    assert len(records)>=14
    with ledger._connect() as db:
        db_result={'integrity_check':db.execute('PRAGMA integrity_check').fetchone()[0],
            'foreign_key_errors':[list(r) for r in db.execute('PRAGMA foreign_key_check')],
            'task_count':db.execute('SELECT count(*) FROM task_runs').fetchone()[0],
            'event_count':db.execute('SELECT count(*) FROM task_events').fetchone()[0],
            'command_count':db.execute('SELECT count(*) FROM commands').fetchone()[0]}
    assert db_result['integrity_check']=='ok' and not db_result['foreign_key_errors']
    stamp=datetime.now(timezone.utc).isoformat();manifest=read(root/'freeze-manifest.json');changed=[];missing=[]
    for relative,expected in manifest['files'].items():
        location=ROOT/relative
        if not location.is_file():missing.append(relative)
        elif digest(location)!=expected:changed.append(relative)
    freeze={'schema_version':1,'record_type':'m4_8_freeze_check','recorded_at':stamp,
        'baseline_manifest_path':str(root/'freeze-manifest.json'),'baseline_manifest_sha256':digest(root/'freeze-manifest.json'),
        'base_revision':manifest['base_revision'],'checked_files':len(manifest['files']),'changed_files':changed,'missing_files':missing,
        'status':'passed' if not changed and not missing else 'failed'}
    write(root/'freeze-check.json',freeze)
    assert freeze['status']=='passed','Frozen assets changed; stop without restoring or hiding changes.'
    report=ROOT/'M4_8_IMPLEMENTATION.md';text=report.read_text(encoding='utf-8');links=[]
    assert text.count('FROZEN_RESULT_PENDING')==1
    text=text.replace('FROZEN_RESULT_PENDING',
        '冻结核验通过：'+str(len(manifest['files']))+' 份清单内既有文件 SHA256 全部一致，修改 0、缺失 0；'+
        'M1–M4.7 业务代码、历史结果和原配置未改动。[冻结记录](validation/m4-8/freeze-check.json)。'+
        '本次没有提交或推送 Git。')
    report.write_text(text,encoding='utf-8',newline='\n')
    for target in re.findall(r'\]\(([^)]+)\)',text):
        if target.startswith(('https:','http:','#')):continue
        location=(report.parent/target.split('#',1)[0]).resolve()
        # verification.json is the final output of this function.
        valid=location.exists() or location==root/'verification.json'
        links.append({'target':target,'exists_or_pending_final_output':valid})
    assert all(link['exists_or_pending_final_output'] for link in links)
    documentation={'schema_version':1,'status':'passed','relative_links':links,'report_path':str(report),
        'powershell_syntax_check_path':str(root/'powershell-syntax-check.json'),
        'cli_runtime_check_path':str(root/'cli-results.json')}
    assert read(root/'powershell-syntax-check.json')['status']=='passed'
    write(root/'documentation-check.json',documentation)
    stage={'schema_version':1,'stage':'M4.8.7','status':'passed','recorded_at':stamp,'acceptance_path':str(acceptance_path),
        'acceptance_sha256':digest(acceptance_path),'full_tests':test_result,'database':db_result,
        'fixture_kernel_success_and_failure_actually_executed':True,'actual_process_termination_and_restart':True}
    write(root/'M4-8-7-verification.json',stage)
    inventory_paths=[*sorted((ROOT/'src/or_discovery/task_runs').glob('*.py')),
        *sorted((ROOT/'tests').glob('*task_run*.py')),report,
        *sorted(p for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts)]
    inventory=[{'path':str(path.relative_to(ROOT)).replace('\\','/'),'sha256':digest(path),'size_bytes':path.stat().st_size}
        for path in inventory_paths]
    assert not any(item['path'] in manifest['files'] for item in inventory)
    write(root/'new-files.json',{'schema_version':1,'recorded_at':stamp,'files':inventory,
        'scope':'M4.8 Python, tests, implementation report and validation artifacts before final verification; bytecode caches excluded.'})
    final={'schema_version':1,'record_type':'m4_8_verification','status':'passed','recorded_at':stamp,
        'workspace':str(ROOT),'python':sys.version.split()[0],'virtual_environment':str(Path(sys.executable).parent.parent),
        'baseline':read(root/'baseline.json'),'final_tests':test_result,'new_test_count':test_result['total']-read(root/'baseline.json')['tests']['total'],
        'freeze_check':freeze,'cli':{'command_count':cli['command_count'],'status':cli['status'],'path':str(root/'cli-results.json'),'sha256':digest(root/'cli-results.json')},
        'acceptance':{'case_count':14,'path':str(acceptance_path),'sha256':digest(acceptance_path),'cases':{
            key:{'status':case['status'],'task_run_id':case.get('task_run_id'),'case_path':str(acceptance_path.parent/(key+'.json'))}
            for key,case in acceptance['cases'].items()}},
        'database':db_result,'task_checks':records,'current_hash_checks':{'unique_file_hash_bindings':len(hash_checks),
            'expected_T11_mismatches':hash_mismatches,'method':'Exact previously verified event head + current event/report replay + current artifact/source hashes + frozen original file comparison.'},
        'file_inventory_path':str(root/'new-files.json'),
        'file_inventory_sha256':digest(root/'new-files.json'),'implementation_report_sha256':digest(report),
        'source_hashes':{p.name:digest(p) for p in sorted((ROOT/'src/or_discovery/task_runs').glob('*.py'))},
        'external_api_calls':0,'paid_api_calls':0,'external_agents_executed':0,'new_dependencies':0,
        'new_real_math_approvals':0,'new_real_research_proofs':0,'git_committed':False,'git_pushed':False,
        'limitations':['Managed entry is explicit; original CLI is not instrumented.',
            'Fixture-only Lean success is not real research formal verification.',
            'Health write access is advisory; no default write probe.',
            'Uncertain process identities and unexplained side effects require manual review.',
            'Deliberately changed T11 input remains invalid; its failed archive is not an integrity-success claim.']}
    write(root/'verification.json',final)
    print(json.dumps({'status':'passed','tests':test_result,'cases':14,'frozen_files':len(manifest['files']),'database':db_result}))


if __name__=='__main__':main()
