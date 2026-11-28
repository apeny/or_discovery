"""Minimal independent, append-only Phase 2 SQLite registry (schema v1)."""
from contextlib import contextmanager, closing
import copy
import hashlib
from pathlib import Path
import sqlite3
from uuid import uuid4

from ..agent_models import now
from ..optimization.base import canonical
from .paths import _path, _no_links
from . import validation as v
from .contracts import EvidenceBundle
from .patterns import PatternCandidate
from .generation_models import (GenerationRun, ConjectureCandidate, MathematicalAssumption,
                                record_ref, validate_record_ref, candidate_hash, secret_present)

APPLICATION_ID=0x4f524347
SCHEMA='''
CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL, script_sha256 TEXT NOT NULL);
CREATE TABLE records(project_id TEXT NOT NULL, record_id TEXT NOT NULL, record_type TEXT NOT NULL,
 content_sha256 TEXT NOT NULL, json_text TEXT NOT NULL, PRIMARY KEY(project_id,record_id),
 UNIQUE(project_id,record_id,content_sha256,record_type));
CREATE TABLE record_links(project_id TEXT NOT NULL, source_id TEXT NOT NULL, target_id TEXT NOT NULL,
 target_hash TEXT NOT NULL, target_type TEXT NOT NULL, PRIMARY KEY(project_id,source_id,target_id),
 FOREIGN KEY(project_id,source_id) REFERENCES records(project_id,record_id),
 FOREIGN KEY(project_id,target_id,target_hash,target_type) REFERENCES records(project_id,record_id,content_sha256,record_type));
CREATE TABLE run_requests(project_id TEXT NOT NULL, run_id TEXT NOT NULL, record_id TEXT NOT NULL,
 PRIMARY KEY(project_id,run_id), FOREIGN KEY(project_id,record_id) REFERENCES records(project_id,record_id));
CREATE TABLE run_outcomes(project_id TEXT NOT NULL, run_id TEXT NOT NULL, record_id TEXT NOT NULL,
 PRIMARY KEY(project_id,run_id), FOREIGN KEY(project_id,run_id) REFERENCES run_requests(project_id,run_id),
 FOREIGN KEY(project_id,record_id) REFERENCES records(project_id,record_id));
CREATE TABLE candidates(project_id TEXT NOT NULL, conjecture_id TEXT NOT NULL, version INTEGER NOT NULL CHECK(version=1),
 run_id TEXT NOT NULL, record_id TEXT NOT NULL, content_hash TEXT NOT NULL, PRIMARY KEY(project_id,conjecture_id,version),
 FOREIGN KEY(project_id,run_id) REFERENCES run_requests(project_id,run_id),
 FOREIGN KEY(project_id,record_id) REFERENCES records(project_id,record_id));
CREATE TABLE events(project_id TEXT NOT NULL, conjecture_id TEXT NOT NULL, version INTEGER NOT NULL,
 sequence INTEGER NOT NULL CHECK(sequence BETWEEN 1 AND 3), record_id TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('draft','generated','schema_validated')),
 idempotency_key TEXT NOT NULL, PRIMARY KEY(project_id,conjecture_id,sequence),
 UNIQUE(project_id,idempotency_key), FOREIGN KEY(project_id,conjecture_id,version) REFERENCES candidates(project_id,conjecture_id,version),
 FOREIGN KEY(project_id,record_id) REFERENCES records(project_id,record_id));
'''
TABLES=('schema_migrations','records','record_links','run_requests','run_outcomes','candidates','events')
TRIGGERS='\n'.join(f"CREATE TRIGGER immutable_{t}_{action.lower()} BEFORE {action} ON {t} BEGIN SELECT RAISE(ABORT,'immutable Phase 2 record'); END;"
                   for t in TABLES for action in ('UPDATE','DELETE'))


def _record_refs(value):
    if isinstance(value,dict):
        if set(value)=={'record_type','record_id','content_sha256'}:
            validate_record_ref(value); yield value
        else:
            for child in value.values(): yield from _record_refs(child)
    elif isinstance(value,list):
        for child in value: yield from _record_refs(child)


