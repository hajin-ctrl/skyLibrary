"""Restricted local operator actions using existing MFA + reauthentication grants.
No public route, no bypass for sole lost SUPER_ADMIN, no authentication secrets emitted.
All actions require synthetic allowlisted accounts and two independent live supervisors.
"""
from sqlalchemy import select, insert, update, delete, text
from backend.app.core.config import get_settings
from backend.app.core import auth_crypto as c
from backend.app.services import auth as a
from backend.app.services.privacy import clear_account_artifacts
from backend.app.services import release


def gate():
    cfg=get_settings();cfg.assert_development();a.gate()
    if not cfg.enable_admin_test or not cfg.enable_admin_recovery_test:raise a.policy_block()


def synthetic(s,uid):
    u=a.user_row(s,uid)
    if not u['email'].lower().endswith('@example.invalid'):raise a.policy_block()
    return u


def supervisor_pair(s, approvals, *, exclude=()):
    if len(approvals)!=2 or len({p.user_id for p,_ in approvals})!=2 or any(p.user_id in exclude for p,_ in approvals):raise a.denied()
    for p,grant in sorted(approvals,key=lambda x:str(x[0].user_id)):
        u=a.AuthService().locked_actor(s,p)
        if not u['email'].lower().endswith('@example.invalid') or not p.mfa_verified or 'SUPER_ADMIN' not in a.roles(s,p.user_id) or not a.active_credential(s,p.user_id):raise a.denied()
        a.consume_grant(s,grant,'reauth:change_roles',p.user_id,p.auth_version)
    return [p.user_id for p,_ in approvals]


def reset_mfa(s,approvals,target,expected_auth_version,request_id):
    """Recovery revokes ALL sessions, credentials and outstanding challenges.
    User must use normal password login (USER-only) and TOTP enrollment again.
    Human identity confirmation is required before collecting approvals.
    """
    gate();a.super_lock(s)
    approvers=supervisor_pair(s,approvals,exclude=(target,));u=synthetic(s,target)
    if u['auth_version']!=expected_auth_version or not a.ADMIN_ROLES&a.roles(s,target) or not a.active_credential(s,target):raise a.denied()
    a.revoke(s,target,bump=True)
    s.execute(delete(a.A).where(a.A.c.user_id==target))
    s.execute(delete(a.P).where(a.P.c.user_id==target))
    clear_account_artifacts(s,target)
    for actor in approvers:a.audit(s,actor,'mfa_recovery_reset',target,request_id)
    return {'target':str(target),'reauthentication_required':True,'mfa_enrollment_required':True}


def handoff(s,approvals,source,successor,expected_source_version,successor_approval,request_id):
    """Transfer SUPER_ADMIN from one consenting supervisor to an enrolled admin.
    The second supervisor stays active; successor authenticates and consents with MFA.
    """
    gate();a.super_lock(s)
    if source==successor or source not in {p.user_id for p,_ in approvals}:raise a.denied()
    approvers=supervisor_pair(s,approvals,exclude=(successor,));u=synthetic(s,source);p,grant=successor_approval
    if u['auth_version']!=expected_source_version or p.user_id!=successor:raise a.denied()
    target=a.AuthService().locked_actor(s,p);rs=a.roles(s,successor)
    if not target['email'].lower().endswith('@example.invalid') or not p.mfa_verified or 'ADMIN' not in rs or 'SUPER_ADMIN' in rs or not a.active_credential(s,successor):raise a.denied()
    a.consume_grant(s,grant,'reauth:change_roles',successor,p.auth_version)
    s.execute(insert(a.UR).values(user_id=successor,role_code='SUPER_ADMIN',granted_by=source,granted_at=c.now()))
    s.execute(delete(a.UR).where(a.UR.c.user_id==source,a.UR.c.role_code=='SUPER_ADMIN'))
    # Invalidate unused invitations from the former supervisor rather than letting them revive.
    s.execute(delete(a.I).where(a.I.c.created_by==source,a.I.c.used_at.is_(None)))
    for uid in (source,successor):
        a.revoke(s,uid,bump=True);clear_account_artifacts(s,uid)
    for actor in [*approvers,successor]:a.audit(s,actor,'superadmin_handoff',successor,request_id)
    a.audit(s,source,'superadmin_relinquish',source,request_id)
    return {'source':str(source),'successor':str(successor),'reauthentication_required':True}


def withdraw_debug(s,approvals,code,expected_sha256,request_id):
    """Irreversible database withdrawal. Never reactivate an older version.
    Does not delete the external distribution file or remotely uninstall the app.
    """
    gate();release.release_gate();a.super_lock(s)
    if s.bind.dialect.name=='postgresql':s.execute(text('SELECT pg_advisory_xact_lock(170017)'))
    approvers=supervisor_pair(s,approvals)
    r=s.execute(select(release.V).where(release.V.c.version_code==code).with_for_update()).mappings().one_or_none()
    if not r or r['status'] not in ('released','withdrawn') or bytes(r['sha256']).hex()!=expected_sha256:raise release.invalid()
    if r['status']=='released':s.execute(update(release.V).where(release.V.c.version_code==code).values(status='withdrawn'))
    from backend.app.services.admin_content import audit
    for actor in approvers:audit(s,actor,'private_debug_withdraw',r['id'],request_id,'app_version')
    return {'version_code':code,'status':'withdrawn','external_file_revocation_required':True}
