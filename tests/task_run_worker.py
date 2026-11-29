"""Controlled crash-test child. It never accepts an arbitrary executable."""
import argparse
from pathlib import Path
from threading import Event
from or_discovery.task_runs.ledger import TaskLedger
from or_discovery.task_runs.artifacts import capture_artifact,write_new
from or_discovery.task_runs.operations import prepare_operation


def main():
    p=argparse.ArgumentParser();p.add_argument('--ledger',required=True);p.add_argument('--project',required=True)
    p.add_argument('--task',required=True);p.add_argument('--ready',required=True)
    p.add_argument('--mode',choices=['read_pause','dispatch_pause'],default='read_pause');p.add_argument('--package')
    args=p.parse_args();ledger=TaskLedger(args.ledger);task=ledger.get(args.project,args.task)
    name='proof_handoff' if args.mode=='dispatch_pause' else 'input_validation'
    params={'package_path':args.package,'backend':'archon'} if args.mode=='dispatch_pause' else {'paths':[str(Path(task['io_policy']['source_roots'][0])/'material.txt')]}
    step=ledger.begin_step(args.project,args.task,name,parameters=params,idempotency_key='crash-child')['step']
    root=Path(step['output_root']);root.mkdir(parents=True,exist_ok=False)
    prepared=prepare_operation(task,step['operation'],params)
    inputs=[capture_artifact(task,step['step_run_id'],path,'step_input') for path in prepared['input_paths']]
    ledger.attach_inputs(args.project,args.task,step['step_run_id'],inputs)
    if args.mode=='dispatch_pause':
        from or_discovery.proof_execution.service import ProofExecutionService
        ProofExecutionService().dispatch(args.package,'archon',root/'module-output',allow_test_fixture=task['fixture_only'])
    else:write_new(task,root/'uncommitted-partial.json',{'incomplete':True,'not_completion_evidence':True})
    # The parent waits for this exclusive acknowledgement, then terminates only this child.
    with Path(args.ready).open('x',encoding='utf-8') as stream:stream.write(step['step_run_id'])
    Event().wait(180)


if __name__=='__main__':main()
