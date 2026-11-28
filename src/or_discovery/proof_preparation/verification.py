"""Independent Lean checking, with closed proof grammar and native axiom inspection.

Only this local, pinned Lean invocation can issue an attestation. No backend claim,
injected runner, JSON success flag or string 'proof found' can do so.
"""
import hashlib
import json
from pathlib import Path
import re
from uuid import uuid4

from ..agent_models import now
from ..conjectures import validation as v
from ..conjectures.paths import SourcePolicy
from ..storage import write_json_new
from .models import PreparationError,FormalVerificationAttestation
from .packages import load_package
from .process import run_bounded

POLICY='lean-core-closed-tactics-native-axioms-v1'
STANDARD_AXIOMS={'propext','Classical.choice','Quot.sound'}


def parse_proof(source,task):
    if len(source.encode('utf-8'))>65536: raise PreparationError('proof_source_size_limit')
    prefix='theorem '+task['theorem_name']+' : '+task['goal']+' := by\n'
    normalized=source.replace('\r\n','\n')
    if not normalized.startswith(prefix): raise PreparationError('theorem_name_or_type_mismatch')
    body=normalized[len(prefix):]; lines=body.splitlines()
    if not lines or len(lines)>100: raise PreparationError('proof_body_missing_or_too_large')
    for line in lines:
        text=line.strip()
        if not text: continue
        if text in {'rfl','decide','constructor'}: continue
        if re.fullmatch(r'intro(?: [a-zA-Z][a-zA-Z0-9_]{0,63}){1,16}',text): continue
        if text=='unfold '+task['goal']: continue
        raise PreparationError('proof_commands_outside_reviewed_tactic_allowlist')
    if not any(line.strip() for line in lines): raise PreparationError('proof_body_missing_or_too_large')
    return '\n'.join('  '+line.strip() for line in lines if line.strip())+'\n'


def check_kernel_output(output,theorem,goal,exit_code):
    if exit_code!=0: raise PreparationError('lean_compilation_or_kernel_failed')
    messages=[]
    for line in output.splitlines():
        try: item=json.loads(line)
        except ValueError: raise PreparationError('lean_output_not_native_json') from None
        if not isinstance(item,dict) or not isinstance(item.get('data'),str): raise PreparationError('lean_output_not_native_json')
        if item.get('severity')=='error': raise PreparationError('lean_compilation_or_kernel_failed')
        messages.append(item['data'])
    checked=[text for text in messages if ' '.join(text.split())==theorem+' : '+goal]
    if len(checked)!=1: raise PreparationError('elaborated_theorem_type_mismatch')
    axiom_messages=[text for text in messages if text.startswith("'"+theorem+"' ")]
    if len(axiom_messages)!=1: raise PreparationError('native_axiom_inspection_missing')
    text=axiom_messages[0]
    if text=="'"+theorem+"' does not depend on any axioms": axioms=[]
    else:
        prefix="'"+theorem+"' depends on axioms: ["
        if not text.startswith(prefix) or not text.endswith(']'): raise PreparationError('native_axiom_inspection_invalid')
        axioms=[a.strip() for a in text[len(prefix):-1].split(',') if a.strip()]
    if 'sorryAx' in axioms: raise PreparationError('sorry_ax_dependency')
    if set(axioms)-STANDARD_AXIOMS: raise PreparationError('unapproved_axiom_dependency')
    return {'axioms':axioms,'standard_axioms':[a for a in axioms if a in STANDARD_AXIOMS],
        'custom_axioms':[],'theorem_type_text':checked[0],'theorem_type_hash':hashlib.sha256(checked[0].encode()).hexdigest()}


