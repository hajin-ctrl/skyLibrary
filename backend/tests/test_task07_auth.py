import re, time, base64
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from uuid import uuid4
import jwt, pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, DateTime, TypeDecorator, insert, select, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend.app.core import auth_crypto as c
from backend.app.core.config import Settings
from backend.app.core.errors import ServiceError
from backend.app.core.access import require_roles
from backend.app.services import auth as a
from backend.app.models.auth_runtime import metadata, challenges, sessions, mfa_counters, rate_limits
from backend.app.models.schema import TABLES
from backend.app.main import app
from backend.contracts import models as d

@pytest.fixture
def settings(monkeypatch):
    pid=uuid4(); s=Settings(_env_file=None,enable_auth_test=True,auth_crypto_key='a'*64,jwt_secret_key='b'*64,auth_test_email_allowlist='one@example.invalid,two@example.invalid',auth_test_policy_ids=str(pid))
    monkeypatch.setattr(a,'get_settings',lambda:s); monkeypatch.setattr(c,'get_settings',lambda:s)
    return s,pid

class AwareSQLite(TypeDecorator):
    impl=DateTime; cache_ok=True
    def process_result_value(self,v,dialect): return v.replace(tzinfo=timezone.utc) if v and v.tzinfo is None else v

@pytest.fixture
def db(monkeypatch,settings):
    # A constrained SQLite simulation: NOT PostgreSQL concurrency, FK or DDL verification.
    names=['users','roles','user_roles','admin_invites','email_verifications','refresh_tokens','password_reset_tokens','policy_versions','user_consents','admin_mfa_credentials','education_grades','user_settings','deletion_requests','audit_logs','jobs','notification_tokens']
    ts=[TABLES[n] for n in names]; old=[]
    for t in ts+list(metadata.tables.values()):
        for col in t.c:
            if isinstance(col.type,DateTime): old.append((col,col.type)); col.type=AwareSQLite()
    engine=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False},execution_options={'schema_translate_map':{'skylibrary':None}})
    @event.listens_for(engine,'connect')
    def setup(conn,rec):
        conn.create_function('pg_advisory_xact_lock',1,lambda n:1)
        conn.create_function('now',0,lambda:datetime.now(timezone.utc).isoformat())
        conn.create_function('gen_random_uuid',0,lambda:uuid4().hex)
        conn.execute('PRAGMA foreign_keys=ON')
    try:
        TABLES['users'].metadata.create_all(engine,tables=ts); metadata.create_all(engine)
        from backend.app.models.privacy_runtime import metadata as privacy_metadata
        privacy_metadata.create_all(engine)
        factory=sessionmaker(engine)
        @contextmanager
        def tx():
            with factory.begin() as s: yield s
        monkeypatch.setattr(a,'transaction',tx)
        with tx() as s:
            for r in ['USER','ADMIN','SUPER_ADMIN','CONTENT_EDITOR','CONTENT_REVIEWER']: s.execute(insert(a.T['roles']).values(code=r,description=r))
            s.execute(insert(a.T['education_grades']).values(code='H',label='고등',sort_order=5))
            s.execute(insert(a.V).values(id=settings[1],policy_type='development_test',version='test',body_hash=b'x'*32,document_uri='https://example.invalid/test',effective_at=c.now(),created_at=c.now()))
        mails=[]; monkeypatch.setattr(a,'send_mail',lambda *args:mails.append(args))
        yield a.AuthService(),tx,mails,settings[1]
    finally:
        engine.dispose()
        for col,typ in old: col.type=typ

def register(service,mails,pid,username='one',email='one@example.invalid'):
    challenge=service.send_email(d.EmailSendIn(email=email,purpose='register'))
    code=re.search(r'인증번호: (\d{6})',mails[-1][2]).group(1)
    grant=service.verify_email(d.EmailVerifyIn(challenge_id=challenge.challenge_id,code=code))
    p=d.RegisterIn(username=username,display_name='synthetic',email=email,password='Sample!Pass9',password_confirmation='Sample!Pass9',verification_grant=grant.verification_grant,consents=[d.ConsentInput(policy_version_id=pid,decision='accepted')]); return service.register(p)

def test_crypto(settings):
    hashed=c.hash_password('Sample!Pass9'); assert hashed.startswith('$argon2id$'); assert c.verify_password('Sample!Pass9',hashed); assert not c.verify_password('wrong',hashed); assert not c.verify_password('wrong',None)
    uid,family=uuid4(),uuid4(); token=c.issue_access(uid,family,2,False); claims=c.decode_access(token); assert claims['sub']==uid and claims['sid']==family
    bad=jwt.encode({'sub':str(uid)},'z'*64,algorithm='HS256')
    with pytest.raises(ServiceError): c.decode_access(bad)
    raw=jwt.decode(token,options={'verify_signature':False}); raw['exp']=int(time.time())-1
    with pytest.raises(ServiceError) as e: c.decode_access(jwt.encode(raw,c.jwt_key(),algorithm='HS256'))
    assert e.value.code=='TOKEN_EXPIRED'
    seed=b'12345678901234567890'; assert c.totp(seed,1)=='287082'; assert c.match_totp(seed,'287082',clock=59)==1; assert c.match_totp(seed,'287082',last=1,clock=59) is None
    sealed=c.seal(seed,'a'); assert c.unseal(sealed,'a')==seed
    with pytest.raises(Exception): c.unseal(sealed,'b')

