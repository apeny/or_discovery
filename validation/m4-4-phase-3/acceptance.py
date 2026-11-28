"""Real candidates are only criticized; human decisions use labelled test data."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from or_discovery.storage import write_json_new
from or_discovery.conjectures.registry import ConjectureRegistry
from or_discovery.conjectures.review_registry import ReviewRegistry
from or_discovery.conjectures.generation_models import render_ast
from or_discovery.conjectures.workflow import ConjectureWorkflow
from or_discovery.conjectures.mocks import ConjectureMockAdapter
from or_discovery.llm import LLMResponse

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
P2=json.loads((ROOT/'validation/m4-4-phase-2/verification.json').read_text(encoding='utf-8'))['acceptance']
CASES=P2['primary_cases']; SOURCE=Path(P2['registry_path']); TARGET=OUT/'demo/review-v2.sqlite3'
APPROVED=[ROOT/'validation/milestone-4-3-implementation/cli-demo-accepted/properties',ROOT/'validation/milestone-4-implementation/cli-demo']
commands=[]


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(label,args,expected=0,console=False):
    command=[str(ROOT/'.venv/Scripts/or-discovery.exe'),*args] if console else [sys.executable,*args]
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    write_json_new(OUT/'cli'/(label+'.json'),{'command':command,'returncode':result.returncode,'expected':expected,'stdout':result.stdout,'stderr':result.stderr})
    commands.append({'label':label,'returncode':result.returncode,'expected':expected})
    assert result.returncode==expected,(label,result.stderr)
    return json.loads(result.stdout) if result.stdout.strip().startswith(('{','[')) else result.stdout


def core(command,db,case):
    return ['-m','or_discovery.conjectures.review',command,'--registry',str(db),'--project-id',case['project_id'],'--conjecture-id',case['conjecture_id']]


def sources(bundle):
    return ['--bundle',str(bundle),*[part for root in APPROVED for part in ('--approved-source-root',str(root))]]


def decision(db,case,critic,kind,sequence,key):
    p=critic['candidate']['payload']; report=critic['report']
    result=core('decide',db,case)+sources(case['bundle_path'])+['--critic-id',report['record_id'],
        '--critic-hash',report['content_sha256'],'--candidate-hash',p['candidate_content_hash'],'--expected-event-seq',str(sequence),
        '--idempotency-key',key,'--decision',kind,'--reviewer-id','TEST_REVIEWER_SIMULATED',
        '--reviewer-name','TEST ONLY simulated reviewer; not the workspace user','--comments','TEST ONLY integration decision; numerical evidence is not proof.',
        '--acknowledge-numerical-evidence-is-not-proof']
    if kind=='request_changes': result+=['--request-change','/natural_language=TEST ONLY requested wording change; the stored AST and witnesses must stay immutable.']
    return result


before=sha(SOURCE)
run('migrate-real',['-m','or_discovery.conjectures.review','migrate','--source',str(SOURCE),'--target',str(TARGET)])
real=[]
for case in CASES:
    label=case['case']; original=ConjectureRegistry(SOURCE,create=False).get_candidate(case['project_id'],case['conjecture_id'])
    result=run(label+'-critic',core('critic',TARGET,case)+sources(case['bundle_path'])+
        ['--expected-event-seq','3','--idempotency-key',label+'-critic','--output-root',str(OUT/'real-cases'/label)])
    report=result['report']['payload']; current=result['candidate']['payload']
    assert report['verdict']=='reject' and report['checks']['counterexample_conflict']['status']=='fail'
    assert current['status']=='critic_reviewed' and current['candidate_content_hash']==original['payload']['candidate_content_hash']
    assert current['contradicting_evidence']==original['payload']['contradicting_evidence']
    findings={r for f in report['findings'] for r in f['evidence_ref_ids']}
    assert set(case['counterexample_refs'])<=findings and current['formal_verification'] is False
    show=run(label+'-show',core('show',TARGET,case))
    assert not show['human_reviews']
    real.append({'case':label,'conjecture_id':case['conjecture_id'],'project_id':case['project_id'],
        'candidate_content_hash':current['candidate_content_hash'],'report_id':result['report']['record_id'],
        'report_sha256':result['report']['content_sha256'],'verdict':report['verdict'],
        'score':result['quality']['score'],'classification':result['quality']['classification'],
        'checks':report['checks'],'status':current['status'],'counterexample_refs':case['counterexample_refs'],
        'all_counterexamples_retained':True,'human_reviews_created':0})
    if label=='monotonicity': run('blocked-real-accept',decision(TARGET,case,result,'accept',4,'blocked-real-accept'),expected=2)

# A single explicitly TEST ONLY Mock fixture demonstrates all human actions.
FIXTURE_V1=OUT/'test-fixtures/registry-v1.sqlite3'; FIXTURE_V2=OUT/'test-fixtures/registry-v2.sqlite3'
class FixtureAdapter:
    def complete(self,messages):
        reply=ConjectureMockAdapter().complete(messages); obj=json.loads(reply.content); p=obj['proposals'][0]
        p['formal_ast']['expression']['node_type']='Exists'
        p['title']='TEST ONLY finite existential review fixture'
        p['natural_language']='Unproved conjecture on the listed finite domain: '+render_ast(p['formal_ast'])
        return LLMResponse(json.dumps(obj),'TEST ONLY mock fixture','mock')
generated=ConjectureWorkflow(ConjectureRegistry(FIXTURE_V1),adapter=FixtureAdapter()).generate(
    bundle_path=CASES[0]['bundle_path'],pattern_paths=[CASES[0]['pattern_path']],research_question='TEST ONLY acceptance fixture; no actual human is approving a real conjecture.',
    output_root=OUT/'test-fixtures/generation')
candidate=generated['candidates'][0]
case={**CASES[0],'conjecture_id':candidate['payload']['conjecture_id']}
run('migrate-test-fixture',['-m','or_discovery.conjectures.review','migrate','--source',str(FIXTURE_V1),'--target',str(FIXTURE_V2)])
critic=run('test-fixture-critic',core('critic',FIXTURE_V2,case)+sources(case['bundle_path'])+
           ['--expected-event-seq','3','--idempotency-key','fixture-critic','--output-root',str(OUT/'test-fixtures/critic')])
assert critic['report']['payload']['verdict']=='pass_with_limits'
request=run('test-fixture-request-changes',decision(FIXTURE_V2,case,critic,'request_changes',4,'fixture-change-request'))
assert request['candidate']['payload']['status']=='critic_reviewed'
accepted=run('test-fixture-accept',decision(FIXTURE_V2,case,critic,'accept',4,'fixture-accept'))
assert accepted['candidate']['payload']['status']=='human_reviewed'
rejected=run('test-fixture-reject',decision(FIXTURE_V2,case,critic,'reject',5,'fixture-reject'))
assert rejected['candidate']['payload']['status']=='rejected'
assert rejected['candidate']['payload']['candidate_content_hash']==candidate['payload']['candidate_content_hash']
assert rejected['candidate']['payload']['contradicting_evidence']==candidate['payload']['contradicting_evidence']
for record in (request['review'],accepted['review'],rejected['review']):
    assert record['payload']['reviewer']['reviewer_id']=='TEST_REVIEWER_SIMULATED'
    assert record['payload']['reviewer']['authentication']=='local_assertion'
run('new-help',['-m','or_discovery.conjectures.review','--help'])
run('old-generation-help',['-m','or_discovery.conjectures.generation','--help'])
run('old-phase1-help',['-m','or_discovery.conjectures','--help'])
run('root-module-help',['-m','or_discovery','--help'])
run('root-console-help',['--help'],console=True)
assert sha(SOURCE)==before
with closing(sqlite3.connect(TARGET.as_uri()+'?mode=ro',uri=True)) as db:
    assert db.execute('PRAGMA foreign_key_check').fetchall()==[]
    assert db.execute('PRAGMA user_version').fetchone()[0]==2
    assert db.execute('SELECT COUNT(*) FROM review_decisions').fetchone()[0]==0
    assert db.execute("SELECT COUNT(*) FROM review_events WHERE state NOT IN ('critic_reviewed','human_reviewed','rejected')").fetchone()[0]==0
write_json_new(OUT/'acceptance.json',{'status':'passed','real_cases':real,'review_registry_path':str(TARGET),
    'review_registry_sha256':sha(TARGET),'source_registry_path':str(SOURCE),'source_registry_sha256':before,
    'source_unchanged':True,'actual_user_approvals_created':0,'test_fixture':{'label':'TEST ONLY simulated review, not user approval',
        'registry_path':str(FIXTURE_V2),'conjecture_id':case['conjecture_id'],'decisions':['request_changes','accept','reject'],
        'highest_status':'human_reviewed','final_status':'rejected','unchanged_content_hash':candidate['payload']['candidate_content_hash'],
        'all_counterexamples_retained':True},'cli_commands':commands,'formal_verification':False,'real_api_calls':0,
        'counterexample_search_executed':False,'new_optimization_experiments':False})
print(json.dumps({'status':'passed','real_cases':len(real),'real_user_approvals':0,'simulated_decisions':3,
    'cli_commands':len(commands),'source_unchanged':True,'formal_verification':False}))

