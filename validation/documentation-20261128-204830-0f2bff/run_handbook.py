"""Execute the exact PowerShell handbook fences under an offline UTF-8 environment."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
RUN=OUT/'handbook-verified'; RUN.mkdir(exist_ok=False)
blocks=json.loads((OUT/'powershell-blocks.json').read_text(encoding='utf-8'))
chosen=[b for b in blocks if b['path'].replace('\\','/')=='docs/windows-user-guide.md']
assert len(chosen)==9
source="$ErrorActionPreference = 'Stop'\n$PSNativeCommandUseErrorActionPreference = $true\n"
source+='\n'.join(b['source'] for b in chosen)
source+='\n'+'''$summary = [ordered]@{
  status='passed'
  run_root=$run
  project_path=$withData
  session_id=$session.id
  experiment_id=$record.experiment_id
  property_id=$property.property_id
  proof_run=$proofRun
  guide_blocks=9
  provider='mock'
  real_api_calls=0
}
if (-not (Test-Path -LiteralPath $withData) -or -not $session.id -or -not $record.experiment_id -or -not $property.property_id) { throw 'Handbook native commands did not create the required artifacts' }
$collectionFiles = @(Get-ChildItem -LiteralPath $proofRun -Recurse -Filter collection.json -File)
if ($collectionFiles.Count -ne 1) { throw 'Expected one actual proof collection' }
$collection = Get-Content -LiteralPath $collectionFiles[0].FullName -Raw -Encoding UTF8 | ConvertFrom-Json
if ($collection.status -ne 'proof_kernel_verified' -or -not $collection.kernel_checked) { throw 'The isolated Lean fixture did not pass actual checking' }
$summary.proof_status = $collection.status
$summary.verification_scope = $collection.verification_scope
$summary.attestation_path = $collection.attestation_path
$summaryJson = $summary | ConvertTo-Json -Depth 8
[System.IO.File]::WriteAllText($env:OR_DOCS_SUMMARY_PATH, $summaryJson, [System.Text.UTF8Encoding]::new($false))
'''
script=RUN/'handbook.ps1'
with script.open('x',encoding='utf-8-sig',newline='\n') as stream: stream.write(source)
system=os.environ.get('SystemRoot',r'C:\Windows'); ps=Path(sys.argv[1])
env={'SystemRoot':system,'WINDIR':system,'PATH':str(Path(sys.executable).parent)+os.pathsep+str(Path(system)/'System32'),'PATHEXT':'.COM;.EXE;.BAT;.CMD',
    'TEMP':str(OUT/'process-temp'),'TMP':str(OUT/'process-temp'),'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8',
    'PYTHONPATH':str(ROOT/'src'),'OR_DOCS_SUMMARY_PATH':str(RUN/'handbook-results.json')}
with (RUN/'handbook.log').open('xb') as log:
    result=subprocess.run([str(ps),'-NoProfile','-NonInteractive','-File',str(script)],cwd=ROOT,env=env,
        stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,timeout=240,shell=False)
with (RUN/'handbook-exit.json').open('x',encoding='utf-8') as stream: json.dump({'exit_code':result.returncode,'powershell':str(ps)},stream)
print('Handbook exit:',result.returncode)
raise SystemExit(result.returncode)
