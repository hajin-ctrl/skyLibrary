"""Local contract/gate and targeted security regression; no actual PII or emergency advice."""
import re
from collections import Counter
from uuid import uuid4, UUID
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request
from sqlalchemy import select, update, insert
from backend.app.main import app
from backend.contracts.routes import ROUTES
from backend.contracts import models as d
from backend.app.core import auth_crypto as c
from backend.app.core.errors import ServiceError
from backend.app.core.config import Settings
from backend.app.api import auth_router as ar
from backend.app.services import auth as a, privacy as p, release
from backend.tests.test_task07_auth import settings,db,register
from backend.tests.test_task17_integration import private_db
from backend.app.models.privacy_runtime import exports as X

ID='00000000-0000-4000-8000-000000000001'
EXPECTED={'health':200,'app_config':200,'emergency_analyze':200,'emergency_respond':200,'emergency_scenarios':200,'offline_version':200,'app_version':404,'emergency_scenario':404,'offline_bundle':404,'grades':503,'ready':503}

def test_every_route_default_policy():
    seen=set();counts=Counter()
    with TestClient(app) as client:
        for r in ROUTES:
            path='/api/v1'+re.sub(r'\{[^}]+\}',ID,r.path)
            payload={'message':'합성 시험'} if r.operation_id=='emergency_analyze' else {'session_token':'a'*40,'revision':0,'question_id':ID,'message':'모름'} if r.operation_id=='emergency_respond' else {}
            response=client.request(r.method,path,json=payload,headers={'X-User-ID':ID,'X-Role':'SUPER_ADMIN','X-MFA':'true'})
            assert response.status_code==EXPECTED.get(r.operation_id,403),(r.operation_id,response.status_code)
            j=response.json();assert response.headers['cache-control']=='no-store';assert UUID(response.headers['x-request-id'])==UUID(j['meta']['request_id']);assert j['success']==(response.status_code==200)
            if r.operation_id in ('emergency_analyze','emergency_respond'):
                result=d.EmergencyResult.model_validate_json(__import__('json').dumps(j['data']));assert result.mode=='fallback' and set(result.actions)=={'dial_119','dial_112','seek_adult'} and not result.approved_text
            if r.operation_id=='offline_version':assert j['data']['manifest'] is None
            if r.operation_id=='emergency_scenarios':assert j['data']['items']==[]
            if r.operation_id=='app_config':assert j['data']['maintenance'] and not any(v for k,v in j['data'].items() if k.endswith('_enabled'))
            counts[response.status_code]+=1;seen.add(r.operation_id)
    assert len(seen)==135 and counts=={403:124,200:6,404:3,503:2}

@pytest.mark.parametrize('suffix',['!','====',' ','\n'])
def test_jwt_noncanonical_signature(settings,suffix):
    token=c.issue_access(uuid4(),uuid4(),0,False);assert c.decode_access(token)['ver']==0
    with pytest.raises(ServiceError):c.decode_access(token+suffix)

def test_jwt_noncanonical_padbits(settings):
    token=c.issue_access(uuid4(),uuid4(),0,False);last=token[-1];alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';assert alphabet.index(last)%4==0
    with pytest.raises(ServiceError):c.decode_access(token[:-1]+alphabet[alphabet.index(last)+1])

def test_rate_scope_not_object_id(monkeypatch):
    from types import SimpleNamespace
    calls=[];monkeypatch.setattr(ar,'gate',lambda:None);monkeypatch.setattr(ar,'rate',lambda *args:calls.append(args))
    for _ in range(3):
        scope={'type':'http','method':'GET','path':'/api/v1/admin/videos/'+str(uuid4()),'headers':[],'client':('127.0.0.1',1),'route':SimpleNamespace(operation_id='admin_video_detail')}
        ar.guard(Request(scope))
    assert len(set(calls))==1 and calls[0][0]=='peer:admin_video_detail'

def test_consent_withdraw_clears_artifacts(private_db):
    service,tx,one,two=private_db;grant=service.reauth(one,d.ReauthIn(password='Sample!Pass9',action='export_data')).reauth_token
    with tx() as s:
        export=p.create(s,one,grant,'synthetic-revoke-123456',uuid4());p.notification(s,one,'test_'+'a'*32,True);p.notification(s,two,'test_'+'b'*32,True)
        policy=s.execute(select(p.P.c.id)).scalar_one()
    service.consent(one,d.ConsentInput(policy_version_id=policy,decision='withdrawn'))
    with tx() as s:
        artifact=s.execute(select(X).where(X.c.job_id==export.job.id)).mappings().one();assert artifact['ciphertext'] is None and artifact['consumed_at'] is not None
        assert s.execute(select(p.N.c.user_id)).scalars().all()==[two.user_id]
        assert s.execute(select(a.U.c.status).where(a.U.c.id==one.user_id)).scalar_one()=='deleting'
    with pytest.raises(ServiceError),tx() as s:p.download(s,one,export.download_token)

def test_release_approval_current_role(db):
    service,tx,mails,pid=db;u=register(service,mails,pid)
    with pytest.raises(ServiceError),tx() as s:release.check_approver(s,u.id)
    with tx() as s:
        s.execute(insert(a.UR).values(user_id=u.id,role_code='SUPER_ADMIN',granted_at=c.now()));release.check_approver(s,u.id)
    with tx() as s:s.execute(update(a.U).where(a.U.c.id==u.id).values(status='disabled'))
    with pytest.raises(ServiceError),tx() as s:release.check_approver(s,u.id)

@pytest.mark.parametrize('flag',['enable_account_registration','enable_ai_chat','enable_public_content','enable_content_schedule'])
def test_production_flag_rejected(flag):
    with pytest.raises(RuntimeError):Settings(_env_file=None,**{flag:True}).assert_development()


@pytest.mark.parametrize('text',['안전교육 숨\u200b못 쉬어요','안전교육 화\u2060재','안전교육 １\u200b１９'])
def test_invisible_format_cannot_hide_risk(text):
    from backend.app.agent.graph import route
    assert route(text)=='emergency_redirect'