def validate_event(record):
    v.validate_envelope(record,record_type='conjecture_state_transition')
    p=v._obj(record['payload'],{'event_id','conjecture_id','version','candidate_content_hash','sequence','previous_event_sha256',
        'from','to','actor','reason','guard_record_refs','idempotency_key','expected_previous_sequence'},'StateTransition')
    v._literal(p['event_id'],record['record_id'],'event id'); v._uuid(p['conjecture_id'],'conjecture id')
    v._literal(p['version'],1,'version'); v._sha(p['candidate_content_hash'],'candidate content hash')
    v._integer(p['sequence'],'sequence',1,3); v._integer(p['expected_previous_sequence'],'expected previous sequence',0,2)
    if p['expected_previous_sequence']!=p['sequence']-1: raise ValueError('Stale expected sequence.')
    states=['draft','generated','schema_validated']
    if p['to']!=states[p['sequence']-1] or p['from']!=(None if p['sequence']==1 else states[p['sequence']-2]):
        raise ValueError('Illegal Phase 2 state transition.')
    if p['sequence']==1: v._literal(p['previous_event_sha256'],None,'previous event')
    else: v._sha(p['previous_event_sha256'],'previous event')
    v._obj(p['actor'],{'kind','identifier'},'actor'); v._literal(p['actor']['kind'],'system','actor kind'); v._text(p['actor']['identifier'],'actor id')
    for key in ('reason','idempotency_key'): v._text(p[key],key)
    for ref in v._array(p['guard_record_refs'],'guards',maximum=100): validate_record_ref(ref)
    return record


def validate_record(record):
    kind=record.get('record_type')
    validators={'evidence_bundle':EvidenceBundle.from_dict,'pattern_candidate':PatternCandidate.from_dict,
        'conjecture_generation_run':GenerationRun.from_dict,'conjecture_candidate':ConjectureCandidate.from_dict,
        'mathematical_assumption':MathematicalAssumption.from_dict,'conjecture_state_transition':validate_event}
    if kind not in validators: raise ValueError('Unsupported registry record kind.')
    validators[kind](record)
    if secret_present(record): raise ValueError('Credential-like data cannot enter the registry.')


