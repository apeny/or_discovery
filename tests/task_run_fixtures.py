"""Small, isolated task-ledger fixtures; no mathematical approval is created."""
from pathlib import Path
from uuid import uuid4


def profile(*steps):
    return {'profile_id':'test-material-profile-v1','steps':[
        {'step_name':name,'requirement':requirement,'depends_on':dependencies,
         'operation':operation,'skip_reason':reason}
        for name,requirement,dependencies,operation,reason in steps]}


def minimal_profile():
    return profile(('input_validation','required',[],'inputs.validate',None),
                   ('finalization','required',['input_validation'],'task.finalize',None))


def create(ledger,root,*,project=None,workflow=None,key='create-test',fixture_only=False):
    root=Path(root); source=root/'inputs'; source.mkdir(parents=True,exist_ok=True)
    return ledger.create_task(project_id=project or str(uuid4()),task_type='material_review',
        task_title='TEST ONLY task ledger acceptance',research_question='Inspect explicitly selected research material.',
        workflow_profile=workflow or minimal_profile(),source_roots=[str(source)],output_root=str(root/'outputs'),
        config={'mode':'offline'},fixture_only=fixture_only,idempotency_key=key)
