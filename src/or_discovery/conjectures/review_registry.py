"""Append-only Phase 3 extension in a NEW copy of a Phase 2 registry."""
from contextlib import closing
import copy
import hashlib
import sqlite3
from uuid import uuid4

from ..agent_models import now
from ..optimization.base import canonical
from . import validation as v
from .paths import _path, _no_links
from .registry import (ConjectureRegistry, APPLICATION_ID, TABLES, SCHEMA, TRIGGERS,
                       validate_record as validate_old_record, validate_event as validate_old_event)
from .generation_models import record_ref
from .review_models import (CriticReport, HumanReviewRecord, validate_ref, validate_projection,
                            version_ref, quality_for, ACTIVE)

REVIEW_SCHEMA='''
CREATE TABLE review_critics(project_id TEXT NOT NULL, conjecture_id TEXT NOT NULL, version INTEGER NOT NULL,
 report_id TEXT NOT NULL, quality_json TEXT NOT NULL, based_on_sequence INTEGER NOT NULL,
 PRIMARY KEY(project_id,report_id), FOREIGN KEY(project_id,report_id) REFERENCES records(project_id,record_id),
 FOREIGN KEY(project_id,conjecture_id,version) REFERENCES candidates(project_id,conjecture_id,version));
CREATE TABLE review_decisions(project_id TEXT NOT NULL, conjecture_id TEXT NOT NULL, version INTEGER NOT NULL,
 review_id TEXT NOT NULL, critic_id TEXT NOT NULL, before_sequence INTEGER NOT NULL, after_sequence INTEGER NOT NULL,
 PRIMARY KEY(project_id,review_id), FOREIGN KEY(project_id,review_id) REFERENCES records(project_id,record_id),
 FOREIGN KEY(project_id,critic_id) REFERENCES review_critics(project_id,report_id),
 FOREIGN KEY(project_id,conjecture_id,version) REFERENCES candidates(project_id,conjecture_id,version));
CREATE TABLE review_events(project_id TEXT NOT NULL, conjecture_id TEXT NOT NULL, version INTEGER NOT NULL,
 sequence INTEGER NOT NULL CHECK(sequence>=3), record_id TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('critic_reviewed','human_reviewed','rejected')),
 PRIMARY KEY(project_id,conjecture_id,sequence), FOREIGN KEY(project_id,record_id) REFERENCES records(project_id,record_id),
 FOREIGN KEY(project_id,conjecture_id,version) REFERENCES candidates(project_id,conjecture_id,version));
CREATE TABLE review_commands(project_id TEXT NOT NULL, idempotency_key TEXT NOT NULL, request_sha256 TEXT NOT NULL,
 result_record_id TEXT NOT NULL, result_kind TEXT NOT NULL, result_sequence INTEGER NOT NULL,
 PRIMARY KEY(project_id,idempotency_key), FOREIGN KEY(project_id,result_record_id) REFERENCES records(project_id,record_id));
CREATE TABLE review_migration_receipts(receipt_id INTEGER PRIMARY KEY CHECK(receipt_id=1), json_text TEXT NOT NULL);
'''
REVIEW_TABLES=('review_critics','review_decisions','review_events','review_commands','review_migration_receipts')
REVIEW_TRIGGERS='\n'.join(f"CREATE TRIGGER immutable_{t}_{action.lower()} BEFORE {action} ON {t} BEGIN SELECT RAISE(ABORT,'immutable Phase 3 record'); END;"
                        for t in REVIEW_TABLES for action in ('UPDATE','DELETE'))
MIGRATION_HASH=hashlib.sha256((REVIEW_SCHEMA+REVIEW_TRIGGERS).encode()).hexdigest()
EDGES={('schema_validated','critic_reviewed'),('critic_reviewed','human_reviewed')}|{(state,'rejected') for state in ACTIVE}


def _references(value):
    if isinstance(value,dict):
        if set(value)=={'record_type','record_id','content_sha256'}: validate_ref(value); yield value
        else:
            for child in value.values(): yield from _references(child)
    elif isinstance(value,list):
        for child in value: yield from _references(child)


def validate_review_event(record):
    p=record['payload']
    if p['to'] in {'draft','generated','schema_validated'}: return validate_old_event(record)
    v.validate_envelope(record,record_type='conjecture_state_transition')
    v._obj(p,{'event_id','conjecture_id','version','candidate_content_hash','sequence','previous_event_sha256',
        'from','to','actor','reason','guard_record_refs','idempotency_key','expected_previous_sequence'},'StateTransition')
    v._literal(p['event_id'],record['record_id'],'event id'); v._uuid(p['conjecture_id'],'conjecture id'); v._literal(p['version'],1,'version')
    v._sha(p['candidate_content_hash'],'candidate hash'); v._sha(p['previous_event_sha256'],'previous event hash')
    v._integer(p['sequence'],'sequence',3,100000)
    if p['expected_previous_sequence']!=p['sequence']-1 or (p['from'],p['to']) not in EDGES: raise ValueError('Illegal review state transition.')
    v._obj(p['actor'],{'kind','identifier'},'actor'); v._enum(p['actor']['kind'],{'system','human'},'actor kind')
    for key in ('reason','idempotency_key'): v._text(p[key],key)
    v._text(p['actor']['identifier'],'actor identifier')
    for ref in v._array(p['guard_record_refs'],'guard refs',1,100): validate_ref(ref)
    return record


