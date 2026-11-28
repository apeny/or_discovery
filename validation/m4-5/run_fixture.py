"""Isolated TEST ONLY end-to-end exercise; never changes a real registry."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))

from tests.proof_fixtures import fixture
from or_discovery.storage import write_json_new
from or_discovery.proof_preparation.registry import SnapshotRegistry
from or_discovery.proof_preparation.service import ProofPreparationService
from or_discovery.proof_preparation.backends import FakeProofBackend
from or_discovery.proof_preparation.environment import LeanEnvironment
from or_discovery.proof_preparation.verification import ProofVerifier

root=Path('validation/m4-5').absolute()
data=fixture(root/'TEST_ONLY-fixture')
registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
result=ProofPreparationService(registry).prepare(data['project_id'],data['conjecture_id'],1,root/'fixture-preparation')
backend=FakeProofBackend(root/'fake-handoffs'); request=backend.prepare_request(result['package_path'])
submission=backend.submit(request); returned=backend.collect_result(submission)
verifier=ProofVerifier(LeanEnvironment(root/'lean-environment/environment.json'))
verified=verifier.verify(result['package_path'],returned['proof_path'],root/'proof-attempts')
write_json_new(root/'fixture-acceptance.json',{'fixture_only':True,'fixture_context':str(data['path']),
    'preparation':result,'request':request,'backend_result':returned,'verification':verified})
print(json.dumps(verified,ensure_ascii=False,indent=2))
