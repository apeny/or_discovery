"""Real historical research dossiers plus isolated manual-return compatibility."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))

from or_discovery.storage import write_json_new
from or_discovery.conjectures import validation as v
from or_discovery.research_dossier.service import ResearchDossierService
from or_discovery.proof_preparation.models import read
from or_discovery.proof_preparation.packages import load_package
from or_discovery.proof_preparation.attestation import show_attestation
from or_discovery.proof_execution.service import ProofExecutionService

ROOT=Path.cwd(); OUT=ROOT/'validation/m4-7'; historical=read('validation/m4-4-phase-4b/verification.json')['acceptance']
service=ResearchDossierService(); real=[]; project='85720e4a-767f-4ea2-9688-a336ab0b6e75'
for name,cid,version,search in [
    ('monotonicity-v1','761b04a9-6219-4732-b378-ba15c34abd87',1,historical['cases'][0]['source_search_run']),
    ('monotonicity-v2','761b04a9-6219-4732-b378-ba15c34abd87',2,historical['cases'][0]['regression_run_path']),
    ('submodularity-v1','2cc93923-92d4-401b-9d6e-7c2195ab54cf',1,historical['cases'][1]['source_search_run'])]:
    source={'kind':'registry','path':historical['registry_root'],'project_id':project,'conjecture_id':cid,'version':version,'search_run':search}
    exported=service.export(source,OUT/'research-dossier'); path=Path(exported['path'])
    checked=service.verify(path); offline=service.verify(path,check_current_sources=False)
    assert exported['mode']=='research_only' and not exported['human_handoff_authorized'] and not (path/'proof-package').exists()
    assert 'unresolved' in (path/'lean-statement.lean').read_text(encoding='utf-8')
    assert checked['status']=='current' and not checked['formal_verification']
    real.append({'case':name,'source':source,'export':exported,'verification':checked,'snapshot_verification':offline})
    print(name,exported['counterexample_count'],'preserved violated rows',flush=True)

existing=read('validation/m4-6/acceptance/results.json')
test_source={'kind':'proof_package','path':existing['package_path']}
test=service.export(test_source,OUT/'TEST_ONLY-dossier',allow_test_fixture=True)
path=Path(test['path']); assert service.verify(path,allow_test_fixture=True)['status']=='current'
package=load_package(path/'proof-package'); original=load_package(existing['package_path'])
assert package['proof_package_hash']==original['proof_package_hash']
assert (path/'lean-statement.lean').read_bytes()==(Path(existing['package_path'])/'theorem-statement.lean').read_bytes()
good=OUT/'TEST_ONLY-returned.lean'
with good.open('xb') as stream: stream.write(Path('validation/m4-6/acceptance/TEST_ONLY-returned-valid.lean').read_bytes())
task=package['task']; bad=OUT/'TEST_ONLY-wrong.lean'
with bad.open('x',encoding='utf-8',newline='\n') as stream: stream.write('theorem '+task['theorem_name']+' : '+task['goal']+' := by\n  decide\n')
executor=ProofExecutionService(); returned=[]
for proof,expected in [(good,'proof_kernel_verified'),(bad,'proof_compile_failed')]:
    job=executor.dispatch(path/'proof-package','archon',OUT/'manual-return-jobs',allow_test_fixture=True)
    receipt=executor.receive(job['job_path'],proof,allow_test_fixture=True)
    assert not receipt['kernel_checked']
    result=executor.collect(job['job_path'],existing['environment'],allow_test_fixture=True)
    assert result['status']==expected,result
    assert not result['native_agent_executed'] and not result['research_formal_verification']
    if result['attestation_path']: show_attestation(result['attestation_path'])
    returned.append({'job':job,'receipt':receipt,'collection':result})
    print('manual file return:',result['status'],flush=True)
assert not service.verify(path,allow_test_fixture=True)['formal_verification']
record={'real_research_dossiers':real,'isolated_dossier':test,'isolated_source':test_source,'manual_returns':returned,
    'environment':existing['environment'],'real_approvals_created':0,'theorems_created':0,'paid_api_calls':0,
    'external_agent_executions':0,'real_candidate_formal_verification':False}
write_json_new(OUT/'acceptance.json',record)
print('M4.7 acceptance completed.')
