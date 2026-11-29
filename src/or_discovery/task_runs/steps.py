"""Local process identity and lease metadata; no external process is signalled."""
import hashlib
import os
from pathlib import Path
import socket
import sys
from datetime import datetime,timezone,timedelta


def host_identity():return hashlib.sha256((socket.gethostname()+'|'+sys.platform).encode()).hexdigest()


def process_state(pid):
    if type(pid) is not int or pid<=0:return {'status':'unknown','creation_token':'unknown'}
    if os.name=='nt':
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
        kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.CloseHandle.restype=wintypes.BOOL
        kernel.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)];kernel.GetExitCodeProcess.restype=wintypes.BOOL
        kernel.GetProcessTimes.argtypes=[wintypes.HANDLE,*([ctypes.POINTER(wintypes.FILETIME)]*4)];kernel.GetProcessTimes.restype=wintypes.BOOL
        handle=kernel.OpenProcess(0x1000,False,pid)
        if not handle:return {'status':'dead' if ctypes.get_last_error()==87 else 'unknown','creation_token':'unknown'}
        try:
            code=wintypes.DWORD();times=[wintypes.FILETIME() for _ in range(4)]
            if not kernel.GetExitCodeProcess(handle,ctypes.byref(code)):return {'status':'unknown','creation_token':'unknown'}
            if code.value!=259:return {'status':'dead','creation_token':'unknown'}
            if not kernel.GetProcessTimes(handle,*[ctypes.byref(t) for t in times]):return {'status':'alive','creation_token':'unknown'}
            return {'status':'alive','creation_token':str((times[0].dwHighDateTime<<32)|times[0].dwLowDateTime)}
        finally:kernel.CloseHandle(handle)
    try:os.kill(pid,0)  # POSIX existence probe only; never used on Windows.
    except ProcessLookupError:return {'status':'dead','creation_token':'unknown'}
    except (PermissionError,OSError):return {'status':'unknown','creation_token':'unknown'}
    token='unknown'
    try:token=Path('/proc',str(pid),'stat').read_text().rsplit(')',1)[1].split()[19]
    except (OSError,IndexError):pass
    return {'status':'alive','creation_token':token}


def owner_identity():
    state=process_state(os.getpid())
    return {'host_id':host_identity(),'pid':os.getpid(),'creation_token':state['creation_token']}


def new_lease(owner=None,seconds=120):
    point=datetime.now(timezone.utc)
    return {'owner':owner or owner_identity(),'heartbeat_at':point.isoformat(),
            'expires_at':(point+timedelta(seconds=seconds)).isoformat()}