class ProofVerifier:
    def __init__(self,environment): self.environment=environment

    def verify(self,package_path,proof_path,output_root,*,timeout=30):
        package_path=Path(package_path).absolute(); proof_path=Path(proof_path).absolute()
        root=Path(output_root).absolute()/str(uuid4())
        policy=SourcePolicy([str(package_path),str(proof_path)],[str(package_path),str(proof_path)],str(root),max_file_bytes=65536)
        root=policy.output(root); root.mkdir(parents=True,exist_ok=False)
        result={'schema_version':1,'record_type':'proof_verification_attempt','attempt_id':root.name,'created_at':now(),
            'status':'attestation_invalid','kernel_checked':False,'formal_verification':False,'error':None,
            'attestation_path':None,'path':str(root),'package_path':str(package_path),'proof_path':str(proof_path),
            'verification_policy_version':POLICY,'verification_command':None,'verification_exit_code':None}
        try:
            package=load_package(package_path); result['proof_package_hash']=package['proof_package_hash']
            raw=policy.read(proof_path); body=parse_proof(raw.decode('utf-8'),package['task'])
            proof_hash=hashlib.sha256(raw).hexdigest(); result['proof_source_hash']=proof_hash
            with (root/'received-proof.lean').open('xb') as stream: stream.write(raw)
            if self.environment is None: raise PreparationError('pinned_lean_environment_required')
            # Do not accept substituted runner/environment objects as a trusted attestation authority.
            from .environment import LeanEnvironment
            if type(self.environment) is not LeanEnvironment: raise PreparationError('untrusted_verification_environment')
            state=self.environment.validate(); executable=Path(state['toolchain_root'])/'bin'/'lean.exe'
            for name in ('lean','lake'):
                probe=run_bounded(Path(state['toolchain_root'])/'bin'/(name+'.exe'),['--version'],cwd=root,log_path=root/(name+'-version.log'),timeout=timeout)
                if probe['error'] or probe['exit_code']!=0 or probe['output'].strip()!=state[name+'_version']:
                    raise PreparationError('toolchain_version_mismatch','stale')
            theorem=package['task']['theorem_name']; goal=package['task']['goal']
            source=package['source']+'\ntheorem '+theorem+' : '+goal+' := by\n'+body+'\nexample : '+goal+' := '+theorem+'\n#print axioms '+theorem+'\n#check '+theorem+'\n'
            driver=root/'Verify.lean'
            with driver.open('x',encoding='utf-8',newline='\n') as stream: stream.write(source)
            driver_hash=v.file_sha256(driver)
            attempt=run_bounded(executable,['--json','--memory=512','--threads=1',str(driver)],cwd=root,log_path=root/'lean-verification.log',timeout=timeout)
            result.update(verification_command=attempt['command'],verification_exit_code=attempt['exit_code'])
            result['status']='proof_compile_failed'
            if attempt['error']: raise PreparationError(attempt['error'])
            kernel=check_kernel_output(attempt['output'],theorem,goal,attempt['exit_code'])
            # Reject any edit to the task, authorization, dependencies or proof during checking.
            current=load_package(package_path); current_state=self.environment.validate()
            if current['proof_package_hash']!=package['proof_package_hash'] or current_state!=state or v.file_sha256(driver)!=driver_hash or hashlib.sha256(policy.read(proof_path)).hexdigest()!=proof_hash:
                raise PreparationError('verification_inputs_changed','stale')
            attestation={'schema_version':1,'record_type':'formal_verification_attestation','attestation_id':str(uuid4()),
                'project_id':package['obligation']['project_id'],'candidate_ref':package['obligation']['candidate_ref'],
                'candidate_content_hash':package['obligation']['candidate_content_hash'],'proof_obligation_hash':package['obligation']['content_hash'],
                'proof_package_hash':package['proof_package_hash'],'lean_source_hash':package['manifest']['lean_source_hash'],
                'proof_source_hash':proof_hash,'theorem_name':theorem,'theorem_type_hash':kernel['theorem_type_hash'],
                'theorem_type_hash_kind':'lean_check_rendered_declaration_utf8_sha256',
                'verification_driver_hash':driver_hash,
                'lean_version':state['lean_version'],'lake_version':state['lake_version'],'lean_toolchain_hash':state['lean_toolchain_hash'],
                'lake_manifest_hash':state['lake_manifest_hash'],'dependency_commits':state['dependency_commits'],
                'dependency_source_hashes':state['dependency_source_hashes'],'verification_command':attempt['command'],
                'verification_exit_code':attempt['exit_code'],'verification_result':'proof_kernel_verified','kernel_checked':True,
                'axiom_dependencies':{'standard':kernel['standard_axioms'],'custom':kernel['custom_axioms']},'sorry_ax_present':False,
                'verification_policy_version':POLICY,'verification_log_hash':v.file_sha256(root/'lean-verification.log'),'verified_at':now(),
                'verification_scope':'isolated_test_fixture' if package['obligation']['fixture_only'] else 'approved_research_candidate',
                'assumptions_hash':package['manifest']['assumptions_hash'],'environment_fingerprint':state['environment_fingerprint'],
                'toolchain_binary_hashes':state['toolchain_binary_hashes']}
            attestation['content_hash']=v.canonical_hash(attestation); FormalVerificationAttestation.from_dict(attestation)
            attestation_path=root/'attestations'/ (attestation['attestation_id']+'.json')
            attestation_path.parent.mkdir(exist_ok=False); write_json_new(attestation_path,attestation)
            result.update(status='proof_kernel_verified',kernel_checked=True,formal_verification=True,
                attestation_path=str(attestation_path),attestation_hash=attestation['content_hash'],verification_scope=attestation['verification_scope'])
        except (ValueError,KeyError,TypeError,OSError,UnicodeError) as exc:
            result.update(error=getattr(exc,'code','verification_input_invalid'),kernel_checked=False,formal_verification=False,attestation_path=None)
        write_json_new(root/'attempt.json',result); return result
