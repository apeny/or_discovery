"""Bounded real-data/CLI acceptance, using only the two approved Phase 4A cases."""
import difflib
import json
from pathlib import Path
import subprocess
import sys

from or_discovery.conjectures import validation as v
from or_discovery.conjectures.refinement.analysis import read
from or_discovery.conjectures.refinement.registry import RefinementRegistry
from or_discovery.conjectures.refinement.models import version_ref
from or_discovery.storage import write_json_new

ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
PY=ROOT/'.venv/Scripts/python.exe'


def cli(label,args,expected=0,executable=PY):
    completed=subprocess.run([str(executable),*map(str,args)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',timeout=150)
    write_json_new(OUT/'cli'/f'{label}.json',{'args':list(map(str,args)),'exit_code':completed.returncode,
        'stdout':completed.stdout,'stderr':completed.stderr})
    assert completed.returncode==expected,(label,completed.returncode)
    return json.loads(completed.stdout) if completed.stdout.lstrip().startswith('{') else completed.stdout


def main():
    p4a=read(ROOT/'validation/m4-4-phase-4a/verification.json')
    cases=[r for r in p4a['search_runs'] if r['purpose']=='primary_historical_diagnostic']
    modified=ROOT/'src/or_discovery/conjectures/counterexample_search/search.py'
    original=OUT/'backups/counterexample-search.py'
    diff=''.join(difflib.unified_diff(original.read_text(encoding='utf-8').splitlines(True),
        modified.read_text(encoding='utf-8').splitlines(True),fromfile='before/src/or_discovery/conjectures/counterexample_search/search.py',
        tofile='after/src/or_discovery/conjectures/counterexample_search/search.py'))
    with (OUT/'counterexample-search.patch').open('x',encoding='utf-8',newline='\n') as stream: stream.write(diff)
    registry=OUT/'registry'; results=[]
    for case in cases:
        label=case['case']; output=OUT/'real-cases'/label
        result=cli(label+'-run',['-m','or_discovery.conjectures.refine','run','--search-run',case['run_path'],
            '--registry-root',registry,'--output-root',output,'--max-iterations','2'],expected=0 if label=='monotonicity' else 2)
        report=read(result['report_path']); p=report['payload']
        if label=='monotonicity':
            assert result['status']=='completed' and result['candidate']['version']==2
            reg=RefinementRegistry(registry); candidate=reg.get_candidate(result['project_id'],result['candidate']['conjecture_id'],2)
            parent=reg.get_candidate(result['project_id'],result['candidate']['conjecture_id'],1)
            assert set(parent['payload']['contradicting_evidence'])<=set(candidate['payload']['contradicting_evidence'])
            assert candidate['payload']['status']=='critic_reviewed' and parent['payload']['status']=='critic_reviewed'
            commit=reg.commits(result['project_id'],result['candidate']['conjecture_id'])[0]
            regression=read(result['regression_run_path'])
            assert regression['payload']['complete'] and regression['search_status']=='no_counterexample_in_tested_domain'
            assert regression['payload']['solver_runs']==1
            cli(label+'-verify',['-m','or_discovery.conjectures.refine','verify','--run',result['regression_run_path']])
            cli(label+'-show',['-m','or_discovery.conjectures.refine','show','--registry-root',registry,
                '--project-id',result['project_id'],'--conjecture-id',result['candidate']['conjecture_id'],'--version','2'])
            results.append({'case':label,'status':result['status'],'parent':version_ref(parent),'new_version':version_ref(candidate),
                'candidate_path':str(output/'iteration-01/candidate.json'),'commit_path':str(reg.commit_path(result['project_id'],result['candidate']['conjecture_id'],2)),
                'report_path':result['report_path'],'critic_verdict':commit['payload']['critic']['payload']['verdict'],
                'restriction':p['restrictions'][0]['rule_key'],'original_stencils':p['restrictions'][0]['original_count'],
                'retained_stencils':p['restrictions'][0]['kept_count'],'witness_membership':p['witness_membership'],
                'regression_run_path':result['regression_run_path'],'regression_status':regression['search_status'],
                'model_hash':regression['model_hash'],'new_real_dp_solves':1,'source_search_run':case['run_path']})
        else:
            assert result['status']=='no_supported_refinement' and result['candidate'] is None and result['regression_run_path'] is None
            results.append({'case':label,'status':result['status'],'new_version':None,'report_path':result['report_path'],
                'reason':p['error_code'],'new_real_dp_solves':0,'source_search_run':case['run_path']})
        cli(label+'-analyze',['-m','or_discovery.conjectures.refine','analyze','--search-run',case['run_path']])
    for name,module in [('new-help','or_discovery.conjectures.refine'),('old-search-help','or_discovery.conjectures.search'),
        ('old-review-help','or_discovery.conjectures.review'),('root-module-help','or_discovery')]:
        cli(name,['-m',module,'--help'])
    cli('root-console-help',['--help'],executable=ROOT/'.venv/Scripts/or-discovery.exe')
    write_json_new(OUT/'acceptance.json',{'cases':results,'registry_root':str(registry),'new_candidate_versions':1,
        'new_real_dp_solves':1,'all_conflicts_retained':True,'human_approvals_created':0,'formal_verification':False,
        'real_llm_api_calls':0,'cli_checks_passed':True,'patch_path':str(OUT/'counterexample-search.patch')})
    print(json.dumps({'cases':[{k:r[k] for k in ('case','status','new_version')} for r in results],
        'new_real_dp_solves':1,'cli_checks_passed':True},indent=2))


if __name__=='__main__': main()
