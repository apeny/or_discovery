"""Explicit bounded M4.5 acceptance; no original writes, research approval or API."""
import copy
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))

from tests.proof_fixtures import fixture,expression
from or_discovery.storage import write_json_new
from or_discovery.conjectures import validation as v
from or_discovery.conjectures.ast import integer,finite_set,variable,quantified,NAT,BOOL
from or_discovery.proof_preparation.models import read
from or_discovery.proof_preparation.registry import SnapshotRegistry,ExistingRegistry
from or_discovery.proof_preparation.readiness import ProofReadinessValidator
from or_discovery.proof_preparation.obligations import ProofObligationBuilder
from or_discovery.proof_preparation.service import ProofPreparationService
from or_discovery.proof_preparation.packages import load_package
from or_discovery.proof_preparation.backends import FakeProofBackend,DanusAdapter,ArchonAdapter
from or_discovery.proof_preparation.environment import LeanEnvironment
from or_discovery.proof_preparation.verification import ProofVerifier
from or_discovery.proof_preparation.attestation import show_attestation
from or_discovery.proof_preparation.symbols import MathematicalDefinitionResolver
from or_discovery.proof_preparation.process import run_bounded
from or_discovery.knowledge_graph.store import GraphStore

base=Path('validation/m4-5').absolute(); root=base/'final-acceptance'; root.mkdir(exist_ok=False)
previous=read('validation/m4-4-phase-4b/verification.json')['acceptance']; cases=[]
for case in previous['cases']:
    name=case['case']; cid='761b04a9-6219-4732-b378-ba15c34abd87' if name=='monotonicity' else '2cc93923-92d4-401b-9d6e-7c2195ab54cf'
    version=2 if name=='monotonicity' else 1; project='85720e4a-767f-4ea2-9688-a336ab0b6e75'
    registry=ExistingRegistry(previous['registry_root'],search_run=case.get('regression_run_path',case['source_search_run']))
    snapshot=registry.snapshot(project,cid,version)
    prepared=ProofPreparationService(registry).prepare(project,cid,version,root/'real-cases'/name)
    diagnostic=read(prepared['readiness_path'])
    cases.append({'case':name,'candidate':diagnostic['payload']['candidate'],'status':prepared['status'],
        'current_state':snapshot['candidate']['payload']['status'],'critic':snapshot['critic_reports'][-1]['payload']['verdict'],
        'counterexample':snapshot['counterexample_results'][-1]['payload'],
        'human_proof_approval':False,'findings':diagnostic['payload']['findings'],'package_path':prepared['package_path']})
    assert prepared['status']=='blocked' and prepared['package_path'] is None
print('real cases blocked as expected',flush=True)

environment=LeanEnvironment(base/'lean-environment-final/environment.json'); environment.validate()
asts={'finite_forall':expression()}
exists=expression(); symbol=copy.deepcopy(exists['symbols'][0]); symbol.update(symbol_id='y',display_name='TEST ONLY y'); exists['symbols'].append(symbol)
exists['expression']['body']=quantified('Exists','y',finite_set([integer(0),integer(1)],NAT),{'node_type':'Comparison','operator':'eq','left':variable('x'),'right':variable('y')}); asts['forall_exists']=exists
def comparison(left,right): return {'schema_version':1,'record_type':'mathematical_expression','symbols':[],'expression':{'node_type':'Comparison','operator':'eq','left':left,'right':right}}
asts['nat_subtract_int']=comparison({'node_type':'Subtraction','left':integer(0),'right':integer(1)},integer(-1))
rat={'node_type':'Constant','kind':'rational','numerator':'1','denominator':'2'}; asts['rational']=comparison(rat,copy.deepcopy(rat))
asts['vector_index']=comparison({'node_type':'IndexedVariable','base':{'node_type':'Tuple','items':[integer(2),integer(3)]},'index':integer(1)},integer(3))
boolean=expression(); boolean['symbols'][0]['sort']=BOOL; boolean['expression']=quantified('ForAll','x',finite_set([{'node_type':'Constant','kind':'boolean','value':True}],BOOL),variable('x')); asts['bool_prop']=boolean
assumption=expression(); assumption['expression']['body']={'node_type':'Implication','antecedent':{'node_type':'Inequality','operator':'ge','left':variable('x'),'right':integer(0)},'consequent':assumption['expression']['body']}; asts['assumption']=assumption
packages=[]; translations=[]
for name,ast in asts.items():
    data=fixture(root/'fixtures'/name,ast,with_assumption=name=='assumption'); registry=SnapshotRegistry(data['path'],allow_test_fixture=True)
    prepared=ProofPreparationService(registry).prepare(data['project_id'],data['conjecture_id'],1,root/'preparations'/name)
    package=load_package(prepared['package_path']); packages.append({'case':name,'context':str(data['path']),**prepared}); translations.append(package['translation'])
    print('prepared TEST ONLY '+name,flush=True)

