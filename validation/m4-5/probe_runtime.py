"""Bounded installed-toolchain probe, without elan proxy or external dependencies."""
import json
import os
from pathlib import Path
import subprocess

from or_discovery.storage import write_json_new

ROOT=Path(__file__).resolve().parent
TOOL=Path.home()/'.elan/toolchains/leanprover--lean4---v4.35.0'


def main():
    environment={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','COMSPEC','TEMP','TMP'}}
    environment['PATH']=str(TOOL/'bin')+os.pathsep+str(Path(os.environ['SystemRoot'])/'System32')
    result=subprocess.run([str(TOOL/'bin/lean.exe'),'--json','--memory=1024','--threads=1',str(ROOT/'lean-probe/Probe.lean')],
        cwd=ROOT,capture_output=True,text=True,encoding='utf-8',env=environment,timeout=60)
    write_json_new(ROOT/'lean-probe/bounded-result.json',{'exit_code':result.returncode,'stdout':result.stdout,'stderr':result.stderr,
        'trust_policy':'Pinned standard-library imports; newly added theorem checked in the kernel environment.'})
    print('Lean probe exit:',result.returncode)
    for line in result.stdout.splitlines():
        try:
            message=json.loads(line); text=message.get('data','')
            if 'ORDISCOVERY_KERNEL|' in text:
                data=json.loads(text.split('ORDISCOVERY_KERNEL|',1)[1]); print('Kernel theorem:',data['theorem_name'],'axioms:',data['axioms'],'modules:',len(data['modules']))
            elif message.get('severity')=='error': print(text[:1000])
        except (ValueError,TypeError): pass


if __name__=='__main__': main()