class ConjectureRegistry:
    def __init__(self,path,*,create=True):
        self.path=_path(path)
        _no_links(self.path)
        if not self.path.exists():
            if not create: raise FileNotFoundError('Phase 2 registry does not exist.')
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with self.path.open('xb'): pass
            with closing(sqlite3.connect(self.path)) as db:
                db.executescript('BEGIN IMMEDIATE;\n'+SCHEMA+TRIGGERS+f'\nPRAGMA application_id={APPLICATION_ID};\nPRAGMA user_version=1;\nCOMMIT;')
                db.execute('INSERT INTO schema_migrations VALUES(1,?,?)',(now(),hashlib.sha256((SCHEMA+TRIGGERS).encode()).hexdigest()))
                db.commit()
        # An existing unrelated database is opened read-only for identification.
        with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True)) as db:
            if db.execute('PRAGMA application_id').fetchone()[0]!=APPLICATION_ID or db.execute('PRAGMA user_version').fetchone()[0]!=1:
                raise ValueError('Not a supported Phase 2 registry; no migration was performed.')
            if {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}!=set(TABLES):
                raise ValueError('Registry schema does not match Phase 2.')
            row=db.execute('SELECT script_sha256 FROM schema_migrations WHERE version=1').fetchone()
            if not row or row[0]!=hashlib.sha256((SCHEMA+TRIGGERS).encode()).hexdigest(): raise ValueError('Unknown registry migration hash.')

    @contextmanager
    def _connection(self,write=False):
        _no_links(self.path)
        db=sqlite3.connect(self.path,timeout=10); db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            if write: db.execute('BEGIN IMMEDIATE')
            yield db
            if write: db.commit()
        except BaseException:
            if write: db.rollback()
            raise
        finally: db.close()

    @staticmethod
    def _put(db,record):
        validate_record(record)
        project,rid=record['project_id'],record['record_id']
        existing=db.execute('SELECT json_text FROM records WHERE project_id=? AND record_id=?',(project,rid)).fetchone()
        if existing:
            if v.strict_json_loads(existing[0])!=record: raise ValueError('Immutable record ID collision.')
            return
        db.execute('INSERT INTO records VALUES(?,?,?,?,?)',(project,rid,record['record_type'],record['content_sha256'],canonical(record)))
        for ref in _record_refs(record['payload']):
            db.execute('INSERT INTO record_links VALUES(?,?,?,?,?)',(project,rid,ref['record_id'],ref['content_sha256'],ref['record_type']))

    def put_inputs(self,records):
        with self._connection(True) as db:
            for record in records: self._put(db,record)

    def get_record(self,project_id,ref):
        v._uuid(project_id,'project id'); validate_record_ref(ref)
        with self._connection() as db:
            row=db.execute('SELECT json_text FROM records WHERE project_id=? AND record_id=? AND record_type=? AND content_sha256=?',
                (project_id,ref['record_id'],ref['record_type'],ref['content_sha256'])).fetchone()
        if not row: raise ValueError('Record not found in this project/hash scope.')
        record=v.strict_json_loads(row[0]); validate_record(record); return record

    def start_run(self,record):
        GenerationRun.from_dict(record); p=record['payload']
        if p['run_event_seq']!=1: raise ValueError('First event must have sequence 1.')
        with self._connection(True) as db:
            self._put(db,record)
            db.execute('INSERT INTO run_requests VALUES(?,?,?)',(record['project_id'],p['generation_run_id'],record['record_id']))
            if p['status']=='budget_failed': db.execute('INSERT INTO run_outcomes VALUES(?,?,?)',(record['project_id'],p['generation_run_id'],record['record_id']))

    def finish_run(self,outcome,candidates=(),assumptions=()):
        GenerationRun.from_dict(outcome); p=outcome['payload']; project=outcome['project_id']; run_id=p['generation_run_id']
        with self._connection(True) as db:
            row=db.execute('SELECT r.json_text FROM records r JOIN run_requests q ON r.project_id=q.project_id AND r.record_id=q.record_id WHERE q.project_id=? AND q.run_id=?',(project,run_id)).fetchone()
            if not row: raise ValueError('No matching started run.')
            start=v.strict_json_loads(row[0])
            if p['previous_run_event_ref']!=record_ref(start) or p['run_event_seq']!=2: raise ValueError('Outcome does not bind its start event.')
            changing={'run_event_seq','previous_run_event_ref','model_returned','output_artifact','output_summary','usage','status','completed_at','error','candidate_versions'}
            if any(p[k]!=start['payload'][k] for k in set(p)-changing): raise ValueError('Outcome changed immutable request data.')
            if (p['status']=='completed')!=bool(candidates): raise ValueError('Outcome/candidate success mismatch.')
            versions=[{'conjecture_id':c['payload']['conjecture_id'],'version':1,'candidate_content_hash':c['payload']['candidate_content_hash']} for c in candidates]
            if p['candidate_versions']!=versions: raise ValueError('Outcome candidate versions mismatch.')
            for assumption in assumptions:
                if assumption['project_id']!=project: raise ValueError('Cross-project assumption.')
                self._put(db,assumption)
            self._put(db,outcome)
            db.execute('INSERT INTO run_outcomes VALUES(?,?,?)',(project,run_id,outcome['record_id']))
            for candidate in candidates:
                ConjectureCandidate.from_dict(candidate); cp=candidate['payload']
                if candidate['project_id']!=project or cp['generation_run_id']!=run_id: raise ValueError('Cross-project/run candidate.')
                target=cp['status']; base=copy.deepcopy(cp); base['status']='draft'; base['as_of_event_seq']=1
                body=v.make_record('conjecture_candidate',project,base)
                self._put(db,body)
                db.execute('INSERT INTO candidates VALUES(?,?,?,?,?,?)',(project,cp['conjecture_id'],1,run_id,body['record_id'],cp['candidate_content_hash']))
                previous=None; prior=None
                for seq,state in enumerate(('draft','generated','schema_validated'),1):
                    event_id=str(uuid4())
                    event=v.make_record('conjecture_state_transition',project,{'event_id':event_id,'conjecture_id':cp['conjecture_id'],
                        'version':1,'candidate_content_hash':cp['candidate_content_hash'],'sequence':seq,'previous_event_sha256':previous,
                        'from':prior,'to':state,'actor':{'kind':'system','identifier':'phase-2-workflow-v1'},
                        'reason':'Complete unproved proposal; deterministic Phase 2 type/source/assumption gate only.',
                        'guard_record_refs':[record_ref(outcome)],'idempotency_key':cp['conjecture_id']+':1:'+state,'expected_previous_sequence':seq-1},event_id)
                    self._put(db,event)
                    db.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(project,cp['conjecture_id'],1,seq,event_id,state,event['payload']['idempotency_key']))
                    previous=event['content_sha256']; prior=state
                    if state==target: break
        return [self.get_candidate(project,c['payload']['conjecture_id']) for c in candidates]

    def events(self,project_id,conjecture_id):
        v._uuid(project_id,'project id'); v._uuid(conjecture_id,'conjecture id')
        with self._connection() as db:
            rows=db.execute('SELECT r.json_text FROM events e JOIN records r ON r.project_id=e.project_id AND r.record_id=e.record_id WHERE e.project_id=? AND e.conjecture_id=? ORDER BY e.sequence',(project_id,conjecture_id)).fetchall()
        result=[v.strict_json_loads(r[0]) for r in rows]; previous=None
        for i,event in enumerate(result,1):
            validate_event(event)
            if event['payload']['sequence']!=i or event['payload']['previous_event_sha256']!=previous: raise ValueError('State event chain is inconsistent.')
            previous=event['content_sha256']
        return result

    def get_candidate(self,project_id,conjecture_id,version=1):
        v._uuid(project_id,'project id'); v._uuid(conjecture_id,'conjecture id'); v._literal(version,1,'version')
        with self._connection() as db:
            row=db.execute('SELECT r.json_text,c.content_hash FROM candidates c JOIN records r ON r.project_id=c.project_id AND r.record_id=c.record_id WHERE c.project_id=? AND c.conjecture_id=? AND c.version=?',(project_id,conjecture_id,version)).fetchone()
        if not row: raise ValueError('Candidate not found in this project.')
        base=v.strict_json_loads(row['json_text']); ConjectureCandidate.from_dict(base)
        events=self.events(project_id,conjecture_id)
        if not events or any(e['payload']['candidate_content_hash']!=row['content_hash'] for e in events): raise ValueError('Candidate event scope differs.')
        p=base['payload']; p['status']=events[-1]['payload']['to']; p['as_of_event_seq']=events[-1]['payload']['sequence']
        result=v.make_record('conjecture_candidate',project_id,p); ConjectureCandidate.from_dict(result)
        run=self.get_run(project_id,p['generation_run_id'])
        if run['status']!='completed': raise ValueError('Candidate has no completed generation outcome.')
        return result

    def get_run(self,project_id,run_id):
        v._uuid(project_id,'project id'); v._uuid(run_id,'run id')
        with self._connection() as db:
            first=db.execute('SELECT r.json_text FROM run_requests q JOIN records r ON r.project_id=q.project_id AND r.record_id=q.record_id WHERE q.project_id=? AND q.run_id=?',(project_id,run_id)).fetchone()
            last=db.execute('SELECT r.json_text FROM run_outcomes q JOIN records r ON r.project_id=q.project_id AND r.record_id=q.record_id WHERE q.project_id=? AND q.run_id=?',(project_id,run_id)).fetchone()
        if not first: raise ValueError('Run not found in this project.')
        records=[v.strict_json_loads(first[0])]
        if last and last[0]!=first[0]: records.append(v.strict_json_loads(last[0]))
        for record in records: GenerationRun.from_dict(record)
        return {'generation_run_id':run_id,'status':records[-1]['payload']['status'] if last else 'interrupted','records':records}

    def list_runs(self,project_id,*,limit=100):
        v._uuid(project_id,'project id'); v._integer(limit,'limit',1,100)
        with self._connection() as db:
            ids=[r[0] for r in db.execute('SELECT run_id FROM run_requests WHERE project_id=? ORDER BY rowid DESC LIMIT ?',(project_id,limit))]
        return [self.get_run(project_id,rid) for rid in ids]

