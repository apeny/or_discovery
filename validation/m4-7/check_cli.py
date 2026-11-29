"""Actual new and frozen CLI checks; only explicit local material operations."""
import json
import os
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from or_discovery.storage import write_json_new
from or_discovery.proof_preparation.models import read

ROOT=Path.cwd(); OUT=ROOT/'validation/m4-7'; target=OUT/'cli'; target.mkdir(exist_ok=False)
accepted=read(OUT/'acceptance.json'); source=accepted['isolated_source']; real=accepted['real_research_dossiers'][1]['source']
system=os.environ.get('SystemRoot',r'C:\Windows')
env={'SystemRoot':system,'WINDIR':system,'PATH':str(Path(sys.executable).parent)+os.pathsep+str(Path(system)/'System32'),
    'PATHEXT':'.COM;.EXE;.BAT;.CMD','TEMP':str(target),'TMP':str(target),
    'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','PYTHONPATH':str(ROOT/'src'),'OR_DISCOVERY_LLM_PROVIDER':'mock','OR_DISCOVERY_LLM_MODEL':'mock-v1'}
results=[]; prefix=['-m','or_discovery.research_dossier']
def run(name,args,expected=0,console=False):
    command=[str(ROOT/'.venv/Scripts/or-discovery.exe'),*args] if console else [sys.executable,*args]
    with (target/(name+'.log')).open('xb') as stream:
        process=subprocess.run(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=90,shell=False)
    item={'name':name,'command':command,'exit_code':process.returncode,'expected':expected,'passed':process.returncode==expected}
    results.append(item); assert item['passed'],item
    text=(target/(name+'.log')).read_text(encoding='utf-8')
    return json.loads(text) if text.lstrip().startswith('{') else text
run('help',prefix+['--help'])
for name in ('inspect','export','verify'): run(name+'-help',prefix+[name,'--help'])
run('inspect-real',prefix+['inspect','--registry',real['path'],'--project-id',real['project_id'],
    '--conjecture-id',real['conjecture_id'],'--version',str(real['version']),'--search-run',real['search_run']])
run('inspect-package',prefix+['inspect','--package',source['path'],'--allow-test-fixture'])
run('fixture-rejected',prefix+['inspect','--package',source['path']],2)
exported=run('export',prefix+['export','--package',source['path'],'--allow-test-fixture','--output-root',str(target/'dossiers')])
run('conflict',prefix+['export','--package',source['path'],'--allow-test-fixture','--output-root',str(target/'dossiers')],2)
run('verify',prefix+['verify','--dossier',exported['path'],'--allow-test-fixture'])
run('snapshot-only',prefix+['verify','--dossier',exported['path'],'--allow-test-fixture','--snapshot-only'])
run('root-help',['-m','or_discovery','--help'])
run('console-version',['--version'],console=True)
run('m46-help',['-m','or_discovery.proof_execution','--help'])
write_json_new(OUT/'cli-results.json',{'checks':results,'count':len(results),'all_passed':all(r['passed'] for r in results),
    'dossier':exported,'external_agent_executions':0,'paid_api_calls':0})
print('CLI checks passed:',len(results))
