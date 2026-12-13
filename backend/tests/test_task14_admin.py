"""Synthetic isolated SQLite workflows; no official evidence/medical directions or real users."""
import base64,json,hashlib
from datetime import datetime,timezone,timedelta
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,event,DateTime,JSON,Text,CheckConstraint,select,insert,update,func
from sqlalchemy.dialects.postgresql import JSONB,ARRAY,TSVECTOR
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend.app.models.schema import TABLES as T
from backend.app.models.admin_runtime import metadata,source_evidence
from backend.app.models.vector import Vector
from backend.app.core.config import Settings
from backend.app.core.access import Principal
from backend.app.core.errors import ServiceError
from backend.app.services import admin_content as ac,admin_jobs as aj
from backend.app.core import auth_crypto as crypto
from backend.app.repositories.learning import LearningRepository
from backend.contracts import models as d
from backend.tests.test_task07_auth import AwareSQLite
from backend.app.main import app
from backend.app.agent.emergency import draft_protocol_digest,load_protocol
from backend.app.emergency.approval import CHECKS
from scripts import task14_admin as cli

NAMES='users roles user_roles contents content_versions content_sources content_version_sources content_grade_mappings content_category_mappings education_grades education_categories content_reviews content_publications education_videos video_validation_logs quizzes quiz_questions quiz_choices simulation_scenarios simulation_steps simulation_choices card_news daily_card_slots jobs outbox_events audit_logs idempotency_keys offline_bundles offline_bundle_members rag_index_versions rag_index_members rag_chunks rag_documents rag_embeddings embedding_models rag_evaluation_runs emergency_protocol_versions emergency_steps emergency_questions emergency_question_options emergency_branches emergency_prohibitions'.split()
@pytest.fixture
def env(monkeypatch,tmp_path):
    cfg=Settings(_env_file=None,enable_admin_test=True,enable_auth_test=True,auth_crypto_key='a'*64,jwt_secret_key='b'*64)
    for m in (ac,aj,crypto):monkeypatch.setattr(m,'get_settings',lambda:cfg)
    monkeypatch.setattr(ac.AuthService,'locked_actor',lambda self,s,p:None)
    monkeypatch.setattr(ac,'ROOT',tmp_path)
    ts=[T[x] for x in NAMES];old=[];defaults=[];checks=[];idxs=[]
    for t in ts+list(metadata.tables.values()):
        for c in t.c:
            if isinstance(c.type,DateTime):old.append((c,c.type));c.type=AwareSQLite()
            elif isinstance(c.type,(JSONB,ARRAY,Vector)):
                old.append((c,c.type));c.type=JSON()
                if c.server_default is not None:defaults.append((c,c.server_default));c.server_default=None
            elif isinstance(c.type,TSVECTOR):old.append((c,c.type));c.type=Text()
        for con in list(t.constraints):
            if isinstance(con,CheckConstraint) and 'ARRAY[' in str(con.sqltext):t.constraints.remove(con);checks.append((t,con))
        for idx in t.indexes:
            wh=idx.dialect_options['postgresql'].get('where')
            if wh is not None:idxs.append(idx);idx.dialect_options['sqlite']['where']=wh
    engine=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False},execution_options={'schema_translate_map':{'skylibrary':None}})
    @event.listens_for(engine,'connect')
    def conn(db,rec):
        db.create_function('now',0,lambda:datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f'));db.create_function('gen_random_uuid',0,lambda:uuid4().hex);db.create_function('octet_length',1,len);db.execute('PRAGMA foreign_keys=ON')
    try:
        ts[0].metadata.create_all(engine,tables=ts);metadata.create_all(engine)
        from pathlib import Path
        view=Path('database/design/schema_draft.sql').read_text().split('CREATE VIEW published_content AS',1)[1].split(';',1)[0]
        with engine.begin() as c:c.exec_driver_sql('CREATE VIEW published_content AS'+view)
        fac=sessionmaker(engine,expire_on_commit=False)
        actors={}
        with fac.begin() as s:
            for role in ('CONTENT_EDITOR','CONTENT_REVIEWER','ADMIN','SUPER_ADMIN','USER'):ac.put(s,'roles',code=role,description=role)
            for i,(name,rs) in enumerate([('editor',{'CONTENT_EDITOR','CONTENT_REVIEWER'}),('reviewer',{'CONTENT_REVIEWER'}),('admin',{'ADMIN'}),('super',{'SUPER_ADMIN'}),('user',{'USER'})]):
                uid=uuid4();ac.put(s,'users',id=uid,username=f'fixture_{i}',email=f'fixture{i}@example.invalid',display_name='fixture',password_hash='fixture',status='active',email_verified_at=crypto.now());actors[name]=Principal(uid,frozenset(rs),True,True,uuid4(),0)
                for r in rs:ac.put(s,'user_roles',user_id=uid,role_code=r)
            ac.put(s,'education_grades',code='H',label='fixture',sort_order=5)
            cat=uuid4();ac.put(s,'education_categories',id=cat,grade_code='H',depth=1,code='fixture',label='fixture',sort_order=1)
        yield fac,actors,cat,tmp_path,cfg
    finally:
        engine.dispose()
        for c,typ in old:c.type=typ
        for c,default in defaults:c.server_default=default
        for t,con in checks:t.constraints.add(con)
        for idx in idxs:idx.dialect_options['sqlite'].pop('where',None)

def svc(s,e,who):return ac.AdminContent(s,e[1][who],uuid4())
def base(e):return dict(title='합성 시험 자료',sources=[d.SourceInput(agency='fixture',title='fixture',source_url='https://www.schoolsafe24.or.kr/fixture-test-only',published_on=None,license_note='fixture only',locator='fixture:1')],grade_codes=['H'],category_ids=[e[2]])
def video(e):return d.VideoDraft(**base(e),playback_type='external',playback_url='https://example.invalid/synthetic')
def draft(e,kind='video',p=None):
    with e[0].begin() as s:return svc(s,e,'editor').create(kind,p or video(e),'fixture-create-'+str(uuid4()))
def get_sid(s,v):return s.execute(select(T['content_version_sources'].c.source_id).where(T['content_version_sources'].c.version_id==v.version_id)).scalar_one()
def scope_fixture(e,sid,url,sha):
    # Separate synthetic file; not real permission or expert evidence.
    from backend.app.content.task22 import SCOPES
    f=e[3]/'data/raw'/f'{sid}-scope.txt';f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b'synthetic permission fixture only')
    return dict(source_id=str(sid),source_url=url,sha256=sha,evidence='synthetic',reviewed_by=str(e[1]['reviewer'].user_id),prepared_by=str(e[1]['editor'].user_id),evidence_file=str(f),evidence_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),reviewed_on='2020-01-01',expires_on='2099-01-01',scope_permissions={k:'ALLOWED' for k in SCOPES})

