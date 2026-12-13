"""Delete expired synthetic export ciphertext and test notification tokens for disabled accounts.
Not a full deletion or backup-purge implementation. Run by trusted isolated staging operator.
"""
import argparse,json
from sqlalchemy import select,update,delete
from backend.app.core.config import get_settings
from backend.app.core.db import transaction
from backend.app.core.auth_crypto import now
from backend.app.models.privacy_runtime import exports as X
from backend.app.models.schema import TABLES as T

def cleanup(s):
    users=T['users'];jobs=T['jobs'];n=T['notification_tokens'];uids=select(users.c.id).where(users.c.email.like('%@example.invalid'),users.c.status.in_(['disabled','deleting']))
    expired=now();r=s.execute(update(X).where(X.c.consumed_at.is_(None), (X.c.expires_at<=expired) | X.c.job_id.in_(select(jobs.c.id).where(jobs.c.user_id.in_(uids),jobs.c.kind=='privacy_export'))).values(ciphertext=None,consumed_at=expired)).rowcount
    tokens=s.execute(delete(n).where(n.c.user_id.in_(uids))).rowcount
    return {'export_ciphertexts_cleared':r,'synthetic_notification_tokens_deleted':tokens,'full_account_purge':False}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');a=p.parse_args();get_settings().assert_development()
    if a.apply:
        with transaction() as s:result=cleanup(s)
        print(json.dumps(result))
    else:print(json.dumps({'dry_run':True,'database_written':False}))
