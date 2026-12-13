"""SQLite-backed service tests with synthetic fixtures only, never operational content.
PostgreSQL locking, views and dialect-specific DDL require separate integration checks.
"""
from contextlib import contextmanager
from datetime import datetime,timezone,timedelta
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, DateTime, TypeDecorator, JSON, select, insert, update, text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend.app.models.schema import TABLES as T
from backend.app.models.learning_runtime import metadata, receipts, segments
from backend.app.services.learning import LearningService, validate_graph, merge_ranges, credit_interval
from backend.app.services import auth as auth
from backend.app.core import auth_crypto as crypto
from backend.app.core.access import Principal
from backend.app.core.config import Settings
from backend.app.core.errors import ServiceError
from backend.app.api import learning_router as router
from backend.app.main import app
from backend.contracts import models as d
from backend.tests.test_task07_auth import AwareSQLite

NAMES=['users','education_grades','education_categories','content_sources','contents','content_versions','content_version_sources','content_grade_mappings','content_category_mappings','content_reviews','content_publications','education_videos','video_validation_logs','learning_progress','learning_history','quizzes','quiz_questions','quiz_choices','quiz_results','quiz_answers','simulation_scenarios','simulation_steps','simulation_choices','simulation_sessions','simulation_answers','simulation_results','idempotency_keys','content_reports']

from scripts.task08_fixture import seed