def attest_source(e,v):
    f=e[3]/'data/raw/fixture.txt';f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b'synthetic fixture not official content')
    with e[0].begin() as s:
        sid=get_sid(s,v);record=dict(source_id=str(sid),source_url=base(e)['sources'][0].source_url,source_identity='PASS',freshness='PASS',usage_permission='PASS',original_path='fixture.txt',original_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),permission_ref='synthetic',review_ref='synthetic',fetched_at=crypto.now().isoformat(),expires_at=(crypto.now()+timedelta(days=3)).isoformat());record['scope_record']=scope_fixture(e,sid,record['source_url'],record['original_sha256']);ac.verify_source(s,e[1]['reviewer'],uuid4(),sid,record)
    return sid

def seal(e,v):
    with e[0].begin() as s:return svc(s,e,'editor').seal(v.version_id)
def proof(v,sid,emergency=False):
    x=dict(schema='emergency-review-v1' if emergency else 'content-review-v1',review_evidence_ref='synthetic test only',checks={k:'PASS' for k in (CHECKS if emergency else ac.GENERAL_CHECKS)},source_rights={str(sid):dict(evidence_ref='synthetic only',online_display=True,online_guidance=True,offline_distribution=True)})
    x['protocol_sha256' if emergency else 'content_sha256']=v.body_hash
    if emergency:x['expert_credential_ref']='synthetic not actual credential'
    return d.ReviewIn(version_id=v.version_id,reviewed_hash=v.body_hash,decision='approved',review_note=json.dumps(x))