def test_default_gate():
    with TestClient(app) as client:
        r=client.post('/api/v1/auth/check-email',json={'email':'one@example.invalid'}); assert r.status_code==403 and r.json()['error']['code']=='POLICY_BLOCKED'

def test_register_refresh_replay_logout(db):
    svc,tx,mails,pid=db; u=register(svc,mails,pid); assert u.roles==['USER']; assert not svc.check_id('ONE').available
    with tx() as s: assert s.execute(select(a.U.c.password_hash)).scalar_one().startswith('$argon2id$')
    with pytest.raises(ServiceError): svc.login(d.LoginIn(username='one',password='bad'))
    t=svc.login(d.LoginIn(username='ONE',password='Sample!Pass9')).tokens; p=svc.principal(t.access_token); assert p.user_id==u.id
    rotated=svc.refresh(t.refresh_token); assert rotated.refresh_token!=t.refresh_token
    with pytest.raises(ServiceError): svc.refresh(t.refresh_token)
    with pytest.raises(ServiceError): svc.principal(rotated.access_token)
    with pytest.raises(ServiceError): svc.refresh(rotated.refresh_token)
    t=svc.login(d.LoginIn(username='one',password='Sample!Pass9')).tokens; svc.logout(svc.principal(t.access_token),t.refresh_token)
    with pytest.raises(ServiceError): svc.principal(t.access_token)

def test_otp_attempts_and_policy(db):
    svc,tx,mails,pid=db; ch=svc.send_email(d.EmailSendIn(email='one@example.invalid',purpose='register')); code=re.search(r'\d{6}',mails[-1][2]).group(); wrong='000000' if code!='000000' else '111111'
    for _ in range(5):
        with pytest.raises(ServiceError): svc.verify_email(d.EmailVerifyIn(challenge_id=ch.challenge_id,code=wrong))
    with pytest.raises(ServiceError): svc.verify_email(d.EmailVerifyIn(challenge_id=ch.challenge_id,code=code))
    with tx() as s: assert s.execute(select(a.E.c.attempt_count)).scalar_one()==5
    with pytest.raises(ServiceError): svc.send_email(d.EmailSendIn(email='not-allowed@example.invalid',purpose='register'))

def test_reset_profile_delete(db):
    svc,tx,mails,pid=db; u=register(svc,mails,pid); t=svc.login(d.LoginIn(username='one',password='Sample!Pass9')).tokens; p=svc.principal(t.access_token)
    assert svc.patch_me(p,d.UserPatch(display_name='changed')).display_name=='changed'; assert svc.settings(p,d.SettingsPatch(grade_code='H')).grade_code=='H'
    with pytest.raises(ServiceError): svc.settings(p,d.SettingsPatch(save_ai_history=True))
    svc.forgot('one@example.invalid'); reset=re.search(r'재설정 토큰: (\S+)',mails[-1][2]).group(1); payload=d.PasswordResetIn(reset_token=reset,new_password='New!Password9'); svc.reset(payload)
    with pytest.raises(ServiceError): svc.reset(payload)
    with pytest.raises(ServiceError): svc.principal(t.access_token)
    t=svc.login(d.LoginIn(username='one',password='New!Password9')).tokens; p=svc.principal(t.access_token); grant=svc.reauth(p,d.ReauthIn(password='New!Password9',action='delete_account')); receipt=svc.deletion(p,grant.reauth_token,'0123456789abcdef'); assert svc.deletion_status(receipt.receipt_token).status=='pending'
    with pytest.raises(ServiceError): svc.principal(t.access_token)

def test_mfa_enrollment_and_replay(db,monkeypatch):
    svc,tx,mails,pid=db; u=register(svc,mails,pid)
    with tx() as s: s.execute(insert(a.UR).values(user_id=u.id,role_code='ADMIN',granted_at=c.now()))
    t=svc.login(d.LoginIn(username='one',password='Sample!Pass9')).tokens; p=svc.principal(t.access_token); assert p.roles==frozenset({'USER'})
    g=svc.reauth(p,d.ReauthIn(password='Sample!Pass9',action='mfa_setup')); setup=svc.mfa_setup(p,g.reauth_token)
    seed32=re.search(r'secret=([^&]+)',setup.provisioning_uri).group(1); seed=base64.b32decode(seed32+'='*(-len(seed32)%8)); counter=int(time.time())//30
    svc.mfa_confirm(p,d.MFAIn(challenge_id=setup.challenge_id,code=c.totp(seed,counter)))
    with pytest.raises(ServiceError): svc.principal(t.access_token)
    ch=svc.login(d.LoginIn(username='one',password='Sample!Pass9')).mfa_challenge
    with pytest.raises(ServiceError): svc.mfa_login(d.MFAIn(challenge_id=ch.challenge_id,code=c.totp(seed,counter)))
    t=svc.mfa_login(d.MFAIn(challenge_id=ch.challenge_id,code=c.totp(seed,counter+1))); p=svc.principal(t.access_token); assert p.mfa_verified and 'ADMIN' in p.roles; assert require_roles('ADMIN')(p)==p
    with pytest.raises(ServiceError): svc.mfa_login(d.MFAIn(challenge_id=ch.challenge_id,code=c.totp(seed,counter+1)))

