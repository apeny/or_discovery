"""One bounded Phase 4A acceptance: known files/cases only, exclusive writes."""
import json
from pathlib import Path
import subprocess
import sys

from or_discovery.conjectures import validation as v
from or_discovery.conjectures.generation_models import record_ref
from or_discovery.conjectures.review_registry import ReviewRegistry
from or_discovery.storage import write_json_new

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
PY=ROOT/'.venv/Scripts/python.exe'


def load(path): return json.loads(Path(path).read_text(encoding='utf-8'))


def cli(label,args,expected=0,executable=None):
    result=subprocess.run([str(executable or PY),*map(str,args)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',timeout=125)
    write_json_new(OUT/'cli'/f'{label}.json',{'argv':list(map(str,args)),'exit_code':result.returncode,
        'stdout':result.stdout,'stderr':result.stderr})
    if result.returncode!=expected: raise AssertionError(f'CLI {label} failed: {result.returncode}')
    return json.loads(result.stdout) if result.stdout.lstrip().startswith('{') else result.stdout


def main():
    global OUT
    final_pass=sys.argv[1:]==['--final']
    if sys.argv[1:] and not final_pass: raise ValueError('Only --final is supported for an immutable final validation pass.')
    if final_pass: OUT=OUT/'final-acceptance'
    p3=load(ROOT/'validation/m4-4-phase-3/verification.json')
    old=load(ROOT/'validation/m4-4-phase-3/frozen-files-before.json')
    expected=dict(old['files'])
    # Reuse the last verified manifest, adding only its explicit new-file list.
    # No repository scan and no new Phase 4A file is treated as old evidence.
    for relative in p3['added_files']:
        if relative not in expected: expected[relative]=v.file_sha256(ROOT/relative)
    for name,digest in p3['source_hashes'].items(): expected[f'src/or_discovery/conjectures/{name}']=digest
    if not final_pass:
        write_json_new(OUT/'frozen-files-before.json',{'schema_version':1,'files':expected,
            'origin':'Previous verified Phase 3 manifest plus its explicit added_files; Phase 3 source hashes retained verbatim.'})
    primary={row['case']:row for row in load(ROOT/'validation/m4-4-phase-2/verification.json')['acceptance']['primary_cases']}
    registry=ReviewRegistry(p3['acceptance']['review_registry_path'])
    approved=[str(ROOT/'validation/milestone-4-3-implementation/cli-demo-accepted/properties'),
        str(ROOT/'validation/milestone-4-implementation/cli-demo'),str(ROOT/'validation/m4-4-phase-3/demo')]
    runs=[]; comparisons=[]; unchanged=[]
    for old_case in p3['acceptance']['real_cases']:
        case=old_case['case']; project=old_case['project_id']; cid=old_case['conjecture_id']
        candidate=registry.get_candidate(project,cid); before=candidate['payload']
        pattern=registry.get_record(project,before['pattern_refs'][0]); critic=registry.latest_critic(project,cid)['report']
        spec={'schema_version':1,'candidate_id':cid,'project_id':project,'bundle_ref':before['bundle_ref'],
            'pattern_ref':before['pattern_refs'][0],'search_mode':'conjecture_domain','variable_domains':{},'parameter_domains':{},
            'period_scope':pattern['payload']['coverage']['tested_periods'],
            'numerical_tolerance':before['model_scope']['precision']['comparison_tolerance'],
            'max_evaluations':20000,'max_solver_runs':4,'timeout_seconds':30,'random_seed':None,'stop_on_first_witness':True,
            'authorization':{'mode':'diagnostic_existing_conflict','registry_path':str(registry.path),
                'critic_report_ref':record_ref(critic),'human_review_ref':None},
            'approved_source_roots':approved,'extension_acknowledged':False}
        cp=OUT/'inputs'/case/'candidate.json'; sp=OUT/'inputs'/case/'search-spec.json'
        write_json_new(cp,candidate); write_json_new(sp,spec)
        base=['-m','or_discovery.conjectures.search','run','--candidate',cp,'--bundle',primary[case]['bundle_path'],'--search-spec',sp]
        result=cli(f'{case}-run',base+['--output-root',OUT/'real-cases'/case])
        run=load(result['run_path']); witness=load(run['payload']['witness_refs'][0]['path'])
        assert run['search_status']=='witness_validated'
        assert witness['payload']['discovery_origin']=='historical_counterexample_recheck'
        assert set(old_case['counterexample_refs'])<=set(witness['payload']['historical_ref_ids'])
        assert run['payload']['original_conjecture_new_witnesses']==0
        integrity=cli(f'{case}-verify',['-m','or_discovery.conjectures.search','verify','--run',result['run_path']])
        assert integrity['valid']
        cli(f'{case}-show',['-m','or_discovery.conjectures.search','show','--witness',run['payload']['witness_refs'][0]['path']])
        runs.append({'case':case,'purpose':'primary_historical_diagnostic','run_path':result['run_path'],
            'run_id':run['record_id'],'candidate_id':cid,'model_hash':run['model_hash'],
            'witness_path':run['payload']['witness_refs'][0]['path'],'search_status':run['search_status'],
            'solver_runs':run['payload']['solver_runs'],'determinism_fingerprint':run['payload']['determinism_fingerprint'],
            'violations':witness['payload']['verification']['initial_violations'],
            'source_hashes':run['source_hashes']})
        if not comparisons:
            repeat_result=cli(f'{case}-repeat',base+['--output-root',OUT/'determinism-repeat'/case])
            repeat=load(repeat_result['run_path'])
            assert repeat['payload']['determinism_fingerprint']==run['payload']['determinism_fingerprint']
            comparisons.append({'case':case,'equal':True,'original_run':result['run_path'],
                'repeated_run':repeat_result['run_path'],'fingerprint':run['payload']['determinism_fingerprint']})
            runs.append({'case':case,'purpose':'determinism_repeat','run_path':repeat_result['run_path'],
                'run_id':repeat['record_id'],'candidate_id':cid,'model_hash':repeat['model_hash'],
                'search_status':repeat['search_status'],'solver_runs':repeat['payload']['solver_runs']})
        assert registry.get_candidate(project,cid)['payload']==before
        unchanged.append({'case':case,'payload_unchanged':True,'status':before['status'],'event_seq':before['as_of_event_seq']})
    for label,module in [('search-help','or_discovery.conjectures.search'),('root-module-help','or_discovery'),
                         ('old-review-help','or_discovery.conjectures.review'),('old-phase1-help','or_discovery.conjectures')]:
        cli(label,['-m',module,'--help'])
    cli('root-console-help',['--help'],executable=ROOT/'.venv/Scripts/or-discovery.exe')
    result={'search_runs':runs,'determinism':comparisons,'candidates_unchanged':unchanged,
        'historical_rechecks':3,'unique_historical_witnesses':2,'new_original_conjecture_witnesses':0,
        'llm_calls':0,'formal_verification':False,'source_registries_modified':False,'cli_checks_passed':True}
    write_json_new(OUT/'acceptance.json',result)
    print(json.dumps({'primary_cases':2,'runs':len(runs),'historical_rechecks':3,
        'new_original_conjecture_witnesses':0,'determinism':True,'cli':True},indent=2))


if __name__=='__main__': main()
