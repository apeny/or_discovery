"""Real frozen inputs -> structured Mock -> immutable records -> restart/CLI."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from or_discovery.storage import write_json_new
from or_discovery.conjectures.generation_models import ConjectureCandidate, GenerationRun
from or_discovery.conjectures.registry import ConjectureRegistry
from or_discovery.conjectures.validation import canonical_hash

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
CASES=json.loads((ROOT/'validation/m4-4-phase-1b/verification.json').read_text(encoding='utf-8'))['real_cases']
DB=OUT/'demo/registry.sqlite3'
QUESTION='请从明确的有限库存数值证据提出未证明的结构化猜想，保留全部已知冲突和不确定性。'
commands=[]


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(label,args,expected=0,console=False):
    command=[str(ROOT/'.venv/Scripts/or-discovery.exe'),*args] if console else [sys.executable,*args]
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    record={'label':label,'command':command,'returncode':result.returncode,'expected':expected,
            'stdout':result.stdout,'stderr':result.stderr}
    commands.append({'label':label,'returncode':result.returncode,'expected':expected})
    write_json_new(OUT/'cli'/(label+'.json'),record)
    assert result.returncode==expected,record
    return json.loads(result.stdout) if result.stdout.strip().startswith(('{','[')) else result.stdout


results=[]
for case in CASES:
    label=case['case']; before={p:sha(p) for p in (case['bundle_path'],case['pattern_path'])}
    result=run(label,['-m','or_discovery.conjectures.generation','run','--registry',str(DB),
        '--bundle',case['bundle_path'],'--pattern',case['pattern_path'],'--output-root',str(OUT/'demo'/label),'--question',QUESTION])
    candidate=ConjectureCandidate.from_dict(result['candidates'][0]).to_dict(); p=candidate['payload']
    assert p['status']=='schema_validated' and p['as_of_event_seq']==3
    assert set(case['counterexample_ref_ids'])<=set(p['contradicting_evidence']) and p['formal_verification'] is False
    registry=ConjectureRegistry(DB,create=False)
    run_record=registry.get_record(candidate['project_id'],result['generation_run_ref']); GenerationRun.from_dict(run_record)
    assert run_record['payload']['provider']=='mock' and run_record['payload']['usage']['input_tokens'] is None
    recovered=run(label+'-show',['-m','or_discovery.conjectures.generation','show','--registry',str(DB),
        '--project-id',candidate['project_id'],'--conjecture-id',p['conjecture_id']])
    assert recovered['payload']['candidate_content_hash']==p['candidate_content_hash']
    chain=registry.events(candidate['project_id'],p['conjecture_id'])
    assert [event['payload']['to'] for event in chain]==['draft','generated','schema_validated']
    for artifact in (run_record['payload']['input_artifact'],run_record['payload']['output_artifact']):
        assert sha(artifact['path'])==artifact['file_sha256']==sha(artifact['snapshot_path'])
        assert Path(artifact['path']).read_bytes()==Path(artifact['snapshot_path']).read_bytes()
    assert all(sha(path)==expected for path,expected in before.items())
    results.append({'case':label,'project_id':candidate['project_id'],'bundle_id':case['bundle_id'],
        'pattern_path':case['pattern_path'],'bundle_path':case['bundle_path'],'source_hashes':before,
        'conjecture_id':p['conjecture_id'],'version':p['version'],'status':p['status'],
        'candidate_content_hash':p['candidate_content_hash'],'formal_ast_sha256':canonical_hash(p['formal_ast']),
        'generation_run_id':p['generation_run_id'],'generation_run_ref':result['generation_run_ref'],
        'provider':run_record['payload']['provider'],'model':run_record['payload']['model_returned'],
        'character_budget':run_record['payload']['character_budget'],'counterexample_refs':case['counterexample_ref_ids'],
        'contradicting_evidence':p['contradicting_evidence'],'assumptions_source':'Exact source model_description and fixed ModelScope definition references.',
        'events':chain,'input_artifact':run_record['payload']['input_artifact'],'output_artifact':run_record['payload']['output_artifact'],
        'restarted_projection_matches':True,'evidence_level':p['evidence_level'],'formal_verification':False})

repeat=run('repeat',['-m','or_discovery.conjectures.generation','run','--registry',str(DB),
    '--bundle',CASES[0]['bundle_path'],'--pattern',CASES[0]['pattern_path'],'--output-root',str(OUT/'demo/repeat'),'--question',QUESTION])
rep=repeat['candidates'][0]['payload']
assert rep['conjecture_id']!=results[0]['conjecture_id']
assert rep['generation_run_id']!=results[0]['generation_run_id']
assert canonical_hash(rep['formal_ast'])==results[0]['formal_ast_sha256']
runs=run('runs',['-m','or_discovery.conjectures.generation','runs','--registry',str(DB),'--project-id',results[0]['project_id']])
assert len(runs)==3 and all(r['status']=='completed' for r in runs)
run('existing-output',['-m','or_discovery.conjectures.generation','run','--registry',str(DB),
    '--bundle',CASES[0]['bundle_path'],'--pattern',CASES[0]['pattern_path'],'--output-root',str(OUT/'demo/repeat'),'--question',QUESTION],expected=2)
run('new-help',['-m','or_discovery.conjectures.generation','--help'])
run('phase-1-help',['-m','or_discovery.conjectures','patterns','--help'])
run('root-module-help',['-m','or_discovery','--help'])
run('root-console-help',['--help'],console=True)
with closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)) as db:
    tables={row[0]:db.execute('SELECT COUNT(*) FROM '+row[0]).fetchone()[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert db.execute('PRAGMA foreign_key_check').fetchall()==[]
    assert db.execute("SELECT COUNT(*) FROM events WHERE state NOT IN ('draft','generated','schema_validated')").fetchone()[0]==0
write_json_new(OUT/'acceptance.json',{'status':'passed','primary_cases':results,'primary_candidate_count':2,
    'repeat_candidate_count':1,'repeat_distinct_run_and_candidate':True,'repeat_ast_same':True,
    'registry_path':str(DB),'registry_sha256':sha(DB),'sqlite_table_counts':tables,
    'cli_commands':commands,'real_api_calls':0,'paid_tokens_consumed':0,
    'highest_status':'schema_validated','critic_executed':False,'counterexample_search_executed':False,'formal_verification':False})
print(json.dumps({'status':'passed','primary_candidates':len(results),'repeat_candidates':1,
                  'cli_commands':len(commands),'highest_status':'schema_validated','real_api_calls':0}))

