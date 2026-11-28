"""Export the seven accepted TEST ONLY obligations at the requested delivery root."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from or_discovery.storage import write_json_new
from or_discovery.proof_preparation.models import read
from or_discovery.proof_preparation.packages import export_package,load_package
from or_discovery.proof_preparation.environment import LeanEnvironment
from or_discovery.proof_preparation.verification import ProofVerifier

root=Path('validation/m4-5').absolute(); accepted=read(root/'final-acceptance/acceptance.json'); published=[]
for item in accepted['test_packages']:
    original=load_package(item['package_path']); package=export_package(original['obligation'],root/'proof-packages')
    assert package['proof_package_hash']==original['proof_package_hash']
    published.append({'case':item['case'],'path':package['path'],'proof_package_hash':package['proof_package_hash']})
verifier=ProofVerifier(LeanEnvironment(root/'lean-environment-final/environment.json'))
verified=verifier.verify(published[0]['path'],accepted['fake_backend_result']['proof_path'],root/'proof-attempts')
assert verified['status']=='proof_kernel_verified',verified
write_json_new(root/'delivered-packages.json',{'fixture_only':True,'packages':published,'verification':verified})
print('Delivered TEST ONLY packages:',len(published),'; verified:',verified['status'])
