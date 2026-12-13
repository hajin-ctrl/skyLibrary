"""Private development operator CLI. Requires live MFA accounts and fresh reauth.
Run in trusted interactive console; tokens/passwords not passed in argv or written.
No real user recovery or production release authorization.
"""
import argparse, getpass, json, sys
from uuid import UUID,uuid4
from backend.app.services import admin_recovery as r,auth as a
from backend.app.core.db import transaction
from backend.contracts import models as d


def approval(label):
    print(label, file=sys.stderr)
    p=a.AuthService().principal(getpass.getpass('Access token (MFA): '))
    if not p.mfa_verified:raise a.denied()
    print('Approving account UUID: '+str(p.user_id),file=sys.stderr)
    grant=a.AuthService().reauth(p,d.ReauthIn(action='change_roles',password=getpass.getpass('Password: '),mfa_code=getpass.getpass('Fresh TOTP: ')))
    return p,grant.reauth_token


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    m=sub.add_parser('reset-mfa');m.add_argument('target',type=UUID);m.add_argument('expected_auth_version',type=int)
    h=sub.add_parser('handoff');h.add_argument('source',type=UUID);h.add_argument('successor',type=UUID);h.add_argument('expected_auth_version',type=int)
    w=sub.add_parser('withdraw-debug');w.add_argument('code',type=int);w.add_argument('sha256')
    x=p.parse_args();r.gate()
    if not sys.stdin.isatty():raise SystemExit('Trusted interactive terminal required.')
    print('Confirm exact action and target:',vars(x),file=sys.stderr)
    if input('Identity/evidence reviewed separately; type APPLY-SYNTHETIC to continue: ')!='APPLY-SYNTHETIC':return 2
    approvals=[approval('First supervisor'),approval('Second independent supervisor')];rid=uuid4()
    successor=approval('Successor consent') if x.cmd=='handoff' else None
    with transaction() as s:
        if x.cmd=='reset-mfa':result=r.reset_mfa(s,approvals,x.target,x.expected_auth_version,rid)
        elif x.cmd=='handoff':result=r.handoff(s,approvals,x.source,x.successor,x.expected_auth_version,successor,rid)
        else:result=r.withdraw_debug(s,approvals,x.code,x.sha256,rid)
    print(json.dumps({'request_id':str(rid),**result}));return 0
if __name__=='__main__':raise SystemExit(main())
