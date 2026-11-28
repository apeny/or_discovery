$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Set-Location -LiteralPath 'C:\Users\Administrator\Documents\ChatGPT\吃饭了'
& .\.venv\Scripts\python.exe --version
& .\.venv\Scripts\python.exe -m or_discovery --help
& .\.venv\Scripts\or-discovery.exe --version
$env:OR_DISCOVERY_LLM_PROVIDER = 'mock'
$env:OR_DISCOVERY_LLM_MODEL = 'mock-v1'
$env:PYTHONUTF8 = '1'
$run = Join-Path (Get-Location) ('validation/user-guide-' + [guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $run -ErrorAction Stop | Out-Null
$noEnv = Join-Path $run 'absent.env'
& .\.venv\Scripts\python.exe -m or_discovery --env-file $noEnv doctor
$project = Join-Path $run 'project.json'
$withData = Join-Path $run 'project-with-data.json'
& .\.venv\Scripts\python.exe -m or_discovery project create '库存研究' --description '示例数据检查' --output $project
& .\.venv\Scripts\python.exe -m or_discovery import .\examples\sample.csv --project $project --output $withData
& .\.venv\Scripts\python.exe -m or_discovery project show $withData
$single = Join-Path $run 'csv-research.json'
& .\.venv\Scripts\python.exe -m or_discovery.research --env-file $noEnv run `
  .\examples\sample.csv --question '描述数值分布及局限' --project $withData --output $single
& .\.venv\Scripts\python.exe -m or_discovery.research show $single
$memory = Join-Path $run 'memory'
$created = & .\.venv\Scripts\python.exe -m or_discovery agent --memory $memory create --project $withData
$session = $created | ConvertFrom-Json
& .\.venv\Scripts\python.exe -m or_discovery --env-file $noEnv agent --memory $memory ask `
  $session.id --question '数据能够支持什么研究问题？'
& .\.venv\Scripts\python.exe -m or_discovery --env-file $noEnv agent --memory $memory continue `
  $session.id --question '请补充上一轮的假设和不确定性' --max-context-chars 24000
& .\.venv\Scripts\python.exe -m or_discovery agent --memory $memory history $session.id
$experiments = Join-Path $run 'experiments'
$recordJson = & .\.venv\Scripts\python.exe -m or_discovery.experiments --root $experiments run `
  --config .\examples\optimization\two-product-minimal.json --project $withData
$record = $recordJson | ConvertFrom-Json
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $experiments show $record.experiment_id
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $experiments export `
  $record.experiment_id --output (Join-Path $run 'experiment-export')
& .\.venv\Scripts\python.exe -m or_discovery.experiments --root $experiments reproduce $record.experiment_id
$properties = Join-Path $run 'properties'
& .\.venv\Scripts\python.exe -m or_discovery.discovery --root $properties --experiments-root $experiments inspect $record.experiment_id
$propertyJson = & .\.venv\Scripts\python.exe -m or_discovery.discovery --root $properties --experiments-root $experiments `
  monotonicity $record.experiment_id --axis 0 --direction nonincreasing
$property = $propertyJson | ConvertFrom-Json
& .\.venv\Scripts\python.exe -m or_discovery.discovery --root $properties counterexamples $property.property_id
& .\.venv\Scripts\python.exe -m or_discovery library list
& .\.venv\Scripts\python.exe -m or_discovery library show EconCSLib
& .\.venv\Scripts\python.exe -m or_discovery library search --type lean
& .\.venv\Scripts\python.exe -m or_discovery library retrieve EconCSLib --query Nash --limit 3
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution capabilities --backend archon
# 只有保留的验收样例和固定 Lean 环境均存在时再执行：
$accepted = Get-Content .\validation\m4-6\acceptance\results.json -Raw -Encoding UTF8 | ConvertFrom-Json
$proofRun = Join-Path $run 'proof-handoff'
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution --env-file $noEnv run `
  --package $accepted.package_path --backend archon `
  --proof .\validation\m4-6\acceptance\TEST_ONLY-returned-valid.lean `
  --output-root $proofRun --environment $accepted.environment --allow-test-fixture
$summary = [ordered]@{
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
