"""Opt-in real PostgreSQL rollback-only TASK-20 service probe.
Run only on a newly migrated, isolated disposable development DB. No SMTP, actual
accounts, actual API tokens, approval evidence, publication, or APK registration.
It verifies DB row locks/TOTP/service transactions, not all concurrent races.
"""
import argparse, base64, json, time
from uuid import uuid4
from sqlalchemy import select, insert, func, text
from sqlalchemy.orm import Session
from backend.app.core.config import get_settings
from backend.app.core.db import engine,check_database
from backend.app.core.access import Principal
from backend.app.core import auth_crypto as c
from backend.app.core.errors import ServiceError
from backend.app.services import auth as a,admin_recovery as r,privacy,retention

EMAILS=tuple(f'task21-{i}@example.invalid' for i in range(1,5))
PASSWORD='Synthetic!Pass9'


def count(s,t):return s.execute(select(func.count()).select_from(t)).scalar_one()


def principal(s,i,role,*,mfa=True):
    uid=uuid4();seed=c.new_seed();now=c.now()
    s.execute(insert(a.U).values(id=uid,username=f'task21_fixture_{i}',email=EMAILS[i-1],display_name='synthetic fixture',password_hash=c.hash_password(PASSWORD),status='active',email_verified_at=now,auth_version=0,created_at=now,updated_at=now))
    for rc in {'USER',role}:s.execute(insert(a.UR).values(user_id=uid,role_code=rc,granted_at=now))
    if mfa:s.execute(insert(a.A).values(id=uuid4(),user_id=uid,method='totp',credential_id=uuid4().bytes,encrypted_secret=c.seal(seed,str(uid)),created_at=now))
    token=a.create_family(s,a.user_row(s,uid),mfa);claim=c.decode_access(token.access_token)
    p=Principal(uid,a.roles(s,uid),True,mfa,claim['sid'],0)
    a.AuthService().locked_actor(s,p)
    return p,seed


def grant(s,p,seed,action):
    # Real password/TOTP checks + actual DB challenge row. Same primitives as reauth;
    # no HTTP login/SMTP flow is claimed here.
    u=a.AuthService().locked_actor(s,p)
    assert c.verify_password(PASSWORD,u['password_hash'])
    if p.mfa_verified:
        code=c.totp(seed,int(time.time())//30)
        assert a.verify_mfa(s,p.user_id,code)
        assert not a.verify_mfa(s,p.user_id,code),'TOTP replay accepted'
    raw=c.opaque();a.challenge(s,'reauth:'+action,p.user_id,p.auth_version,raw=raw);return raw


def recovery(s,handoff=False):
    p1,z1=principal(s,1,'SUPER_ADMIN');p2,z2=principal(s,2,'SUPER_ADMIN');target,zt=principal(s,3,'ADMIN')
    approvals=[(p,grant(s,p,z,'change_roles')) for p,z in [(p1,z1),(p2,z2)]]
    if handoff:
        successor=(target,grant(s,target,zt,'change_roles'))
        r.handoff(s,approvals,p1.user_id,target.user_id,0,successor,uuid4())
        assert 'SUPER_ADMIN' not in a.roles(s,p1.user_id) and 'SUPER_ADMIN' in a.roles(s,target.user_id) and 'SUPER_ADMIN' in a.roles(s,p2.user_id)
        for p in (p1,target):
            assert not a.row(s,a.S,a.S.c.family_id==p.family_id)
    else:
        r.reset_mfa(s,approvals,target.user_id,0,uuid4())
        assert a.active_credential(s,target.user_id) is None and not a.row(s,a.S,a.S.c.family_id==target.family_id)
        assert a.user_row(s,target.user_id)['auth_version']==1


def private_lifecycle(s,cfg):
    p,z=principal(s,1,'USER',mfa=False);other,_=principal(s,2,'USER',mfa=False)
    pid=uuid4();cfg.privacy_test_policy_id=str(pid)
    s.execute(insert(a.V).values(id=pid,policy_type='development_privacy_test',version='task21-synthetic',body_hash=b'x'*32,document_uri='https://example.invalid/synthetic',effective_at=c.now()))
    for q in (p,other):s.execute(insert(a.CO).values(id=uuid4(),user_id=q.user_id,policy_version_id=pid,decision='accepted',legal_basis_code='synthetic_test',created_at=c.now()))
    e=privacy.create(s,p,grant(s,p,z,'export_data'),'task21-synthetic-export-'+str(uuid4()),uuid4())
    assert e.download_token
    with s.begin_nested():
        try:privacy.download(s,other,e.download_token)
        except ServiceError:pass
        else:raise AssertionError('cross-owner export')
    data=json.loads(base64.b64decode(privacy.download(s,p,e.download_token).archive_base64))
    assert data['account']['id']==str(p.user_id) and 'password_hash' not in data['account']
    try:privacy.download(s,p,e.download_token)
    except ServiceError:pass
    else:raise AssertionError('export token reused')
    privacy.notification(s,p,'test_'+'x'*32,True)
    receipt=a.AuthService().disable_for_deletion(s,a.user_row(s,p.user_id))
    result=retention.purge_synthetic_account(s,receipt.id,p.user_id)
    assert result['status']=='running' and not result['backup_and_external_erasure_verified']
    assert a.row(s,a.U,a.U.c.id==p.user_id) is None and a.row(s,a.U,a.U.c.id==other.user_id)
    retention.expire_auth(s)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--disposable',action='store_true',required=True);parser.parse_args()
    cfg=get_settings();cfg.assert_development();c.key('check');c.jwt_key()
    assert check_database(),'actual database schema not ready'
    # Refuse any nonempty business DB and any unexpected database name.
    checks=[]
    with engine().connect() as conn:
        outer=conn.begin();s=Session(bind=conn,join_transaction_mode='rollback_only',autoflush=False)
        try:
            assert conn.execute(text('select current_database()')).scalar_one() in ('skylibrary_dev','skylibrary_stage'),'explicit disposable SkyLibrary database required'
            for t in (a.U,a.V,a.D,a.T['contents'],a.T['content_sources'],a.T['app_versions'],a.AUD):assert count(s,t)==0,'fresh isolated empty DB required'
            cfg.enable_auth_test=cfg.enable_admin_test=cfg.enable_admin_recovery_test=True
            cfg.enable_privacy_test=cfg.enable_synthetic_purge_test=True;cfg.auth_test_email_allowlist=','.join(EMAILS)
            for name,fn in (('mfa_recovery',lambda:recovery(s)),('superadmin_handoff',lambda:recovery(s,True)),('export_and_purge',lambda:private_lifecycle(s,cfg))):
                save=s.begin_nested()
                try:fn();checks.append(name)
                finally:save.rollback()
            assert count(s,a.U)==0
        finally:s.close();outer.rollback()
    print(json.dumps({'result':'PASS','checks':checks,'all_fixture_writes_rolled_back':True,'scope':'real PG rollback-only synthetic fixtures; not HTTP, concurrency, real FCM, APK, or official-content approval'}))
if __name__=='__main__':main()
