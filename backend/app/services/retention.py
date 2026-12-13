"""Local synthetic account lifecycle. Not legal erasure of actual user data.
Retain receipt in running state after DB deletion; backups and external stores require
separate evidence. No automatic backup deletion or completion assertion.
"""
from sqlalchemy import select,delete,update,exists
from backend.app.services import auth as a
from backend.app.core.config import get_settings
from backend.app.core import auth_crypto as c
from backend.app.models.schema import TABLES as T
from backend.app.models.admin_runtime import source_evidence
from backend.app.models.auth_runtime import challenges,rate_limits,sessions
from backend.app.models.privacy_runtime import exports
from backend.app.services.privacy import clear_account_artifacts


def gate():
    cfg=get_settings();cfg.assert_development()
    if not cfg.enable_privacy_test or not cfg.enable_synthetic_purge_test:raise a.policy_block()


def admin_provenance(s,uid):
    # Do not delete a former reviewer/author/admin identity via a student cleanup.
    # Include audit actors, source attestation, grants and authored publications.
    refs=[(T['audit_logs'],'actor_id'),(source_evidence,'verified_by')]
    for t in T.values():
        for fk in t.foreign_keys:
            if fk.column.table is a.U and fk.ondelete=='SET NULL' and fk.parent.name!='user_id':
                if (t.name,fk.parent.name) not in {(x.name,k) for x,k in refs}:refs.append((t,fk.parent.name))
    return any(s.execute(select(t.c[k]).where(t.c[k]==uid).limit(1)).first() is not None for t,k in refs)


def purge_synthetic_account(s,receipt_id,expected_user):
    gate();a.super_lock(s)
    r=a.row(s,a.D,a.D.c.id==receipt_id,lock=True)
    if not r or r['status']!='pending' or r['user_id']!=expected_user or r['expires_at']<=c.now():raise a.denied()
    uid=r['user_id'];u=a.row(s,a.U,a.U.c.id==uid,lock=True)
    if not u or u['status']!='deleting' or not u['email'].lower().endswith('@example.invalid') or not a.allow_email(u['email']) or a.roles(s,uid)!=frozenset({'USER'}) or admin_provenance(s,uid):raise a.denied()
    # Foreign keys cascade owned rows (auth, settings, learning, quiz, simulation,
    # AI DB records, jobs/exports, receipts); SET NULL preserves the deletion receipt.
    clear_account_artifacts(s,uid)
    s.execute(delete(a.E).where(a.E.c.email_normalized==u['email'].lower()))
    s.execute(update(a.D).where(a.D.c.user_id==uid,a.D.c.status=='pending').values(status='running'))
    s.execute(delete(a.U).where(a.U.c.id==uid))
    remaining=a.row(s,a.D,a.D.c.id==receipt_id)
    if not remaining or remaining['user_id'] is not None or remaining['status']!='running':raise a.denied()
    return {'receipt_id':str(receipt_id),'database_account_removed':True,'status':'running','backup_and_external_erasure_verified':False}


def expire_auth(s):
    """Only synthetic account-owned expired authentication artifacts. Rate-limit rows
    contain a digest, not a raw account identifier; global expired buckets are safe to drop.
    Preserve unexpired reset/replay detection and deletion receipts.
    """
    gate();at=c.now();uids=select(a.U.c.id).where(a.U.c.email.like('%@example.invalid'))
    result={}
    for t in (challenges,sessions,a.P):
        result[t.name]=s.execute(delete(t).where(t.c.user_id.in_(uids),t.c.expires_at<=at)).rowcount
    # Refresh tokens form a self-referencing cascade. Do not delete an ancestor
    # of a still-valid token even if anomalous expiry values exist.
    live=a.F.alias('live_refresh_family')
    result[a.F.name]=s.execute(delete(a.F).where(a.F.c.user_id.in_(uids),a.F.c.expires_at<=at,~exists(select(1).select_from(live).where(live.c.user_id==a.F.c.user_id,live.c.family_id==a.F.c.family_id,live.c.expires_at>at)))).rowcount
    result['rate_limits']=s.execute(delete(rate_limits).where(rate_limits.c.expires_at<=at)).rowcount
    return result
