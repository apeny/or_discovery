"""Bounded direct subprocesses with a minimal, secret-free environment."""
import os
from pathlib import Path
import subprocess
import time

from .models import PreparationError


def sterile_environment(executable,temporary_directory):
    root=os.environ.get('SystemRoot',r'C:\Windows')
    return {'SystemRoot':root,'WINDIR':root,'PATH':str(Path(executable).parent)+os.pathsep+str(Path(root)/'System32'),
        'TEMP':str(temporary_directory),'TMP':str(temporary_directory),'NO_COLOR':'1'}


def run_bounded(executable,arguments,*,cwd,log_path,timeout=30,max_output_bytes=2*1024*1024):
    executable=Path(executable).absolute(); cwd=Path(cwd).absolute(); log_path=Path(log_path).absolute()
    if not executable.is_file() or not 0<timeout<=120 or not 0<max_output_bytes<=8*1024*1024:
        raise PreparationError('executable_or_process_limit_invalid')
    command=[str(executable),*arguments]; started=time.monotonic(); failure=None
    with log_path.open('xb') as stream:
        process=subprocess.Popen(command,cwd=str(cwd),env=sterile_environment(executable,cwd),stdin=subprocess.DEVNULL,
            stdout=stream,stderr=subprocess.STDOUT,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            while process.poll() is None:
                if time.monotonic()-started>timeout: failure='process_timeout'; break
                if log_path.stat().st_size>max_output_bytes: failure='process_output_limit'; break
                time.sleep(.02)
            if failure: process.kill()
        finally:
            process.wait()
    if log_path.stat().st_size>max_output_bytes: failure='process_output_limit'
    # A bounded file read, even if a process exceeded the disk-output limit between polls.
    with log_path.open('rb') as stream: output=stream.read(max_output_bytes).decode('utf-8',errors='replace')
    return {'command':command,'exit_code':process.returncode,'output':output,'error':failure,
        'elapsed_seconds':time.monotonic()-started,'log_path':str(log_path),'truncated':failure=='process_output_limit'}
