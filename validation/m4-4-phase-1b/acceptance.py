"""Only the two explicitly selected Phase 1A Bundles, no report discovery."""
import difflib
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from or_discovery.conjectures.patterns import PatternCandidate
from or_discovery.conjectures.validation import strict_json_loads
from or_discovery.storage import write_json_new

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
REAL=ROOT/'validation/m4-4-phase-1a/real-cases'
CASES=[('monotonicity','9d271f42-799e-454c-a950-0086f429647e',3),
       ('submodularity','05bbf34f-75fe-4f4a-886a-8e70263849a5',1)]


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(label,args,expected=0):
    command=[sys.executable,*args]
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    item={'label':label,'command':command,'returncode':result.returncode,'expected':expected,
          'stdout':result.stdout,'stderr':result.stderr}
    write_json_new(OUT/'cli'/f'{label}.json',item)
    assert result.returncode==expected,item
    return result.stdout


cases=[]
for name,bid,row_count in CASES:
    path=REAL/name/'bundles'/f'{bid}.json'
    bundle=strict_json_loads(path.read_bytes()); before=sha(path)
    result=json.loads(run(name,['-m','or_discovery.conjectures','patterns','mine','--bundle',str(path),
                               '--output-root',str(OUT/'real-cases'/name)]))
    assert result['status']=='passed' and result['pattern_count']==1,result
    record=PatternCandidate.from_dict(strict_json_loads(Path(result['patterns'][0]['path']).read_bytes())).to_dict()
    payload=record['payload']
    assert payload['evidence_status']=='observed_conflict' and payload['formal_ast'] is not None
    assert payload['counterexample_refs']==sorted(bundle['payload']['counterexample_refs'])
    assert payload['coverage']['checked_stencil_count']==row_count
    assert payload['evidence_level']=='experimentally_observed' and payload['formal_verification'] is False
    assert before==sha(path)
    audit=strict_json_loads((OUT/'real-cases'/name/'audits/pattern-mining-audit.json').read_bytes())
    cases.append({'case':name,'bundle_id':bid,'bundle_path':str(path),'bundle_file_sha256':before,
        'bundle_content_sha256':bundle['content_sha256'],'pattern_id':record['record_id'],
        'pattern_path':result['patterns'][0]['path'],'pattern_fingerprint':payload['pattern_fingerprint'],
        'evidence_status':payload['evidence_status'],'coverage':payload['coverage'],
        'counterexample_ref_ids':payload['counterexample_refs'],'unsupported_ast_reasons':audit['payload']['groups'][0]['unsupported_ast_reasons'],
        'original_source_checks':audit['payload']['validation']['original_source_checks'],
        'current_original_freshness':audit['payload']['validation']['freshness'],
        'source_snapshot_validation':'passed','bundle_bytes_unchanged':True})

# One explicit determinism acceptance: same Bundle, config and source version.
path=Path(cases[0]['bundle_path'])
repeat=json.loads(run('determinism-repeat',['-m','or_discovery.conjectures','patterns','mine','--bundle',str(path),
                                          '--output-root',str(OUT/'determinism-repeat')]))
second=strict_json_loads(Path(repeat['patterns'][0]['path']).read_bytes())
assert second['payload']['pattern_fingerprint']==cases[0]['pattern_fingerprint']
assert second['record_id']!=cases[0]['pattern_id']
run('existing-output-conflict',['-m','or_discovery.conjectures','patterns','mine','--bundle',str(path),
                             '--output-root',str(OUT/'real-cases/monotonicity')],expected=2)
run('old-evidence-help',['-m','or_discovery.conjectures','evidence','--help'])
run('root-module-help',['-m','or_discovery','--help'])
console=ROOT/'.venv/Scripts/or-discovery.exe'
result=subprocess.run([str(console),'--help'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
write_json_new(OUT/'cli/root-console-help.json',{'command':[str(console),'--help'],
    'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr})
assert result.returncode==0

before=(OUT/'cli.py.before').read_text(encoding='utf-8')
after=(ROOT/'src/or_discovery/conjectures/cli.py').read_text(encoding='utf-8')
with (OUT/'cli.patch').open('x',encoding='utf-8',newline='\n') as stream:
    stream.write(''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),
        fromfile='src/or_discovery/conjectures/cli.py.before',tofile='src/or_discovery/conjectures/cli.py')))
write_json_new(OUT/'acceptance.json',{'status':'passed','cases':cases,'cli_command_count':7,
    'determinism':{'status':'passed','same_bundle':cases[0]['bundle_id'],
        'same_fingerprint':cases[0]['pattern_fingerprint'],'distinct_record_ids':True,
        'repeat_record_path':repeat['patterns'][0]['path']},
    'primary_candidate_count':2,'additional_repeat_candidate_count':1,
    'evidence_status_counts':{'observed_support':0,'observed_conflict':2,'mixed':0,'inconclusive':0}})
print(json.dumps({'status':'passed','primary_candidates':len(cases),'determinism':'passed','cli_commands':7}))

