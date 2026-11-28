"""Explicit pinned core-Lean environment. No downloads, elan, arbitrary Lake files or plugins."""
import hashlib
from pathlib import Path
import re

from ..conjectures import validation as v
from ..conjectures.paths import SourcePolicy
from ..storage import write_json_new
from .models import read,PreparationError
from .process import run_bounded

LAKEFILE='name = "or_discovery_m45_fixture"\nversion = "0.1.0"\n'


def sha(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''): digest.update(chunk)
    return digest.hexdigest()


def environment_state(toolchain,project):
    toolchain=Path(toolchain).absolute(); project=Path(project).absolute()
    policy=SourcePolicy([str(toolchain),str(project)],[str(toolchain),str(project)],None)
    for name in ('lean.exe','lake.exe'): policy.source(toolchain/'bin'/name)
    if policy.read(project/'lakefile.toml').decode()!=LAKEFILE or (project/'lakefile.lean').exists():
        raise PreparationError('only_reviewed_dependency_free_lake_environment_supported')
    manifest=read(project/'lake-manifest.json')
    if manifest.get('packages')!=[]: raise PreparationError('external_dependency_environment_unsupported')
    pin=policy.read(project/'lean-toolchain').decode().strip()
    if not re.fullmatch(r'leanprover/lean4:v[0-9]+\.[0-9]+\.[0-9]+',pin): raise PreparationError('unpinned_lean_toolchain')
    # Pin all core imported objects and their source, not just the top-level import.
    paths=[*sorted((toolchain/'lib'/'lean').glob('Init.*')),toolchain/'src'/'lean'/'Init.lean']
    for base,pattern in ((toolchain/'lib'/'lean'/'Init','*'),(toolchain/'src'/'lean'/'Init','*.lean')):
        paths.extend(sorted(base.rglob(pattern)))
    paths=[path for path in paths if path.is_file()]
    if len(paths)<10: raise PreparationError('core_dependency_sources_unavailable')
    dependencies={str(path.relative_to(toolchain)).replace('\\','/'):sha(policy.source(path)) for path in paths}
    return {'toolchain_root':str(toolchain),'project_root':str(project),'toolchain':pin,
        'lean_toolchain_hash':sha(project/'lean-toolchain'),'lake_manifest_hash':sha(project/'lake-manifest.json'),
        'lake_config_hash':sha(project/'lakefile.toml'),
        'toolchain_binary_hashes':{path.name:sha(policy.source(path)) for path in sorted((toolchain/'bin').iterdir())
            if path.is_file() and (path.name in {'lean.exe','lake.exe'} or path.suffix.lower()=='.dll')},
        'dependency_source_hashes':dependencies}


def initialize_environment(toolchain,project,version):
    """Only creates an empty local test environment using an already installed direct Lake binary."""
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',version): raise PreparationError('version_invalid')
    toolchain=Path(toolchain).absolute(); project=Path(project).absolute(); project.mkdir(parents=True,exist_ok=False)
    for name,text in [('lakefile.toml',LAKEFILE),('lean-toolchain','leanprover/lean4:v'+version+'\n')]:
        with (project/name).open('x',encoding='utf-8',newline='\n') as stream: stream.write(text)
    result=run_bounded(toolchain/'bin'/'lake.exe',['--keep-toolchain','--no-cache','update'],cwd=project,log_path=project/'lake-update.log')
    if result['error'] or result['exit_code']!=0: raise PreparationError('local_lake_environment_initialization_failed')
    versions={}
    for name in ('lean','lake'):
        result=run_bounded(toolchain/'bin'/(name+'.exe'),['--version'],cwd=project,log_path=project/(name+'-version.log'))
        if result['error'] or result['exit_code']!=0: raise PreparationError('toolchain_version_probe_failed')
        versions[name+'_version']=result['output'].strip()
    if 'Lean (version '+version not in versions['lean_version'] and 'Lean version '+version not in versions['lean_version']:
        raise PreparationError('lean_version_does_not_match_pin')
    match=re.search(r'commit ([0-9a-f]{40})',versions['lean_version'])
    if not match: raise PreparationError('lean_build_commit_unavailable')
    state=environment_state(toolchain,project); state.update(versions,dependency_commits={'lean4':match.group(1)},schema_version=1)
    state['environment_fingerprint']=v.canonical_hash(state)
    write_json_new(project/'environment.json',state); return state


class LeanEnvironment:
    def __init__(self,configuration):
        self.path=Path(configuration).absolute(); self.expected=read(self.path)

    def validate(self):
        e=self.expected
        if e['environment_fingerprint']!=v.canonical_hash({k:x for k,x in e.items() if k!='environment_fingerprint'}):
            raise PreparationError('environment_configuration_hash_invalid','stale')
        state=environment_state(e['toolchain_root'],e['project_root'])
        if any(state[key]!=e[key] for key in state): raise PreparationError('toolchain_or_dependency_changed','stale')
        match=re.search(r'commit ([0-9a-f]{40})',e['lean_version'])
        if not match or e['dependency_commits']!={'lean4':match.group(1)}: raise PreparationError('dependency_commit_mismatch','stale')
        # Versions come from the binaries on every verification, not merely configuration strings.
        return e