def validate_record(record):
    kind=record['record_type']
    if kind=='conjecture_critic_report': CriticReport.from_dict(record)
    elif kind=='conjecture_human_review': HumanReviewRecord.from_dict(record)
    elif kind=='conjecture_state_transition': validate_review_event(record)
    elif kind=='conjecture_candidate': validate_projection(record)
    else: validate_old_record(record)


class ReviewRegistry(ConjectureRegistry):
    def __init__(self,path):
        self.path=_path(path); _no_links(self.path)
        if not self.path.is_file(): raise FileNotFoundError('Explicitly migrate a Phase 2 registry to a new Phase 3 path.')
        with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True)) as db:
            if db.execute('PRAGMA application_id').fetchone()[0]!=APPLICATION_ID or db.execute('PRAGMA user_version').fetchone()[0]!=2:
                raise ValueError('Not a Phase 3 registry; existing databases are never migrated in place.')
            if {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}!=set(TABLES+REVIEW_TABLES):
                raise ValueError('Unexpected review schema.')
            migrations=dict(db.execute('SELECT version,script_sha256 FROM schema_migrations'))
            if migrations!={1:hashlib.sha256((SCHEMA+TRIGGERS).encode()).hexdigest(),2:MIGRATION_HASH}: raise ValueError('Unknown migration version/hash.')
            receipt=db.execute('SELECT json_text FROM review_migration_receipts WHERE receipt_id=1').fetchone()
            if not receipt or v.strict_json_loads(receipt[0]).get('migration_sha256')!=MIGRATION_HASH:
                raise ValueError('Migration did not complete its source-integrity certification.')

    @classmethod
    def migrate(cls,source_path,target_path):
        source=ConjectureRegistry(source_path,create=False)
        target=_path(target_path); _no_links(target)
        before=v.file_sha256(source.path)
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb'): pass
        with closing(sqlite3.connect(source.path.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            counts={name:dst.execute('SELECT COUNT(*) FROM '+name).fetchone()[0] for name in TABLES}
            dst.executescript('BEGIN IMMEDIATE;\n'+REVIEW_SCHEMA+REVIEW_TRIGGERS+'\nPRAGMA user_version=2;\nCOMMIT;')
            if v.file_sha256(source.path)!=before: raise ValueError('Source registry changed during copy; the copy is not certified.')
            dst.execute('INSERT INTO schema_migrations VALUES(2,?,?)',(now(),MIGRATION_HASH))
            receipt={'schema_version':1,'source_database_path':str(source.path),'source_file_sha256':before,
                'source_schema_version':1,'target_schema_version':2,'migration_sha256':MIGRATION_HASH,
                'copied_table_counts':counts,'created_at':now(),'source_modified':False}
            dst.execute('INSERT INTO review_migration_receipts VALUES(1,?)',(canonical(receipt),)); dst.commit()
            if dst.execute('PRAGMA foreign_key_check').fetchall(): raise ValueError('Migration foreign-key validation failed.')
        if v.file_sha256(source.path)!=before: raise ValueError('Source registry changed during copy; new copy is not certified.')
        return cls(target)

    @staticmethod
    def _put(db,record):
        validate_record(record)
        project,rid=record['project_id'],record['record_id']
        row=db.execute('SELECT json_text FROM records WHERE project_id=? AND record_id=?',(project,rid)).fetchone()
        if row:
            if v.strict_json_loads(row[0])!=record: raise ValueError('Immutable review record ID collision.')
            return
        db.execute('INSERT INTO records VALUES(?,?,?,?,?)',(project,rid,record['record_type'],record['content_sha256'],canonical(record)))
        unique={ref['record_id']:ref for ref in _references(record['payload'])}
        for ref in unique.values():
            db.execute('INSERT INTO record_links VALUES(?,?,?,?,?)',(project,rid,ref['record_id'],ref['content_sha256'],ref['record_type']))

    def get_record(self,project_id,ref):
        v._uuid(project_id,'project id'); validate_ref(ref)
        with self._connection() as db:
            row=db.execute('SELECT json_text FROM records WHERE project_id=? AND record_id=? AND content_sha256=? AND record_type=?',
                (project_id,ref['record_id'],ref['content_sha256'],ref['record_type'])).fetchone()
        if not row: raise ValueError('Review record does not resolve in this exact project/hash scope.')
        record=v.strict_json_loads(row[0]); validate_record(record); return record

    @staticmethod
    def _events(db,project,cid):
        rows=db.execute('''SELECT r.json_text FROM records r JOIN (
            SELECT project_id,conjecture_id,sequence,record_id FROM events
            UNION ALL SELECT project_id,conjecture_id,sequence,record_id FROM review_events
            ) e ON r.project_id=e.project_id AND r.record_id=e.record_id
            WHERE e.project_id=? AND e.conjecture_id=? ORDER BY e.sequence''',(project,cid)).fetchall()
        result=[v.strict_json_loads(r[0]) for r in rows]; previous=None
        for sequence,event in enumerate(result,1):
            validate_review_event(event); p=event['payload']
            if p['sequence']!=sequence or p['previous_event_sha256']!=previous: raise ValueError('Broken review event hash/sequence chain.')
            if sequence>1 and p['from']!=result[sequence-2]['payload']['to']: raise ValueError('Broken state predecessor.')
            previous=event['content_sha256']
        return result

    def events(self,project_id,conjecture_id):
        v._uuid(project_id,'project id'); v._uuid(conjecture_id,'conjecture id')
        with self._connection() as db: return self._events(db,project_id,conjecture_id)

    @classmethod
    def _candidate(cls,db,project,cid,as_of=None):
        row=db.execute('SELECT r.json_text,c.content_hash FROM candidates c JOIN records r ON r.project_id=c.project_id AND r.record_id=c.record_id WHERE c.project_id=? AND c.conjecture_id=? AND c.version=1',(project,cid)).fetchone()
        if not row: raise ValueError('No candidate in this project.')
        original=v.strict_json_loads(row[0]); validate_projection(original)
        events=cls._events(db,project,cid)
        if as_of is not None:
            if not any(e['payload']['sequence']==as_of for e in events): raise ValueError('Unknown historical event sequence.')
            events=[e for e in events if e['payload']['sequence']<=as_of]
        if not events or any(e['payload']['candidate_content_hash']!=row['content_hash'] for e in events): raise ValueError('Candidate version/content differs from its events.')
        p=original['payload']; p['status']=events[-1]['payload']['to']; p['as_of_event_seq']=events[-1]['payload']['sequence']
        result=v.make_record('conjecture_candidate',project,p); validate_projection(result); return result

    def get_candidate(self,project_id,conjecture_id,version=1,*,as_of_event_seq=None):
        v._uuid(project_id,'project id'); v._uuid(conjecture_id,'conjecture id'); v._literal(version,1,'version')
        with self._connection() as db: result=self._candidate(db,project_id,conjecture_id,as_of_event_seq)
        if self.get_run(project_id,result['payload']['generation_run_id'])['status']!='completed': raise ValueError('No completed source run.')
        return result

    @staticmethod
    def _latest(db,project,cid):
        row=db.execute('SELECT r.json_text,c.quality_json FROM review_critics c JOIN records r ON r.project_id=c.project_id AND r.record_id=c.report_id WHERE c.project_id=? AND c.conjecture_id=? ORDER BY c.rowid DESC LIMIT 1',(project,cid)).fetchone()
        if not row: raise ValueError('No persisted Critic report.')
        report=v.strict_json_loads(row[0]); CriticReport.from_dict(report); quality=v.strict_json_loads(row[1])
        if quality!=quality_for(report): raise ValueError('Quality assessment differs from the strict report/rubric.')
        return {'report':report,'quality':quality}

    def latest_critic(self,project_id,conjecture_id):
        v._uuid(project_id,'project id'); v._uuid(conjecture_id,'conjecture id')
        with self._connection() as db: return self._latest(db,project_id,conjecture_id)

    @staticmethod
    def _command(db,project,key,digest):
        row=db.execute('SELECT * FROM review_commands WHERE project_id=? AND idempotency_key=?',(project,key)).fetchone()
        if row and row['request_sha256']!=digest: raise ValueError('Same idempotency key has different command content.')
        return dict(row) if row else None

    def command(self,project,key,digest):
        v._uuid(project,'project id'); v._text(key,'idempotency key'); v._sha(digest,'request digest')
        with self._connection() as db: return self._command(db,project,key,digest)

    @staticmethod
    def _append(db,candidate,target,guards,key,actor):
        p=candidate['payload']; project=candidate['project_id']; cid=p['conjecture_id']
        if (p['status'],target) not in EDGES: raise ValueError('State transition not allowed in Phase 3.')
        previous=ReviewRegistry._events(db,project,cid)[-1]; seq=p['as_of_event_seq']+1; eid=str(uuid4())
        event=v.make_record('conjecture_state_transition',project,{'event_id':eid,'conjecture_id':cid,'version':1,
            'candidate_content_hash':p['candidate_content_hash'],'sequence':seq,'previous_event_sha256':previous['content_sha256'],
            'from':p['status'],'to':target,'actor':actor,'reason':'Phase 3 audit/decision; no theorem, proof or evidence modification.',
            'guard_record_refs':guards,'idempotency_key':key,'expected_previous_sequence':seq-1},eid)
        ReviewRegistry._put(db,event)
        db.execute('INSERT INTO review_events VALUES(?,?,?,?,?,?)',(project,cid,1,seq,eid,target))
        return seq

    def store_critic(self,report,quality,*,expected_sequence,key,command_hash):
        CriticReport.from_dict(report)
        if quality!=quality_for(report): raise ValueError('Untrusted quality assessment.')
        p=report['payload']; project=report['project_id']; cid=p['candidate']['conjecture_id']
        with self._connection(True) as db:
            prior=self._command(db,project,key,command_hash)
            if prior: return prior
            current=self._candidate(db,project,cid); cp=current['payload']
            if cp['as_of_event_seq']!=expected_sequence or version_ref(current)!=p['candidate'] or cp['bundle_ref']!=p['bundle_ref']:
                raise ValueError('Stale Critic target/expected sequence.')
            if cp['status'] not in {'generated','schema_validated','critic_reviewed'}: raise ValueError('This version is already accepted or closed; review it without overwriting approval.')
            self._put(db,report)
            db.execute('INSERT INTO review_critics VALUES(?,?,?,?,?,?)',(project,cid,1,report['record_id'],canonical(quality),expected_sequence))
            seq=expected_sequence
            if cp['status']=='schema_validated': seq=self._append(db,current,'critic_reviewed',[record_ref(report)],key,{'kind':'system','identifier':'conjecture-critic-v1'})
            db.execute('INSERT INTO review_commands VALUES(?,?,?,?,?,?)',(project,key,command_hash,report['record_id'],'critic',seq))
        return {'result_record_id':report['record_id'],'result_kind':'critic','result_sequence':seq}

    def store_review(self,record,*,expected_sequence,key,command_hash):
        HumanReviewRecord.from_dict(record); p=record['payload']; project=record['project_id']; cid=p['candidate']['conjecture_id']
        with self._connection(True) as db:
            prior=self._command(db,project,key,command_hash)
            if prior: return prior
            current=self._candidate(db,project,cid); cp=current['payload']; latest=self._latest(db,project,cid)['report']
            if expected_sequence!=cp['as_of_event_seq'] or p['candidate']!=version_ref(current) or p['bundle_ref']!=cp['bundle_ref'] or p['critic_report_ref']!=record_ref(latest):
                raise ValueError('Stale or mismatched review target/Critic/sequence.')
            if cp['status'] not in ACTIVE: raise ValueError('This version is closed.')
            if p['decision']=='accept' and (cp['status']!='critic_reviewed' or latest['payload']['verdict']!='pass_with_limits' or
                any(c['status'] in {'fail','inconclusive'} for c in latest['payload']['checks'].values()) or
                any(f['severity'] in {'blocking','error'} for f in latest['payload']['findings'])):
                raise ValueError('Unresolved blockers cannot be accepted for testing.')
            if p['requested_state_change'] is not None and p['requested_state_change']['from']!=cp['status']: raise ValueError('Wrong predecessor state.')
            self._put(db,record); seq=expected_sequence
            if p['requested_state_change'] is not None:
                seq=self._append(db,current,p['requested_state_change']['to'],[record_ref(record),record_ref(latest)],key,
                    {'kind':'human','identifier':p['reviewer']['reviewer_id']})
            db.execute('INSERT INTO review_decisions VALUES(?,?,?,?,?,?,?)',(project,cid,1,record['record_id'],latest['record_id'],expected_sequence,seq))
            db.execute('INSERT INTO review_commands VALUES(?,?,?,?,?,?)',(project,key,command_hash,record['record_id'],'human',seq))
        return {'result_record_id':record['record_id'],'result_kind':'human','result_sequence':seq}

    def command_result(self,project,cid,entry):
        with self._connection() as db:
            row=db.execute('SELECT json_text FROM records WHERE project_id=? AND record_id=?',(project,entry['result_record_id'])).fetchone()
        if not row: raise ValueError('Command output record is missing.')
        record=v.strict_json_loads(row[0]); validate_record(record)
        if record['payload']['candidate']['conjecture_id']!=cid: raise ValueError('Idempotency key belongs to another candidate.')
        result={'candidate':self.get_candidate(project,cid,as_of_event_seq=entry['result_sequence'])}
        if entry['result_kind']=='critic':
            result.update(report=record,quality=quality_for(record))
        else: result['review']=record
        return result

