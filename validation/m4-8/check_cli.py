"""Run real module/console commands; store exclusive, screened outputs."""
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from or_discovery.task_runs.models import now,safe_json
from or_discovery.task_runs.artifacts import screen
from tests.task_run_fixtures import profile


def write(path,value):
    raw=(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode('utf-8');screen(raw)
    with Path(path).open('xb') as stream:stream.write(raw)


def main():
    root=ROOT/'validation/m4-8/cli-acceptance';root.mkdir(exist_ok=False)
    environment={key:os.environ[key] for key in ('SystemRoot','WINDIR','PATH','TEMP','TMP') if key in os.environ}
    environment.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
    records=[];ledger=root/'task-ledger.sqlite3';prefix=[sys.executable,'-m','or_discovery.task_runs','--ledger',str(ledger)]
    def execute(args,*,expected=0,json_output=True):
        result=subprocess.run(args,cwd=ROOT,env=environment,stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',timeout=120)
        screen(result.stdout.encode('utf-8'));screen(result.stderr.encode('utf-8'))
        name=str(len(records)+1).zfill(2)
        with (root/(name+'-stdout.txt')).open('x',encoding='utf-8',newline='\n') as stream:stream.write(result.stdout)
        with (root/(name+'-stderr.txt')).open('x',encoding='utf-8',newline='\n') as stream:stream.write(result.stderr)
        data=json.loads(result.stdout) if json_output else None
        records.append({'command':args,'exit_code':result.returncode,'expected_exit_code':expected,'json_parsed':json_output,
            'stdout_path':str(root/(name+'-stdout.txt')),'stderr_path':str(root/(name+'-stderr.txt')),
            'passed':result.returncode==expected})
        assert result.returncode==expected,records[-1]
        return data
    execute([*prefix,'--help'],json_output=False)
    execute([*prefix,'init'])
    project=str(uuid4());profile_path=root/'profile.json';params_path=root/'params.json';material=root/'material.txt'
    with material.open('x',encoding='utf-8') as f:f.write('CLI task inspection material.\n')
    write(profile_path,profile(('input_validation','required',[],'inputs.validate',None),
        ('source_snapshot','optional',['input_validation'],'inputs.snapshot',None),('finalization','required',['input_validation'],'task.finalize',None)))
    write(params_path,{'paths':[str(material)]})
    task=execute([*prefix,'create','--project-id',project,'--title','CLI acceptance','--question','Inspect explicit source files.',
        '--profile',str(profile_path),'--source-root',str(root),'--output-root',str(root/'tasks'),'--key','create'])
    tid=task['task_run_id'];bound=['--project-id',project,'--task-id',tid]
    run=execute([*prefix,'run',*bound,'--step','input_validation','--params',str(params_path),'--key','run'])
    assert run['step']['status']=='completed'
    execute([*prefix,'run',*bound,'--step','input_validation','--params',str(params_path),'--key','run'])
    execute([*prefix,'human',*bound,'--action','confirm_input','--object-ref',run['step']['step_run_id'],'--actor','CLI local operator',
        '--result','Input checked; no mathematical approval.','--key','human'])
    execute([*prefix,'skip',*bound,'--step','source_snapshot','--reason','Source hashes suffice for this profile.','--key','skip'])
    finished=execute([*prefix,'finish',*bound,'--key','finish']);assert finished['task']['archive_status']=='published'
    execute([*prefix,'list','--project-id',project])
    for command in ('show','timeline','steps','artifacts','report','verify','resume'):execute([*prefix,command,*bound])
    execute([*prefix,'verify',*bound,'--report',finished['path']])
    view=execute([*prefix,'report',*bound,'--output-root',str(root/'new-view')])
    execute([*prefix,'verify',*bound,'--report',view['path']])
    execute([*prefix,'resume',*bound,'--apply'])
    health=execute([*prefix,'health','--filesystem-root',str(root),'--lean-environment',str(ROOT/'validation/m4-5/lean-environment-final/environment.json')])
    assert health['read_only'] is True
    execute([*prefix,'show','--project-id',str(uuid4()),'--task-id',tid],expected=2)
    execute([sys.executable,'-m','or_discovery','--help'],json_output=False)
    execute([str(ROOT/'.venv/Scripts/or-discovery.exe'),'--help'],json_output=False)
    execute([sys.executable,'-m','or_discovery.proof_execution','--help'],json_output=False)
    execute([sys.executable,'-m','or_discovery.research_dossier','--help'],json_output=False)
    result={'schema_version':1,'status':'passed','recorded_at':now(),'command_count':len(records),'commands':records,
        'task_run_id':tid,'project_id':project,'ledger_path':str(ledger),'final_report_path':finished['path'],
        'module_and_console_entries_checked':True,'api_calls':0,'external_agents_executed':0,'environment_policy':'Only public process-launch variables forwarded; no API credentials.'}
    safe_json(result);write(ROOT/'validation/m4-8/cli-results.json',result)
    print(json.dumps({'status':'passed','command_count':len(records),'task_run_id':tid}))


if __name__=='__main__':main()