def test_http_auth_roundtrip(db):
    svc,tx,mails,pid=db
    with TestClient(app) as client:
        r=client.post('/api/v1/auth/email/send',json={'email':'one@example.invalid','purpose':'register'}); assert r.status_code==202, r.text
        cid=r.json()['data']['challenge_id']; code=re.search(r'\d{6}',mails[-1][2]).group()
        r=client.post('/api/v1/auth/email/verify',json={'challenge_id':cid,'code':code}); assert r.status_code==200,r.text
        grant=r.json()['data']['verification_grant']
        p={'username':'one','display_name':'synthetic','email':'one@example.invalid','password':'Sample!Pass9','password_confirmation':'Sample!Pass9','verification_grant':grant,'consents':[{'policy_version_id':str(pid),'decision':'accepted'}]}
        r=client.post('/api/v1/auth/register',json=p); assert r.status_code==201,r.text; assert 'password_hash' not in r.text
        r=client.post('/api/v1/auth/login',json={'username':'one','password':'Sample!Pass9'}); assert r.status_code==200,r.text
        token=r.json()['data']['tokens']; headers={'Authorization':'Bearer '+token['access_token']}
        assert client.get('/api/v1/users/me',headers=headers).status_code==200
        assert client.get('/api/v1/admin/users',headers=headers).status_code==403
        assert client.get('/api/v1/users/me',headers={'X-User-ID':r.json()['meta']['request_id']}).status_code==401
        assert client.patch('/api/v1/users/me',headers=headers,json={'roles':['SUPER_ADMIN']}).status_code==422
        assert client.post('/api/v1/auth/logout',headers=headers,json={'refresh_token':token['refresh_token']}).status_code==204
        assert client.get('/api/v1/users/me',headers=headers).status_code==401

def test_admin_invite_single_use(db):
    svc,tx,mails,pid=db; first=register(svc,mails,pid); second=register(svc,mails,pid,'two','two@example.invalid')
    with tx() as s: s.execute(insert(a.UR).values(user_id=first.id,role_code='SUPER_ADMIN',granted_at=c.now()))
    t=svc.login(d.LoginIn(username='one',password='Sample!Pass9')).tokens; p=svc.principal(t.access_token)
    g=svc.reauth(p,d.ReauthIn(password='Sample!Pass9',action='mfa_setup')); setup=svc.mfa_setup(p,g.reauth_token); seed32=re.search(r'secret=([^&]+)',setup.provisioning_uri).group(1); seed=base64.b32decode(seed32+'='*(-len(seed32)%8)); counter=int(time.time())//30
    svc.mfa_confirm(p,d.MFAIn(challenge_id=setup.challenge_id,code=c.totp(seed,counter)))
    ch=svc.login(d.LoginIn(username='one',password='Sample!Pass9')).mfa_challenge; t=svc.mfa_login(d.MFAIn(challenge_id=ch.challenge_id,code=c.totp(seed,counter+1))); p=svc.principal(t.access_token)
    # Advance the TOTP clock for a subsequent fresh reauthentication code, not JWT time.
    original=c.match_totp
    from unittest.mock import patch
    with patch.object(c,'match_totp',side_effect=lambda seed,code,last=-1:original(seed,code,last,clock=(counter+2)*30)):
        g=svc.reauth(p,d.ReauthIn(password='Sample!Pass9',action='create_invite',mfa_code=c.totp(seed,counter+2)))
    invitation=svc.invite_create(p,d.InviteIn(role='CONTENT_EDITOR',expires_in=300),g.reauth_token,uuid4()); t2=svc.login(d.LoginIn(username='two',password='Sample!Pass9')).tokens; p2=svc.principal(t2.access_token)
    svc.invite_accept(p2,invitation.code,uuid4())
    with pytest.raises(ServiceError): svc.principal(t2.access_token)
    t2=svc.login(d.LoginIn(username='two',password='Sample!Pass9')).tokens; p2=svc.principal(t2.access_token); assert p2.roles==frozenset({'USER'})
    with pytest.raises(ServiceError): svc.invite_accept(p2,invitation.code,uuid4())

def test_rate_limit_committed(db):
    svc,tx,mails,pid=db
    a.rate('probe','test',2); a.rate('probe','test',2)
    with pytest.raises(ServiceError) as e: a.rate('probe','test',2)
    assert e.value.status==429
    with tx() as s: assert s.execute(select(rate_limits.c.count)).scalar_one()==3
