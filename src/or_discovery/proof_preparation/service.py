"""Thin preparation coordinator. Blocked candidates produce diagnostics only."""
from pathlib import Path
from uuid import uuid4

from ..storage import write_json_new
from ..conjectures.paths import SourcePolicy
from .readiness import ProofReadinessValidator
from .obligations import ProofObligationBuilder
from .packages import export_package
from .models import PreparationError


class ProofPreparationService:
    def __init__(self,registry): self.registry=registry

    def prepare(self,project_id,conjecture_id,version,output_root):
        ready=ProofReadinessValidator(self.registry).inspect(project_id,conjecture_id,version)
        context=ready['payload']['source_context']
        sources=[context['path']] if context else [str(getattr(self.registry,'path'))]
        directory=Path(output_root).absolute(); policy=SourcePolicy(sources,sources,str(directory))
        directory=policy.output(directory); directory.mkdir(parents=True,exist_ok=False)
        write_json_new(directory/'readiness.json',ready)
        result={'status':ready['payload']['status'],'readiness_path':str(directory/'readiness.json'),
            'obligation_path':None,'package_path':None,'formal_verification':False}
        if result['status']=='ready_for_preparation':
            snapshot=self.registry.snapshot(project_id,conjecture_id,version)
            obligation=ProofObligationBuilder().build(snapshot['candidate'],snapshot,ready)
            write_json_new(directory/'obligation.json',obligation); result['obligation_path']=str(directory/'obligation.json')
            try:
                package=export_package(obligation,directory/'proof-packages'); result['package_path']=package['path']
                result['proof_package_hash']=package['proof_package_hash']
            except PreparationError as exc:
                result.update(status=exc.status,error=exc.code)
        write_json_new(directory/'preparation.json',result); return result
