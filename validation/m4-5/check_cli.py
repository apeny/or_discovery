"""Actual new/old entrypoint checks, immutable command logs and expected exit codes."""
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from or_discovery.storage import write_json_new
from or_discovery.proof_preparation.models import read
from or_discovery.proof_preparation.process import sterile_environment

root=Path('validation/m4-5').absolute(); destination=root/'cli-verified'; destination.mkdir(exist_ok=False)
a=read(root/'final-acceptance/acceptance.json'); primary=a['test_packages'][0]; context=read(primary['context']); candidate=context['payload']['candidate']; p=candidate['payload']
prefix=['-m','or_discovery.proof_preparation']; shared=['--project-id',candidate['project_id'],'--conjecture-id',p['conjecture_id'],'--version','1','--test-snapshot',primary['context'],'--allow-test-fixture']
results=[]
def run(name,arguments,expected=0):
    command=[str(Path('.venv/Scripts/python.exe').absolute()),*arguments]
    with (destination/(name+'.log')).open('xb') as log:
        process=subprocess.run(command,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
            env=sterile_environment(command[0],destination),timeout=90,shell=False)
    item={'name':name,'command':command,'exit_code':process.returncode,'expected_exit_code':expected,'passed':process.returncode==expected,'log_path':str(destination/(name+'.log'))}; results.append(item)
    assert item['passed'],item
    text=(destination/(name+'.log')).read_text(encoding='utf-8'); return json.loads(text) if text.lstrip().startswith('{') else text

run('module-help',prefix+['--help'])
for sub in ('inspect','prepare','export-lean','handoff','verify'):
    run(sub+'-help',prefix+[sub,'--help'])
run('attestation-help',prefix+['attestation','show','--help'])
run('root-module-help',['-m','or_discovery','--help'])
console=Path('.venv/Scripts/or-discovery.exe').absolute()
with (destination/'console-help.log').open('xb') as log:
    process=subprocess.run([str(console),'--help'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
        env=sterile_environment(console,destination),timeout=30,shell=False)
results.append({'name':'root-console-help','command':[str(console),'--help'],'exit_code':process.returncode,'passed':process.returncode==0,'log_path':str(destination/'console-help.log')}); assert process.returncode==0
for old in ('library','graph','project','agent'):
    run('old-'+old+'-help',['-m','or_discovery',old,'--help'])
run('old-csv-workflow-help',['-m','or_discovery.research','--help'])
run('inspect',prefix+['inspect',*shared])
prepared=run('prepare',prefix+['prepare',*shared,'--output-root',str(destination/'prepared')])
run('prepare-conflict',prefix+['prepare',*shared,'--output-root',str(destination/'prepared')],2)
run('export',prefix+['export-lean','--obligation',prepared['obligation_path'],'--output-root',str(destination/'reexport')])
for name,folder in [('danus','Danus'),('archon','Archon')]:
    run('handoff-'+name,prefix+['handoff','--package',primary['package_path'],'--backend',name,'--output-root',str(destination/name),'--audit',str(root/'backend-audit'/folder/'audit.json')],4)
fake=run('handoff-fake',prefix+['handoff','--package',primary['package_path'],'--backend','fake','--allow-test-fixture','--output-root',str(destination/'fake')])
verified=run('verify',prefix+['verify','--package',primary['package_path'],'--proof',fake['result']['proof_path'],
    '--environment',str(root/'lean-environment-final/environment.json'),'--output-root',str(root/'proof-attempts')])
run('attestation-show',prefix+['attestation','show','--file',verified['attestation_path']])
mono=a['real_cases'][0]; previous=read('validation/m4-4-phase-4b/verification.json')['acceptance']
run('real-inspect',prefix+['inspect','--project-id','85720e4a-767f-4ea2-9688-a336ab0b6e75','--conjecture-id',mono['candidate']['conjecture_id'],'--version','2',
    '--registry',previous['registry_root'],'--search-run',previous['cases'][0]['regression_run_path']],3)
write_json_new(root/'cli-results.json',{'results':results,'verification':verified,'all_passed':all(r['passed'] for r in results)})
print('CLI checks passed:',len(results))
