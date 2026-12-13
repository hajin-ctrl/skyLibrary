"""Synthetic development DB owner only. Dry-run by default. Never delete backups."""
import argparse,json
from uuid import UUID
from backend.app.services.retention import gate,expire_auth,purge_synthetic_account
from backend.app.core.db import transaction

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    x=sub.add_parser('purge-account');x.add_argument('receipt',type=UUID);x.add_argument('user',type=UUID);x.add_argument('--apply',action='store_true')
    x=sub.add_parser('expire-auth');x.add_argument('--apply',action='store_true')
    a=p.parse_args()
    if not a.apply:print(json.dumps({'dry_run':True,'changed':False}));return 0
    gate()
    with transaction() as s:
        result=purge_synthetic_account(s,a.receipt,a.user) if a.cmd=='purge-account' else expire_auth(s)
    print(json.dumps(result));return 0
if __name__=='__main__':raise SystemExit(main())
