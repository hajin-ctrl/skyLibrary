"""Disposable real PostgreSQL refresh replay race. Requires explicit isolated DB opt-in.
Does not test model/Redis races or production workload. Never use a real account.
"""
import argparse, json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
from sqlalchemy import select, insert, delete, func
from backend.app.core.config import get_settings
from backend.app.core.db import transaction, check_database
from backend.app.core.errors import ServiceError
from backend.app.core import auth_crypto as c
from backend.app.services import auth as a

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--disposable',action='store_true',required=True);parser.parse_args()
    cfg=get_settings();cfg.assert_development()
    email='task18-refresh@example.invalid'
    if not cfg.enable_auth_test or not a.allow_email(email):raise SystemExit('isolated auth fixture allowlist required')
    assert check_database(),'actual PG schema not ready';c.key('check');c.jwt_key()
    uid=uuid4();created=False
    try:
        with transaction() as s:
            if s.execute(select(func.count()).select_from(a.U)).scalar_one()!=0:raise RuntimeError('empty disposable DB required')
            now=c.now();s.execute(insert(a.U).values(id=uid,username='task18_refresh',email=email,display_name='synthetic',password_hash=c.hash_password('Synthetic!Pass9'),status='active',email_verified_at=now,auth_version=0,updated_at=now,created_at=now))
            s.execute(insert(a.UR).values(user_id=uid,role_code='USER',granted_at=now));tokens=a.create_family(s,a.user_row(s,uid),False)
        created=True;barrier=Barrier(2)
        def attempt():
            barrier.wait(timeout=5)
            try:return a.AuthService().refresh(tokens.refresh_token)
            except ServiceError as exc:
                if exc.code!='INVALID_TOKEN':raise
                return None
        with ThreadPoolExecutor(max_workers=2) as ex:
            futures=[ex.submit(attempt) for _ in range(2)];results=[f.result(timeout=15) for f in futures]
        valid=[x for x in results if x is not None];assert len(valid)==1,'rotation race expected single winner'
        try:a.AuthService().principal(valid[0].access_token)
        except ServiceError as exc:assert exc.code=='INVALID_TOKEN'
        else:raise AssertionError('family was not revoked after reuse')
        print(json.dumps({'result':'PASS','concurrent_refresh_winners':1,'replayed_family_revoked':True,'scope':'actual isolated PostgreSQL service race only'}))
    finally:
        if created:
            with transaction() as s:s.execute(delete(a.U).where(a.U.c.id==uid))
if __name__=='__main__':main()
