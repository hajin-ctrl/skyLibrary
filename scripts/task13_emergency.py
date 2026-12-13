"""Trusted local operator only. No signing key in repository or service container."""
import argparse,getpass
from pathlib import Path
from uuid import UUID
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import update
from backend.app.core.config import get_settings
from backend.app.core.db import transaction
from backend.app.core.auth_crypto import now
from backend.app.emergency.bundles import issue,latest,B,b64

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    k=sub.add_parser('keygen');k.add_argument('path',type=Path)
    i=sub.add_parser('issue');i.add_argument('--key',type=Path,required=True);i.add_argument('--version',type=UUID,action='append',required=True);i.add_argument('--hours',type=int,default=6);i.add_argument('--apply',action='store_true',required=True)
    r=sub.add_parser('revoke');r.add_argument('bundle_no',type=int);r.add_argument('--apply',action='store_true',required=True)
    sub.add_parser('status');a=p.parse_args();cfg=get_settings();cfg.assert_development()
    if a.cmd=='keygen':
        import os
        if a.path.resolve().is_relative_to(Path.cwd().resolve()):raise SystemExit('Key must be outside project directory.')
        password=getpass.getpass('New signing key password: ').encode()
        if len(password)<16:raise SystemExit('Use at least 16 characters.')
        key=ec.generate_private_key(ec.SECP256R1());raw=key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(password))
        fd=os.open(a.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as f:f.write(raw)
        print(b64(key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)));return
    if a.cmd in ('issue','revoke'):
        raise SystemExit('Use TASK-14 MFA-authorized admin bundle job and trusted signer, or admin revoke API.')
    with transaction() as s:
        b,r=latest(s,cfg) if cfg.enable_emergency_test else (None,[]);print({'active_bundle':b.manifest.bundle_no if b else None,'revoked':r})
if __name__=='__main__':main()