# One real Lean invocation checks all generated proposition definitions.
imports=sorted({i for t in translations for i in t['imports']}); text=''.join('import '+i+'\n' for i in imports)
for item in translations:
    text+='\n'+'\n'.join(line for line in item['source'].splitlines() if not line.startswith('import '))+'\n#check '+item['statement_name']+'\n'
elaboration=root/'elaboration'; elaboration.mkdir(); source=elaboration/'Statements.lean'
with source.open('x',encoding='utf-8',newline='\n') as stream: stream.write(text)
state=environment.validate(); elaborated=run_bounded(Path(state['toolchain_root'])/'bin/lean.exe',['--json','--memory=512','--threads=1',str(source)],cwd=elaboration,log_path=elaboration/'lean.log')
assert elaborated['exit_code']==0 and elaborated['error'] is None,elaborated
elaborated.update(source_sha256=v.file_sha256(source),case_count=len(translations),formal_verification=False)
write_json_new(root/'elaboration.json',elaborated); print('all statements elaborated',flush=True)

primary=packages[0]; backend=FakeProofBackend(root/'fake-backend'); request=backend.prepare_request(primary['package_path']); returned=backend.collect_result(backend.submit(request))
verifier=ProofVerifier(environment); verified=[]
for _ in range(2):
    result=verifier.verify(primary['package_path'],returned['proof_path'],base/'proof-attempts')
    assert result['status']=='proof_kernel_verified',result
    show_attestation(result['attestation_path']); verified.append(result); print('kernel verified TEST ONLY fixture',flush=True)
# Real compiler failure, not a fake failure flag.
package=load_package(primary['package_path']); wrong=root/'wrong-proof.lean'
with wrong.open('x',encoding='utf-8') as stream: stream.write('theorem '+package['task']['theorem_name']+' : '+package['task']['goal']+' := by\n  decide\n')
failed=verifier.verify(primary['package_path'],wrong,base/'proof-attempts'); assert failed['status']=='proof_compile_failed' and not failed['kernel_checked']

# Bounded, read-only EconCSLib lookup using the actual project's snapshot.
store=GraphStore();
with store._connect() as db:
    row=db.execute("SELECT project_id,id FROM snapshots WHERE json_extract(payload,'$.resource.name')='EconCSLib' ORDER BY created_at LIMIT 1").fetchone()
if row:
    project,snapshot_id=row
    with store._connect() as db:
        node_id=db.execute("SELECT id FROM nodes WHERE project_id=? AND snapshot_id=? AND node_type='Definition' LIMIT 1",(project,snapshot_id)).fetchone()[0]
    econ=MathematicalDefinitionResolver(graph_store=store).resolve_theorem(node_id,project,snapshot_id=snapshot_id)
else: econ={'resolution_status':'unresolved','reason':'No existing EconCSLib graph snapshot; no import performed.'}
write_json_new(root/'econcslib-reference.json',econ)
caps={name:cls(base/'backend-audit'/folder/'audit.json').capabilities() for name,cls,folder in [('danus',DanusAdapter,'Danus'),('archon',ArchonAdapter,'Archon')]}
output={'real_cases':cases,'test_packages':packages,'lean_elaboration_results':elaborated,'proof_verifications':verified,
    'negative_verification':failed,'fake_backend_request':request,'fake_backend_result':returned,'backend_capabilities':caps,
    'econcslib_reference':econ,'formal_research_theorems_created':0,'formal_research_verification':False}
write_json_new(root/'acceptance.json',output); print(json.dumps({'real_blocked':len(cases),'test_packages':len(packages),'kernel_verified':len(verified),'econ_reference':econ['resolution_status']}))