@pytest.fixture
def db(monkeypatch,tmp_path):
    from backend.app.services import admin_content
    from backend.app.models.admin_runtime import source_evidence
    tmp_path=tmp_path/"learning-fixture"
    monkeypatch.setattr(admin_content,"ROOT",tmp_path)
    settings=Settings(_env_file=None,enable_auth_test=True,enable_learning_test=True,auth_crypto_key='a'*64,jwt_secret_key='b'*64)
    monkeypatch.setattr(crypto,'get_settings',lambda:settings); monkeypatch.setattr(auth,'get_settings',lambda:settings); monkeypatch.setattr(router,'get_settings',lambda:settings)
    # Authorization is exercised by owner-specific predicates. Session validation has its own TASK-07 tests.
    monkeypatch.setattr(auth.AuthService,'locked_actor',lambda self,s,p: None)
    ts=[T[n] for n in NAMES]+[source_evidence]; old=[]; old_defaults=[]; old_indexes=[]
    for t in ts:
        for c in t.c:
            if isinstance(c.type,DateTime): old.append((c,c.type)); c.type=AwareSQLite()
            elif isinstance(c.type,JSONB):
                old.append((c,c.type)); c.type=JSON()
                if c.server_default is not None: old_defaults.append((c,c.server_default)); c.server_default=None
        for idx in t.indexes:
            where=idx.dialect_options['postgresql'].get('where')
            if where is not None: old_indexes.append(idx); idx.dialect_options['sqlite']['where']=where
    engine=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False},execution_options={'schema_translate_map':{'skylibrary':None}})
    @event.listens_for(engine,'connect')
    def setup(conn,rec):
        conn.create_function('now',0,lambda:datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f'))
        conn.create_function('gen_random_uuid',0,lambda:uuid4().hex)
        conn.create_function('octet_length',1,len)
        conn.execute('PRAGMA foreign_keys=ON')
    try:
        ts[0].metadata.create_all(engine,tables=ts[:-1]); source_evidence.create(engine); metadata.create_all(engine)
        # Execute the actual designed view definition (SQLite timestamp function adapted).
        sql=__import__('pathlib').Path('database/design/schema_draft.sql').read_text(); view=sql.split('CREATE VIEW published_content AS',1)[1].split(';',1)[0]
        with engine.begin() as conn: conn.exec_driver_sql('CREATE VIEW published_content AS'+view)
        fac=sessionmaker(engine,expire_on_commit=False)
        with fac.begin() as s: f=seed(s,tmp_path)
        yield fac,f
    finally:
        engine.dispose()
        for c,typ in old: c.type=typ
        for c,default in old_defaults: c.server_default=default
        for idx in old_indexes: idx.dialect_options['sqlite']['where']=None

def actor(f,i=0): return Principal(f['users'][i],frozenset({'USER'}),True)
def run(db,name,*args):
    fac,_=db
    with fac.begin() as s: return getattr(LearningService(s),name)(*args)
def rejected(fn,status,code=None):
    with pytest.raises(ServiceError) as e: fn()
    assert e.value.status==status
    if code: assert e.value.code==code

def test_catalog_and_pagination(db):
    _,f=db; q=d.CatalogQuery(grade_code='H',category_id=f['roots'][0],limit=1)
    first=run(db,'catalog','video',q); assert len(first['items'])==1 and first['next_cursor']
    nextpage=run(db,'catalog','video',q.model_copy(update={'cursor':first['next_cursor']})); assert len(nextpage['items'])==1 and nextpage['next_cursor'] is None
    assert {first['items'][0].version_id,nextpage['items'][0].version_id}=={f['v'][1],f['ext'][1]}
    rejected(lambda:run(db,'catalog','video',q.model_copy(update={'cursor':first['next_cursor']+'a'})),422)
    rejected(lambda:run(db,'detail','video',f['draft'][0]),404)
    cats=run(db,'categories',d.CategoryQuery(grade_code='H',parent_id=f['roots'][0])); assert cats['items'][0].depth==2
    quiz=run(db,'detail','quiz',f['q'][0]); assert 'is_correct' not in quiz.model_dump_json() and 'explanation' not in quiz.model_dump_json()

def test_progress_revision_and_owner(db,monkeypatch):
    fac,f=db; p=actor(f); vid=f['v'][1]; t=crypto.now(); monkeypatch.setattr(crypto,'now',lambda:t)
    b=d.ProgressIn(video_version_id=vid,position_seconds=0.,watched_delta_seconds=0.,revision=0,event_type='heartbeat'); k='progress-first-key-1'
    first=run(db,'progress',p,b,k); assert first.revision==1 and first.verified_watch_seconds==0
    assert run(db,'progress',p,b,k)==first
    rejected(lambda:run(db,'progress',p,b.model_copy(update={'position_seconds':1.}),k),409,'IDEMPOTENCY_CONFLICT')
    t+=timedelta(seconds=10)
    end=b.model_copy(update={'position_seconds':10.,'watched_delta_seconds':10.,'revision':1,'event_type':'end'}); result=run(db,'progress',p,end,'progress-second-key'); assert result.status=='completed' and result.verified_watch_seconds==10
    rejected(lambda:run(db,'progress',p,end,'different-stale-key'),409,'REVISION_CONFLICT')
    assert len(run(db,'progress_list',p,d.PageQuery())['items'])==1
    assert len(run(db,'progress_list',actor(f,1),d.PageQuery())['items'])==0
    assert [x.event_type for x in run(db,'progress_list',p,d.PageQuery(),True)['items']]==['complete','start']
    external=b.model_copy(update={'video_version_id':f['ext'][1],'event_type':'end','position_seconds':10.}); r=run(db,'progress',p,external,'external-video-key'); assert r.status=='untrackable' and r.progress_percent is None

def test_quiz_grading_and_revocation(db):
    fac,f=db;p=actor(f); start=d.QuizStartIn(quiz_version_id=f['q'][1]); attempt=run(db,'quiz_start',p,start,'quiz-start-key-123'); assert run(db,'quiz_start',p,start,'quiz-start-key-123')==attempt
    b=d.QuizSubmitIn(result_id=attempt.result_id,revision=0,answers=[d.QuizAnswerIn(question_id=f['question'],choice_id=f['wrong'])])
    rejected(lambda:run(db,'quiz_submit',actor(f,1),b,'quiz-owner-denied-1'),404)
    rejected(lambda:run(db,'quiz_submit',p,b.model_copy(update={'answers':[d.QuizAnswerIn(question_id=f['question'],choice_id=uuid4())]}),'quiz-invalid-choice'),422)
    r=run(db,'quiz_submit',p,b,'quiz-submit-key-1'); assert r.score==0 and r.max_score==3 and r.feedback[0].correct_choice_id==f['good']; assert run(db,'quiz_submit',p,b,'quiz-submit-key-1')==r
    assert len(run(db,'wrong_answers',p,d.PageQuery())['items'])==1
    assert not run(db,'quiz_history',actor(f,1),d.PageQuery())['items']
    with fac.begin() as s:s.execute(update(T['content_publications']).where(T['content_publications'].c.id==f['q'][2]).values(revoked_at=crypto.now()))
    rejected(lambda:run(db,'quiz_submit',p,b,'quiz-submit-key-1'),404)
    assert not run(db,'wrong_answers',p,d.PageQuery())['items']; assert run(db,'quiz_history',p,d.PageQuery())['items'][0].feedback==[]

def test_simulation_branching_and_score(db):
    _,f=db;p=actor(f); b=d.SimulationStartIn(scenario_version_id=f['sim'][1]); session=run(db,'simulation_start',p,b,'simulation-start-1'); assert session.step.id==f['a']
    rejected(lambda:run(db,'simulation_session',actor(f,1),session.id),404)
    done=d.SimulationCompleteIn(session_id=session.id,revision=0); rejected(lambda:run(db,'simulation_complete',p,done,'simulation-early-1'),409)
    response=d.SimulationAnswerIn(session_id=session.id,step_id=f['a'],revision=0,message='unknown answer'); unclear=run(db,'simulation_answer',p,response,'simulation-unknown'); assert unclear.revision==0 and unclear.step.id==f['a']
    response=response.model_copy(update={'message':'fixture choice'}); r=run(db,'simulation_answer',p,response,'simulation-answer-1'); assert r.step.id==f['b'] and r.revision==1 and r.feedback=='fixture feedback'
    assert run(db,'simulation_session',p,session.id).step.is_terminal
    done=done.model_copy(update={'revision':1}); result=run(db,'simulation_complete',p,done,'simulation-complete'); assert result.score==result.max_score==5
    assert run(db,'simulation_complete',p,done,'simulation-complete')==result
    assert len(run(db,'simulation_history',p,d.PageQuery())['items'])==1 and not run(db,'simulation_history',actor(f,1),d.PageQuery())['items']

def test_latest_review_and_video_validation(db):
    fac,f=db
    with fac.begin() as s:
        s.execute(insert(T['video_validation_logs']).values(id=uuid4(),video_version_id=f['v'][1],result='fail',checks={},created_at=crypto.now()))
        s.execute(insert(T['content_reviews']).values(id=uuid4(),version_id=f['q'][1],decision='rejected',review_note='fixture',reviewed_hash=b'x'*32,created_at=crypto.now()))
    rejected(lambda:run(db,'detail','video',f['v'][0]),404)
    rejected(lambda:run(db,'detail','quiz',f['q'][0]),404)

def test_rules():
    assert merge_ranges([(0,5),(7,9)],(4,8))==[(0,9)]
    assert credit_interval(0,100,10,10,'heartbeat') is None
    assert credit_interval(0,10,10,10,'seek') is None
    assert credit_interval(0,10,10,10,'heartbeat')==(0,10)
    a=uuid4(); n={'id':a,'is_entry':True,'is_terminal':False,'prompt':'fixture'}; c={'id':uuid4(),'step_id':a,'next_step_id':a,'points':1,'label':'fixture','feedback':'fixture'}
    rejected(lambda:validate_graph([n],[c]),409)

def test_http_learning_contract(db,monkeypatch):
    from backend.app.core import db as db_module
    from backend.app.core.access import require_active
    from backend.contracts.routes import ROUTES
    fac,f=db
    monkeypatch.setattr(db_module,'session_factory',lambda:fac)
    contracts={r.operation_id:r for r in ROUTES}
    registered=[r for r in app.routes if getattr(r,'operation_id',None)]
    assert len(registered)==135
    for r in registered:
        c=contracts[r.operation_id]; assert r.path=='/api/v1'+c.path and r.methods=={c.method} and (r.status_code or 200)==c.status
    with TestClient(app) as client:
        res=client.get('/api/v1/education/videos',params={'grade_code':'H','limit':1}); assert res.status_code==200,res.text
        assert len(res.json()['data']['items'])==1
        assert client.get('/api/v1/education/videos',params={'grade_code':'invalid'}).status_code==422
        assert client.get('/api/v1/education/videos',params={'unknown':'x'}).status_code==422
        assert client.get('/api/v1/education/progress').status_code==401
        app.dependency_overrides[require_active]=lambda:actor(f)
        try:
            res=client.post('/api/v1/quizzes/start',json={'quiz_version_id':str(f['q'][1])}); assert res.status_code==422,res.text
            res=client.post('/api/v1/quizzes/start',json={'quiz_version_id':str(f['q'][1])},headers={'Idempotency-Key':'http-quiz-start-001'}); assert res.status_code==201,res.text
            res=client.post('/api/v1/quizzes/submit',json={'result_id':res.json()['data']['result_id'],'revision':0,'answers':[{'question_id':str(f['question']),'choice_id':str(f['good'])}]},headers={'Idempotency-Key':'http-quiz-submit-001'}); assert res.status_code==200,res.text
            assert res.json()['data']['score']==3 and res.headers['Cache-Control']=='no-store'
        finally: app.dependency_overrides.pop(require_active,None)

def test_expiry_source_and_receipts(db):
    fac,f=db; p=actor(f); start=d.SimulationStartIn(scenario_version_id=f['sim'][1]); r=run(db,'simulation_start',p,start,'session-revoked-001')
    with fac.begin() as s:
        s.execute(update(T['content_sources']).where(T['content_sources'].c.id==f['source']).values(source_status='revoked'))
    assert run(db,'catalog','video',d.CatalogQuery())['items']==[]
    rejected(lambda:run(db,'simulation_session',p,r.id),404)
    rejected(lambda:run(db,'simulation_start',p,start,'session-revoked-001'),404)
    with fac.begin() as s:
        raw=s.execute(select(receipts.c.ciphertext)).scalar_one(); assert b'fixture start' not in raw


def test_task15_minimal_report(db,monkeypatch):
    from backend.app.api import app_router as mobile
    fac,f=db
    monkeypatch.setattr(mobile,'transaction',fac.begin)
    monkeypatch.setattr(mobile,'gate',lambda:None)
    calls=[]
    monkeypatch.setattr(mobile,'rate',lambda *args:calls.append(args))
    with TestClient(app) as client:
        payload={'version_id':str(f['v'][1]),'reason_code':'broken_link'}
        r=client.post('/api/v1/content/reports',json=payload)
        assert r.status_code==201,r.text
        assert client.post('/api/v1/content/reports',json={**payload,'note':'fixture'}).status_code==422
        assert client.post('/api/v1/content/reports',json={**payload,'version_id':str(f['draft'][1])}).status_code==404
        with fac.begin() as s:
            rows=s.execute(select(T['content_reports'])).mappings().all()
            assert len(rows)==1 and rows[0]['user_id'] is None and rows[0]['redacted_note'] is None
            s.execute(update(T['content_publications']).where(T['content_publications'].c.id==f['v'][2]).values(revoked_at=crypto.now()))
        assert client.post('/api/v1/content/reports',json=payload).status_code==404
        assert len(calls)==4
