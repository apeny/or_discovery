"""Negative handoff cases with actual pinned-environment checks."""
import copy
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tests.proof_fixtures import fixture,expression
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.ast import integer,finite_set
from or_discovery.storage import write_json_new
from or_discovery.proof_preparation.models import read
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.service import ProofPreparationService
from or_discovery.proof_preparation.environment import LeanEnvironment
from or_discovery.proof_preparation.verification import ProofVerifier

root=Path('validation/m4-5').absolute(); output=root/'negative-acceptance'; output.mkdir(exist_ok=False)
ast=expression(); ast['symbols'][0]['sort']={'name':'Real'}; ast['expression']['domain']=finite_set([integer(0)],{'name':'Real'})
data=fixture(output/'TEST_ONLY-exact-real',ast); registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
unsupported=ProofPreparationService(registry).prepare(data['project_id'],data['conjecture_id'],1,output/'unsupported-real')
assert unsupported['status']=='unsupported' and unsupported['package_path'] is None
accepted=read(root/'final-acceptance/acceptance.json'); package=accepted['test_packages'][0]['package_path']; proof=accepted['fake_backend_result']['proof_path']
environment=read(root/'lean-environment-final/environment.json'); failed=[]
for name in ('version','dependency-commit'):
    modified=copy.deepcopy(environment)
    if name=='version': modified['lean_version']=modified['lean_version'].replace('4.35.0','4.34.0')
    else: modified['dependency_commits']['lean4']='0'*40
    modified['environment_fingerprint']=v.canonical_hash({k:x for k,x in modified.items() if k!='environment_fingerprint'})
    path=output/(name+'.json'); write_json_new(path,modified)
    result=ProofVerifier(LeanEnvironment(path)).verify(package,proof,root/'proof-attempts')
    assert not result['kernel_checked'] and result['attestation_path'] is None,result
    failed.append({'case':name,**result})
write_json_new(output/'results.json',{'unsupported_ast_cases':[{'case':'exact_real_without_confirmed_mathlib',**unsupported}],
    'negative_environment_cases':failed})
print('Unsupported exact Real and changed version/commit correctly rejected.')
