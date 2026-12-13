"""Local operator only. No HTTP bootstrap or hard-coded administrator password."""
import argparse, hashlib
from uuid import UUID,uuid4
from datetime import timedelta
from sqlalchemy import select, insert, update, delete, func, text
from backend.app.core.db import transaction
from backend.app.core import auth_crypto as c
from backend.app.services import auth as a

TEST_POLICY_TEXT='Synthetic isolated development test only. Never enter minor or real service personal data. This is not a public privacy policy.'
def seed_policy():
    with transaction() as s:
        existing=a.row(s,a.V,a.V.c.policy_type=='development_test',a.V.c.version=='task07')
        if existing: return existing['id']
        pid=uuid4(); t=c.now(); s.execute(insert(a.V).values(id=pid,policy_type='development_test',version='task07',body_hash=hashlib.sha256(TEST_POLICY_TEXT.encode()).digest(),document_uri='https://example.invalid/task07-test-policy',effective_at=t,created_at=t)); return pid

def bootstrap(username):
    a.gate()
    with transaction() as s:
        a.super_lock(s)
        if s.execute(select(func.count()).select_from(a.UR).where(a.UR.c.role_code=='SUPER_ADMIN')).scalar_one(): raise RuntimeError('A superadmin already exists.')
        u=a.row(s,a.U,func.lower(a.U.c.username)==a.normalize(username),lock=True)
        if not u or u['status']!='active' or not u['email_verified_at'] or not a.allow_email(u['email']) or 'USER' not in a.roles(s,u['id']): raise RuntimeError('Only an existing verified allowlisted test account can be promoted.')
        s.execute(insert(a.UR).values(user_id=u['id'],role_code='SUPER_ADMIN',granted_at=c.now())); a.revoke(s,u['id'],bump=True); a.audit(s,None,'operator_bootstrap',u['id'],uuid4())

def purge_test_account(request_id):
    a.gate()
    with transaction() as s:
        a.super_lock(s); initial=a.row(s,a.D,a.D.c.id==request_id)
        if not initial or initial['status']!='pending' or not initial['user_id']: raise RuntimeError('No pending test deletion request.')
        u=a.row(s,a.U,a.U.c.id==initial['user_id'],lock=True); r=a.row(s,a.D,a.D.c.id==request_id,lock=True)
        if not u or u['status']!='deleting' or not a.allow_email(u['email']) or r['status']!='pending': raise RuntimeError('Refusing deletion outside the test scope.')
        # Refuse if any domain content or non-auth data exists; the full production lifecycle is a later task.
        if s.execute(text('SELECT count(*) FROM skylibrary.contents')).scalar_one()!=0: raise RuntimeError('Use an empty synthetic content database only.')
        s.execute(delete(a.E).where(a.E.c.email_normalized==u['email']))
        s.execute(delete(a.U).where(a.U.c.id==u['id'])); s.execute(update(a.D).where(a.D.c.id==request_id).values(status='completed',completed_at=c.now()))

def cleanup():
    a.gate(); t=c.now()
    with transaction() as s:
        s.execute(delete(a.C).where(a.C.c.expires_at<=t)); s.execute(delete(a.R).where(a.R.c.expires_at<=t))
        # Keep refresh lineage until absolute family expiration, for reuse detection.
        s.execute(delete(a.S).where(a.S.c.expires_at<=t)); s.execute(delete(a.F).where(a.F.c.expires_at<=t)); s.execute(delete(a.P).where(a.P.c.expires_at<=t)); s.execute(delete(a.E).where(a.E.c.expires_at<=t-timedelta(minutes=5))); s.execute(delete(a.I).where(a.I.c.expires_at<=t)); s.execute(delete(a.D).where(a.D.c.expires_at<=t,a.D.c.status=='completed'))

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--confirm-test-only',action='store_true',required=True)
    subs=parser.add_subparsers(dest='action',required=True); subs.add_parser('seed-policy'); b=subs.add_parser('bootstrap'); b.add_argument('username'); p=subs.add_parser('purge'); p.add_argument('request_id',type=UUID); subs.add_parser('cleanup')
    args=parser.parse_args()
    if args.action=='seed-policy':
        from backend.app.core.config import get_settings
        get_settings().assert_development(); print('Test policy UUID:',seed_policy())
    elif args.action=='bootstrap': bootstrap(args.username); print('Bootstrap complete; enroll MFA before admin access.')
    elif args.action=='purge': purge_test_account(args.request_id); print('Test deletion completed.')
    else: cleanup(); print('Expired test auth state cleaned.')
