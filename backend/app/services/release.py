"""Private signed DEBUG artifact registration only. Production release stays disabled.
Approval key and evidence are supplied by a separate trusted operator; no key generated here.
"""
import base64, hashlib, json, re, shutil, subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID,uuid4
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import select,insert,text
from backend.app.core.config import get_settings,ROOT
from backend.app.core import auth_crypto as c
from backend.app.services.auth import AuthService,roles,user_row,err
from backend.app.models.schema import TABLES as T
from backend.contracts import models as d
V=T['app_versions']

def blocked():return err(403,'POLICY_BLOCKED','서명된 비공개 개발 APK 및 독립 승인 증빙이 필요합니다.')
def invalid():return err(409,'INVALID_STATE','배포 증빙 또는 APK 검증에 실패했습니다.')
def release_gate():
    cfg=get_settings();cfg.assert_development()
    if not cfg.enable_release_test or not cfg.release_test_evidence_dir or not cfg.release_test_approval_public_key or not cfg.release_test_origin:raise blocked()
    return cfg

def digest_file(path):
    if not path.is_file() or path.stat().st_size>150_000_000:raise invalid()
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def inspect_apk(path):
    signer=shutil.which('apksigner');aapt=shutil.which('aapt2')
    if not signer or not aapt:raise err(503,'UPSTREAM_UNAVAILABLE','Android 서명 검사 도구가 없습니다.')
    try:
        sign=subprocess.run([signer,'verify','--verbose','--print-certs',str(path)],capture_output=True,text=True,check=True,timeout=30).stdout
        badging=subprocess.run([aapt,'dump','badging',str(path)],capture_output=True,text=True,check=True,timeout=30).stdout
        certs=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})\s*$',sign,re.M)
        pkg=re.search(r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'",badging,re.M)
        # Android debug package only, v2/v3 verification, single signer. Never activate release variant.
        if len(certs)!=1 or not pkg or pkg[1]!='kr.skylibrary.app.dev' or 'application-debuggable' not in badging or 'android.permission.CALL_PHONE' in badging or not re.search(r'Verified using v[23] scheme .*: true',sign):raise ValueError()
        return {'package':pkg[1],'version_code':int(pkg[2]),'version_name':pkg[3],'certificate_sha256':certs[0].lower()}
    except (ValueError,OSError,subprocess.SubprocessError):raise invalid() from None

def proof(p,*,inspect=inspect_apk):
    cfg=release_gate()
    try:
        root=Path(cfg.release_test_evidence_dir).resolve(strict=True)
        if root.is_relative_to(ROOT.resolve()) or not root.is_dir():raise ValueError()
        # Filenames are derived from integer version code, not request paths.
        files=[root/f'{p.version_code}{ext}' for ext in ('.json','.sig','.apk')]
        if any(f.is_symlink() or not f.is_file() or f.resolve().parent!=root for f in files):raise ValueError()
        meta,sig,apk=files
        if meta.stat().st_size>8192 or sig.stat().st_size>512:raise ValueError()
        raw=meta.read_bytes();x=json.loads(raw);key=serialization.load_der_public_key(base64.b64decode(cfg.release_test_approval_public_key,validate=True))
        if not isinstance(key,ec.EllipticCurvePublicKey) or not isinstance(key.curve,ec.SECP256R1):raise ValueError()
        key.verify(sig.read_bytes(),raw,ec.ECDSA(hashes.SHA256()))
        wanted=p.model_dump(mode='json');expected=set(wanted)|{'package','certificate_sha256','approved_by','approved_at','expires_at','scope'}
        if set(x)!=expected or any(x[k]!=v for k,v in wanted.items()) or x['scope']!='private_debug_only':raise ValueError()
        if x['package']!='kr.skylibrary.app.dev' or not re.fullmatch('[0-9a-f]{64}',x['certificate_sha256']):raise ValueError()
        approver=UUID(x['approved_by']);start=datetime.fromisoformat(x['approved_at']);end=datetime.fromisoformat(x['expires_at']);now=c.now()
        if not start<=now<end or (end-start).total_seconds()>86400*30 or p.min_supported_code>p.version_code:raise ValueError()
        origin=urlsplit(cfg.release_test_origin);url=urlsplit(p.download_url)
        if origin.scheme!='https' or not origin.hostname or origin.path not in ('','/') or origin.username or origin.password or origin.query or origin.fragment or url.scheme!='https' or url.netloc!=origin.netloc or url.path!=f'/private-debug/{p.version_code}.apk' or url.query or url.fragment:raise ValueError()
        if digest_file(apk)!=p.sha256:raise ValueError()
        if inspect(apk)!={k:x[k] for k in ('package','version_code','version_name','certificate_sha256')}:raise ValueError()
        # Artifact must remain unchanged after external verification.
        if digest_file(apk)!=p.sha256:raise ValueError()
        return approver
    except Exception as e:
        from backend.app.core.errors import ServiceError
        if isinstance(e,ServiceError):raise
        raise invalid() from None

def register(s,actor,p,approver,rid):
    release_gate()
    if s.bind.dialect.name=='postgresql':s.execute(text('SELECT pg_advisory_xact_lock(170017)'))
    AuthService().locked_actor(s,actor)
    if not actor.mfa_verified or 'SUPER_ADMIN' not in roles(s,actor.user_id) or actor.user_id==approver:raise blocked()
    check_approver(s,approver)
    if s.execute(select(V.c.id).where(V.c.version_code>=p.version_code)).first():raise invalid()
    now=c.now();ident=uuid4();s.execute(insert(V).values(id=ident,**p.model_dump(exclude={'sha256'}),sha256=bytes.fromhex(p.sha256),status='released',released_at=now))
    from backend.app.services.admin_content import audit
    audit(s,actor.user_id,'private_debug_release',ident,rid,'app_version')
    return d.AppVersion(**p.model_dump(),released_at=now)

def latest(s):
    r=s.execute(select(V).where(V.c.status.in_(('released','withdrawn'))).order_by(V.c.version_code.desc()).limit(1)).mappings().first()
    # A withdrawn, future-dated or incomplete latest release is a stop signal,
    # not permission to silently offer an older artifact.
    if not r or r['status']!='released' or r['released_at'] is None or r['released_at']>c.now():raise err(404,'NOT_PUBLISHED','승인된 배포 버전이 없습니다.')
    p=d.AppVersionIn(version_code=r['version_code'],version_name=r['version_name'],min_supported_code=r['min_supported_code'],download_url=r['download_url'],sha256=bytes(r['sha256']).hex())
    return p,r['released_at']


def check_approver(s, approver):
    user_row(s,approver,lock=False)
    if 'SUPER_ADMIN' not in roles(s,approver):raise blocked()