def reviewed(e,v,sid):
    with e[0].begin() as s:
        a=svc(s,e,'reviewer');r=a.review(proof(v,sid,v.kind=='emergency'))
        if v.kind=='video':a.video_validation(d.ValidateVideoIn(version_id=v.version_id,result='pass',source_ok=True,playback_ok=True,mapping_ok=True,license_ok=True,note='synthetic'))
        return r

def published(e,v,r):
    with e[0].begin() as s:return svc(s,e,'admin').publish(d.PublishIn(version_id=v.version_id,review_id=r.id,expires_at=crypto.now()+timedelta(days=1)),'fixture-publish-'+str(uuid4()))

def test_default_route_gates():
    with TestClient(app) as c:
        assert c.get('/api/v1/admin/videos').status_code==403
        assert c.post('/api/v1/admin/emergency/bundles',json={}).status_code==403
        assert c.get('/api/v1/card-news').status_code==403

def test_editor_version_idempotency_and_detail(env):
    e=env;key='test-idempotency-key-001';p=video(e)
    with e[0].begin() as s:
        a=svc(s,e,'editor');v=a.create('video',p,key);assert a.create('video',p,key)==v
        assert a.detail('video',v.content_id)['draft'].title==p.title
        with pytest.raises(ServiceError):a.create('video',p.model_copy(update={'title':'different'}),key)
        w=a.create('video',p.model_copy(update={'expected_version_id':v.version_id,'title':'new title'}),'fixture-update-123456',v.content_id);assert w.version_no==2
        assert a.detail('video',v.content_id)['version']==w
        assert len(a.list(d.AdminQuery(limit=1),'video')['items'])==1

def test_source_seal_independent_review_and_revoke(env):
    e=env;v=draft(e)
    with pytest.raises(ServiceError):seal(e,v)
    sid=attest_source(e,v);v=seal(e,v)
    with e[0].begin() as s:
        with pytest.raises(ServiceError):svc(s,e,'editor').review(proof(v,sid))
        assert not LearningRepository(s).is_approved('video',v.version_id)
    r=reviewed(e,v,sid);p=published(e,v,r)
    with e[0].begin() as s:
        assert LearningRepository(s).is_approved('video',v.version_id)
        a=svc(s,e,'reviewer');a.revoke(d.RevokeIn(publication_id=p.id,reason='synthetic'))
        assert not LearningRepository(s).is_approved('video',v.version_id)
        assert s.execute(select(func.count()).select_from(T['outbox_events'])).scalar_one()>0
        assert s.execute(select(func.count()).select_from(T['audit_logs'])).scalar_one()>0

def test_mutated_original_cannot_seal(env):
    v=draft(env);attest_source(env,v);(env[3]/'data/raw/fixture.txt').write_bytes(b'tampered')
    with pytest.raises(ServiceError):seal(env,v)

def test_no_mfa_or_role_denied(env):
    with env[0].begin() as s:
        with pytest.raises(ServiceError):svc(s,env,'user').create('video',video(env),'fixture-key-123456')
        p=env[1]['editor'];actor=Principal(p.user_id,p.roles,True,False,p.family_id,0)
        with pytest.raises(ServiceError):ac.AdminContent(s,actor,uuid4()).authorize(ac.E)

def test_quiz_and_simulation_roundtrip(env):
    p=d.QuizDraft(**base(env),video_version_id=None,pass_percent=70.,questions=[d.DraftQuestion(question_type='single',prompt='fixture',explanation='fixture',points=1,choices=[d.DraftChoice(label='a',is_correct=True),d.DraftChoice(label='b',is_correct=False)])]);q=draft(env,'quiz',p)
    x=d.SimulationDraft(**base(env),mode='choice',difficulty='basic',steps=[d.DraftSimulationStep(step_code='start',prompt='fixture',is_entry=True,is_terminal=False,choices=[d.DraftSimulationChoice(label='next',feedback='fixture',points=1,next_step_code='end')]),d.DraftSimulationStep(step_code='end',prompt='fixture',is_entry=False,is_terminal=True,choices=[])]);z=draft(env,'simulation',x)
    with env[0].begin() as s:
        a=svc(s,env,'editor');assert len(a.detail('quiz',q.content_id)['draft'].questions)==1;assert len(a.detail('simulation',z.content_id)['draft'].steps)==2

