"""Derive stage records from preserved unittest logs, not assumed counts."""
import hashlib
import json
from pathlib import Path
import re
import sys
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[2]


def summary(path):
    raw=path.read_bytes();text=raw.decode('utf-8-sig')
    match=re.search(r'Ran (\d+) tests? in ([\d.]+)s',text)
    if not match or not re.search(r'^OK(?: \(.*\))?\s*$',text,re.M):raise ValueError('A passed test log is required.')
    return {'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'total':int(match[1]),'seconds':float(match[2]),'status':'passed'}


def main():
    stages={
        'M4.8.2':('phase-2-tests-02.log','phase-2-tdd-red.log'),
        'M4.8.3':('phase-3-tests-01.log','phase-3-tdd-red.log'),
        'M4.8.4':('phase-4-tests-02.log','phase-4-tdd-red.log'),
        'M4.8.5':('phase-5-tests-01.log','phase-5-tdd-red.log'),
        'M4.8.6':('phase-6-tests-01.log','phase-6-tdd-red.log')}
    for stage,(passed,red) in stages.items():
        root=ROOT/'validation/m4-8';red_path=root/red
        result={'schema_version':1,'stage':stage,'record_type':'m4_8_stage_verification','status':'passed',
            'recorded_at':datetime.now(timezone.utc).isoformat(),'passed_tests':summary(root/passed),
            'tdd_red_log':{'path':str(red_path),'sha256':hashlib.sha256(red_path.read_bytes()).hexdigest()},
            'scope_note':'Stage checkpoint; final regression and acceptance bind the final implementation.'}
        with (root/(stage.replace('.','-')+'-verification.json')).open('x',encoding='utf-8',newline='\n') as stream:
            json.dump(result,stream,ensure_ascii=False,indent=2);stream.write('\n')
    print('Five stage records derived from actual logs.')


if __name__=='__main__':main()
