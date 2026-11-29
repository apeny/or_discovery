"""Read-only health observations, independent of research and proof outcomes."""
import importlib
import importlib.util
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import sys

from .models import safe_path,canonical_hash


def check_health(*,ledger_path=None,filesystem_root='.',registry_path=None,project_id=None,conjecture_id=None,
                 version=1,search_run=None,lean_environment=None,handoff_root=None):
    checks={}
    def item(name,status,**data):checks[name]={'status':status,**data}
    item('python','healthy' if sys.version_info>=(3,11) else 'unavailable',version=platform.python_version(),
         interpreter=sys.executable,virtual_environment=sys.prefix!=sys.base_prefix)
    required={name:importlib.util.find_spec(name) is not None for name in ('sqlite3','json','hashlib','argparse','ctypes','dataclasses')}
    optional={name:'available' if importlib.util.find_spec(name) is not None else 'not_installed_optional' for name in ('pypdf','pyarrow')}
    item('dependencies','healthy' if all(required.values()) else 'unavailable',required=required,optional=optional,installed_dependencies=False)
    try:
        directory=safe_path(filesystem_root)
        if not directory.is_dir():raise ValueError('Directory unavailable')
        usage=shutil.disk_usage(directory)
        item('filesystem','healthy' if os.access(directory,os.R_OK) else 'unavailable',path=str(directory),free_bytes=usage.free,
             readable_prediction=os.access(directory,os.R_OK),writable_prediction=os.access(directory,os.W_OK),
             permission_method='os.access is advisory; no write was attempted.',write_probe='not_checked')
    except (ValueError,OSError):item('filesystem','unavailable',error_code='filesystem_read_check_failed',write_probe='not_checked')
    if ledger_path is None or not Path(ledger_path).is_file():item('sqlite','not_checked',reason='Explicit ledger is absent; it was not initialized.')
    else:
        try:
            from .ledger import TaskLedger
            ledger=TaskLedger(ledger_path)
            with ledger._connect() as db:
                valid=db.execute('PRAGMA quick_check').fetchone()[0]=='ok' and not db.execute('PRAGMA foreign_key_check').fetchall()
            item('sqlite','healthy' if valid else 'unavailable',path=str(ledger.path),integrity='ok' if valid else 'failed',
                readable=True,writable_prediction=os.access(ledger.path,os.W_OK),write_transaction='not_checked',schema_version=1)
        except (ValueError,OSError,KeyError,sqlite3.Error):item('sqlite','unavailable',error_code='ledger_integrity_or_schema_invalid')
    modules={'experiment_engine':'or_discovery.experiments.engine','mathematical_discovery':'or_discovery.discovery.detectors',
        'proof_package':'or_discovery.proof_preparation.packages','proof_execution':'or_discovery.proof_execution.service',
        'dossier':'or_discovery.research_dossier.service'}
    for name,module in modules.items():
        try:
            importlib.import_module(module);item(name,'healthy',module=module,scope='Trusted module import only; no research operation executed.')
        except (ImportError,OSError,ValueError):item(name,'unavailable',error_code='trusted_module_unavailable')
    if registry_path is None:item('registry','not_checked',reason='No registry was selected; no global project scan.')
    else:
        try:
            path=safe_path(registry_path)
            if path.is_dir():
                from ..proof_preparation.models import read
                metadata=read(path/'registry.json')
                if metadata.get('kind')!='conjecture_refinement_json_registry':raise ValueError('Registry kind')
                scope='not_checked'
                if project_id is not None and conjecture_id is not None:
                    from ..agent_models import identifier
                    identifier(project_id);identifier(conjecture_id)
                    base=read(path/'projects'/project_id/'conjectures'/conjecture_id/'base.json')
                    if base['project_id']!=project_id or base['payload']['candidate']['payload']['conjecture_id']!=conjecture_id:raise ValueError('Project binding')
                    scope='selected_record_project_binding_checked'
                item('registry','healthy',path=str(path),storage='versioned_json_overlay',project_isolation=scope,
                    semantic_review='not_checked; health does not re-run mathematical research')
            else:
                from ..conjectures.registry import ConjectureRegistry
                from ..conjectures.review_registry import ReviewRegistry
                try:registry=ReviewRegistry(path)
                except ValueError:registry=ConjectureRegistry(path,create=False)
                item('registry','healthy',path=str(registry.path),storage='recognized_sqlite_registry',project_isolation='not_checked_without_selected_record')
        except (ValueError,OSError,KeyError,TypeError,sqlite3.Error):item('registry','unavailable',error_code='selected_registry_unavailable')
    if lean_environment is None:item('lean','not_checked',reason='Optional pinned environment was not selected; no tool installation or invocation.')
    elif not Path(lean_environment).is_file():item('lean','not_checked',reason='Optional environment file absent; no installation attempted.')
    else:
        try:
            from ..proof_preparation.environment import LeanEnvironment
            safe_path(lean_environment);state=LeanEnvironment(lean_environment).validate()
            item('lean','healthy',lean_version=state['lean_version'],lake_version=state['lake_version'],
                environment_fingerprint=state['environment_fingerprint'],
                version_source='pinned_manifest_with_current_binary_and_dependency_hashes',
                binary_version_execution='not_checked; verification service performs the actual version probes',installed_tools=False)
        except (ValueError,OSError,KeyError,TypeError):item('lean','unavailable',error_code='pinned_environment_hash_check_failed')
    if handoff_root is not None:
        try:
            root=safe_path(handoff_root)
            checks['proof_execution']['handoff_root']={'status':'healthy' if root.is_dir() else 'not_checked','path':str(root),
                'scope':'Directory availability only; no job submission or global discovery.'}
        except (ValueError,OSError):checks['proof_execution']['handoff_root']={'status':'unavailable','error_code':'handoff_path_invalid'}
    checks['proof_execution']['native_backends']={'danus':'not_checked_native_execution_disabled','archon':'not_checked_native_execution_disabled'}
    mandatory=('python','dependencies','filesystem','experiment_engine','mathematical_discovery','proof_package','proof_execution','dossier')
    status='unavailable' if any(checks[name]['status']=='unavailable' for name in mandatory) else 'degraded' if any(c['status']=='unavailable' for c in checks.values()) else 'healthy'
    result={'schema_version':1,'record_type':'task_system_health','status':status,'checks':checks,'read_only':True,
        'paid_api_calls':0,'external_agent_executions':0,'task_state_modified':False,'formal_verification':False}
    result['health_fingerprint']=canonical_hash(result);return result
