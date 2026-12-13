"""Disposable PostgreSQL integration probe, NOT real SMTP. Refuses existing user/policy data.
Creates synthetic test rows and cleans up on success; if failure, dispose of entire dev DB.
"""
import re,json,secrets
from uuid import uuid4
from sqlalchemy import select,func,insert,delete,text
from backend.app.core.db import check_database,transaction
from backend.app.core.config import get_settings
from backend.app.core import auth_crypto as c
from backend.app.services import auth as a
from backend.app.core.errors import ServiceError
from backend.contracts import models as d

def main():
    assert check_database(),'migration not ready'
    with transaction() as s:
        for name in ('users','policy_versions','email_verifications','auth_rate_limits','deletion_requests'):
            assert s.execute(text(f'SELECT count(*) FROM skylibrary.{name}')).scalar_one()==0,'use fresh disposable database'
    from pydantic import SecretStr
    settings=get_settings(); settings.assert_development(); settings.enable_auth_test=True; settings.auth_crypto_key=SecretStr(secrets.token_hex(32)); settings.jwt_secret_key=SecretStr(secrets.token_hex(32)); settings.auth_test_email_allowlist='probe@example.invalid'
    pid=uuid4(); settings.auth_test_policy_ids=str(pid)
    with transaction() as s: s.execute(insert(a.V).values(id=pid,policy_type='development_test',version='probe',body_hash=b'x'*32,document_uri='https://example.invalid/test',effective_at=c.now(),created_at=c.now()))
    mails=[]; a.send_mail=lambda *args:mails.append(args) # explicit test double, not SMTP
    svc=a.AuthService(); ch=svc.send_email(d.EmailSendIn(email='probe@example.invalid',purpose='register')); code=re.search(r'\d{6}',mails[-1][2]).group()
    grant=svc.verify_email(d.EmailVerifyIn(challenge_id=ch.challenge_id,code=code)); user=svc.register(d.RegisterIn(username='probe_user',display_name='Synthetic probe',email='probe@example.invalid',password='Probe!Pass9',password_confirmation='Probe!Pass9',verification_grant=grant.verification_grant,consents=[d.ConsentInput(policy_version_id=pid,decision='accepted')]))
    t=svc.login(d.LoginIn(username='probe_user',password='Probe!Pass9')).tokens; assert svc.principal(t.access_token).user_id==user.id; t2=svc.refresh(t.refresh_token)
    try: svc.refresh(t.refresh_token)
    except ServiceError: pass
    else: raise AssertionError('replay accepted')
    try: svc.principal(t2.access_token)
    except ServiceError: pass
    else: raise AssertionError('family not revoked')
    with transaction() as s:
        s.execute(delete(a.U).where(a.U.c.id==user.id)); s.execute(delete(a.E)); s.execute(delete(a.V).where(a.V.c.id==pid)); s.execute(delete(a.R))
    print(json.dumps({'result':'PASS','checks':['PostgreSQL registration','email test double','login','rotation','replay revocation','cleanup']}))
if __name__=='__main__': main()