def test_emergency_canonical_seal_and_aliases(env):
    p=d.EmergencyDraft(**base(env),scenario_code='synthetic_fixture',schema_version=1,required_facts=['fixture_fact'],max_questions=1,steps=[d.DraftEmergencyStep(step_code='start',approved_text='synthetic placeholder only',action_ids=['seek_adult'],prohibitions=['synthetic placeholder'],is_entry=True,is_terminal=False,questions=[d.DraftEmergencyQuestion(fact_code='fixture_fact',approved_text='fixture question',priority=0,options=[d.DraftEmergencyOption(answer_code='yes',approved_label='yes',next_step_code='end'),d.DraftEmergencyOption(answer_code='unknown',approved_label='unknown',next_step_code='end')])]),d.DraftEmergencyStep(step_code='end',approved_text='synthetic terminal only',action_ids=['seek_adult'],prohibitions=[],is_entry=False,is_terminal=True,questions=[])])
    v=draft(env,'emergency',p);sid=attest_source(env,v)
    with env[0].begin() as s:cli.aliases(s,env[1]['editor'],uuid4(),v.version_id,['fixture alias'])
    v=seal(env,v)
    with env[0].begin() as s:assert draft_protocol_digest(s,v.version_id).hex()==v.body_hash
    r=reviewed(env,v,sid);pub=published(env,v,r)
    with env[0].begin() as s:
        proto=load_protocol(s,version_id=v.version_id);assert proto.fingerprint==v.body_hash and proto.aliases==('fixture alias',)
        # TASK23: altered source receipt must stop online emergency use.
        ev=env[3]/'data/raw'/f'{sid}-scope.txt';original=ev.read_bytes();ev.write_bytes(b'tampered')
        with pytest.raises(ValueError):load_protocol(s,version_id=v.version_id)
        ev.write_bytes(original)
        svc(s,env,'admin').revoke(d.RevokeIn(publication_id=pub.id,reason='test'))
        with pytest.raises(Exception):load_protocol(s,version_id=v.version_id)

def test_upload_bound_owner_and_hash(env):
    raw=b'<html>synthetic</html>';p=d.UploadIn(media_type='text/html',sha256=hashlib.sha256(raw).hexdigest(),payload_base64=base64.b64encode(raw).decode());u=ac.upload(p,env[1]['editor'].user_id)
    assert ac.upload_claim(u.upload_token,env[1]['editor'].user_id)['sha']==p.sha256
    with pytest.raises(ServiceError):ac.upload_claim(u.upload_token,env[1]['reviewer'].user_id)
    x=d.RagDraft(**base(env),upload_token=u.upload_token);v=draft(env,'rag_document',x)
    with env[0].begin() as s:assert svc(s,env,'editor').detail('rag_document',v.content_id)['draft'].file_sha256==p.sha256

def test_no_fake_card_slots_or_duplicate_job(env,monkeypatch):
    e=env;monkeypatch.setattr(aj,'user_row',lambda s,uid:dict(auth_version=0));p=d.GenerateCardIn(publish_date=ac.kst_day())
    with e[0].begin() as s:
        a=svc(s,e,'editor');j=a.queue('card_generate',p,'fixture-job-key-12345');assert a.queue('card_generate',p,'fixture-job-key-12345')==j
    with e[0].begin() as s:
        assert aj.consume_one(s);assert not aj.consume_one(s)
        assert svc(s,e,'editor').job(j.id).error_code=='CONTENT_SHORTAGE';assert s.execute(select(func.count()).select_from(T['card_news'])).scalar_one()==0

def test_card_slot_uniqueness_and_archive(env):
    p=d.CardDraft(**base(env),publish_date=ac.kst_day(),slot=1,body='synthetic body');v=draft(env,'card_news',p)
    with pytest.raises(ServiceError):draft(env,'card_news',p)
    with env[0].begin() as s:svc(s,env,'admin').archive('card_news',v.content_id)
    with env[0].begin() as s:
        with pytest.raises(ServiceError):svc(s,env,'editor').detail('card_news',v.content_id)
