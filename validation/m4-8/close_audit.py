"""Close the source audit only when the real baseline has completed."""
import hashlib
import json
import re
from pathlib import Path
from datetime import datetime, timezone

root = Path(__file__).resolve().parents[2]
out = root / 'validation/m4-8'
log = out / 'baseline-tests.log'
text = log.read_text(encoding='utf-8-sig')
match = re.search(r'Ran (\d+) tests in ([\d.]+)s', text)
terminal = text.rstrip().splitlines()[-1]
assert match and re.fullmatch(r'OK(?: \(skipped=\d+\))?', terminal), 'Baseline still running or failed.'
skips = re.search(r'skipped=(\d+)', terminal)
count = int(match[1]); skipped = int(skips[1]) if skips else 0
environment = json.loads((out / 'baseline-environment.json').read_text(encoding='utf-8'))
audit = json.loads((out / 'audit-findings.json').read_text(encoding='utf-8'))
real = json.loads((out / 'audit-real-records.json').read_text(encoding='utf-8'))
assert not (root / 'src/or_discovery/task_runs').exists()
assert not any((root / 'tests').glob('test_task_runs*'))
for file in audit['source_files']:
    assert hashlib.sha256((root / file['path']).read_bytes()).hexdigest() == file['sha256']
result = {'schema_version': 1, 'record_type': 'm4_8_baseline', 'stage': 'M4.8.1',
          'status': 'passed', 'created_at': datetime.now(timezone.utc).isoformat(),
          **environment, 'tests': {'total': count, 'passed': count-skipped, 'skipped': skipped,
          'failures': 0, 'errors': 0, 'seconds': float(match[2]), 'log_path': str(log),
          'log_sha256': hashlib.sha256(log.read_bytes()).hexdigest()},
          'source_files_audited': len(audit['source_files']), 'real_record_checks': len(real['checks']),
          'business_implementation_started': False, 'frozen_files_modified': 0,
          'reuse_requires_frozen_module_changes': False}
with (out / 'baseline.json').open('x', encoding='utf-8', newline='\n') as stream:
    json.dump(result, stream, ensure_ascii=False, indent=2); stream.write('\n')
print(json.dumps(result, ensure_ascii=False, indent=2))