class TaskRunner:
    """Persist a boundary before calling a closed, existing service operation."""
    def __init__(self,ledger):self.ledger=ledger

    def run(self,project,task_run_id,step_name,*,parameters,idempotency_key,parent_attempt_ref=None,retry_reason=None,retry_policy=None):
        import hashlib
        from time import perf_counter_ns
        from .models import LedgerError,canonical_hash
        from .artifacts import capture_artifact,tree_files,write_new,verify_artifact,output_path
        from .operations import validate_parameters,prepare_operation,execute_operation
        from .adapters import RecordInspector
        task=self.ledger.get(project,task_run_id)
        spec=next((s for s in task['workflow_profile']['steps'] if s['step_name']==step_name),None)
        if spec is None:raise LedgerError('stage_not_in_profile')
        validate_parameters(spec['operation'],parameters)
        started=self.ledger.begin_step(project,task_run_id,step_name,parameters=parameters,idempotency_key=idempotency_key,
            parent_attempt_ref=parent_attempt_ref,retry_reason=retry_reason,retry_policy=retry_policy)
        step=started['step'];sid=step['step_run_id']
        parameters=step['parameters']
        if started['replayed']:return {'task':self.ledger.get(project,task_run_id),'step':step,'replayed':True}
        clock=perf_counter_ns();root=output_path(task,step['output_root']);outcome=None;observations=[];extras=[];retry_warnings=[];reserved=False
        def elapsed():return max(0,(perf_counter_ns()-clock)//1000000)
        def capture(paths,kind):
            return [capture_artifact(task,sid,path,kind) for path in paths]
        try:
            root.mkdir(parents=True,exist_ok=False)
            reserved=True
            write_new(task,root/'STARTED.json',{'schema_version':1,'record_type':'task_step_started',
                'task_run_id':task_run_id,'step_run_id':sid,'operation':step['operation'],'config_fingerprint':step['config_fingerprint']})
            prepared=prepare_operation(task,step['operation'],parameters)
            inputs=capture(prepared['input_paths'],'step_input')
            self.ledger.attach_inputs(project,task_run_id,sid,inputs)
            if parent_attempt_ref:
                prior=next(s for s in self.ledger.steps(project,task_run_id) if s['step_run_id']==parent_attempt_ref)
                prior_files={a['path']:a['sha256'] for a in task['input_artifacts'] if a['artifact_id'] in prior['input_refs']}
                current_files={a['path']:a['sha256'] for a in inputs}
                if prior_files!=current_files:
                    if step['retry_policy']=='safe_retry':raise LedgerError('safe_retry_input_hashes_changed')
                    retry_warnings.append('input_hashes_changed_from_parent')
            task=self.ledger.get(project,task_run_id)
            outcome=execute_operation(task,step,prepared);extras=outcome['extra_roots']
            outcome['warnings'].extend(retry_warnings)
            observations=list(prepared['observations'])
            for observation in outcome['observations']:
                if observation not in observations:observations.append(observation)
            result_file=write_new(task,root/'operation-result.json',outcome['result'])
            for artifact in inputs:verify_artifact(task,artifact)
            for observation in observations:RecordInspector().verify(task,observation)
            if outcome['status']=='failed':raise LedgerError('module_operation_failed')
            files=tree_files(task,root)
            for extra in extras:
                for path in tree_files(task,extra):
                    if path not in files:files.append(path)
            outputs=capture(files,'step_output')
            duration=elapsed()
            marker_data={'schema_version':1,'record_type':'task_step_completion','project_id':project,
                'task_run_id':task_run_id,'step_run_id':sid,'operation':step['operation'],'config_fingerprint':step['config_fingerprint'],
                'input_hashes':{a['artifact_id']:a['sha256'] for a in inputs},
                'result_file':{'path':str(result_file),'sha256':hashlib.sha256(result_file.read_bytes()).hexdigest()},
                'output_artifacts':outputs,'observations':observations,'warnings':outcome['warnings'],
                'duration_ms':duration,'status':outcome['status']}
            marker_path=write_new(task,root/'COMPLETE.json',marker_data)
            marker={'path':str(marker_path),'sha256':hashlib.sha256(marker_path.read_bytes()).hexdigest()}
            outputs.append(capture_artifact(task,sid,marker_path,'step_completion_marker'))
            state=self.ledger._complete_step(project,task_run_id,sid,artifacts=outputs,observations=observations,
                warnings=outcome['warnings'],duration_ms=duration,marker=marker,status=outcome['status'])
            return {'task':state['task'],'step':state['steps'][sid],'result':outcome['result'],'replayed':False}
        except Exception as error:
            code='input_missing' if isinstance(error,FileNotFoundError) else 'output_conflict' if isinstance(error,FileExistsError) else getattr(error,'code','operation_failed')
            code=LedgerError(code).code
            # No repr, exception text, traceback, HTTP response or environment dump.
            if reserved and root.is_dir() and not (root/'FAILURE.json').exists():
                write_new(task,root/'FAILURE.json',{'schema_version':1,'record_type':'task_step_failure','task_run_id':task_run_id,
                    'step_run_id':sid,'error_code':code,'safe_error_message':'The operation did not complete; review input hashes and safe diagnostics.'})
            files=tree_files(task,root) if reserved else []
            for extra in extras:
                for path in tree_files(task,extra):
                    if path not in files:files.append(path)
            outputs=capture(files,'failed_step_output')
            valid_observations=[]
            for observation in observations:
                try:
                    RecordInspector().verify(task,observation);valid_observations.append(observation)
                except (ValueError,OSError,KeyError,TypeError):pass
            failed=self.ledger.fail_step(project,task_run_id,sid,code=code,idempotency_key=sid+':failed',
                duration_ms=elapsed(),artifacts=outputs,observations=valid_observations)
            return {'task':self.ledger.get(project,task_run_id),'step':failed,'replayed':False}
