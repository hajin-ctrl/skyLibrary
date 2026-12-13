"""Signed immutable offline bundles. The serving process has only the public key.
No emergency user data, network or model calls. Never serve an older bundle after latest fails.
"""
import base64,hashlib,json,re
from datetime import datetime,timedelta,timezone
from uuid import UUID,uuid4
from sqlalchemy import select,insert,update,text
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import ec
from backend.app.core.config import get_settings
from backend.app.core.auth_crypto import now
from backend.app.models.schema import TABLES as T
from backend.app.repositories.learning import LearningRepository
from backend.app.agent.emergency import load_protocol
from backend.app.emergency.approval import approval_expiry
from backend.contracts import models as d

B=T['offline_bundles']; M=T['offline_bundle_members']; MAX_BYTES=512_000; MAX_MEMBERS=20; MAX_AGE=86400; SCHEMA=1; MIN_APP=13

def b64(raw):return base64.b64encode(raw).decode('ascii')
def unb64(value):return base64.b64decode(value,validate=True)
def epoch(t):return int(t.timestamp())
def utc_second(t):return datetime.fromtimestamp(epoch(t),timezone.utc)
def signing_bytes(m):
    # All values ASCII, fixed field order and LF; signature excludes signature field.
    return ('SKYLIBRARY-OFFLINE-V1\n'+'\n'.join(str(x) for x in (m.bundle_id,m.bundle_no,m.schema_version,m.min_app_version,m.content_hash,m.signing_key_id,epoch(m.issued_at),epoch(m.expires_at)))+'\n').encode('ascii')
def public_key(cfg):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',cfg.emergency_signing_key_id):raise ValueError('pin missing')
    k=serialization.load_der_public_key(unb64(cfg.emergency_public_key_b64))
    if not isinstance(k,ec.EllipticCurvePublicKey) or not isinstance(k.curve,ec.SECP256R1):raise ValueError('wrong key type')
    return k

def verify(m,payload,cfg,*,at=None,min_no=0,app_version=MIN_APP):
    at=at or now()
    if m.schema_version!=SCHEMA or m.min_app_version>app_version or m.bundle_no<min_no or m.signing_key_id!=cfg.emergency_signing_key_id or not 0< len(payload)<=MAX_BYTES or m.issued_at.microsecond or m.expires_at.microsecond or not m.issued_at<=at<m.expires_at or not 0<epoch(m.expires_at)-epoch(m.issued_at)<=MAX_AGE or hashlib.sha256(payload).hexdigest()!=m.content_hash:raise ValueError('bundle invalid')
    public_key(cfg).verify(unb64(m.signature),signing_bytes(m),ec.ECDSA(hashes.SHA256()))
    return True

def materialize(s,ids):
    if not 1<=len(ids)<=MAX_MEMBERS or len(set(ids))!=len(ids):raise ValueError('invalid member count')
    result=[]; deadlines=[]; seen=set()
    for vid in sorted(ids,key=str):
        p=load_protocol(s,version_id=vid); expiry=approval_expiry(s,vid)
        row=LearningRepository(s).resolve('emergency',version_id=vid)
        if p.scenario_id in seen:raise ValueError('duplicate scenario')
        seen.add(p.scenario_id);deadlines.append(expiry)
        result.append({'scenario_id':str(p.scenario_id),'version_id':str(vid),'title':row['title'],'entry':p.entry,'max_questions':p.max_questions,'steps':p.steps,'prohibitions':p.prohibitions or {},'questions':p.questions,'options':p.options,'branches':sorted([list(k)+[v] for k,v in p.branches.items()]),'sources':[x.model_dump(mode='json') for x in p.sources],'fingerprint':p.fingerprint})
    payload=json.dumps({'schema_version':SCHEMA,'protocols':result},sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
    if len(payload)>MAX_BYTES:raise ValueError('bundle too large')
    return payload,min(deadlines)

def manifest(row):
    return d.OfflineManifest(bundle_id=row['id'],bundle_no=row['bundle_no'],schema_version=row['schema_version'],min_app_version=row['min_app_version'],content_hash=bytes(row['content_hash']).hex(),signing_key_id=row['signing_key_id'],signature=b64(bytes(row['signature'])),issued_at=row['issued_at'],expires_at=row['expires_at'])

def issue(s,ids,private_key,cfg=None,*,hours=6,expires_at=None):
    cfg=cfg or get_settings();cfg.assert_development()
    if not cfg.enable_emergency_test or not 1<=hours<=24:raise ValueError('issuance disabled')
    if not isinstance(private_key,ec.EllipticCurvePrivateKey) or private_key.public_key().public_numbers()!=public_key(cfg).public_numbers():raise ValueError('key mismatch')
    # Serialize issuance (PostgreSQL transaction lock). No implicit commit.
    s.execute(text('LOCK TABLE skylibrary.offline_bundles IN SHARE ROW EXCLUSIVE MODE'))
    repo=LearningRepository(s)
    for vid in sorted(ids,key=str):repo.resolve('emergency',version_id=vid,lock=True)
    payload,deadline=materialize(s,ids);at=utc_second(now());end=min(at+timedelta(hours=hours),utc_second(deadline),utc_second(expires_at) if expires_at else at+timedelta(hours=hours))
    if end<=at:raise ValueError('expired approval')
    last=repo.one(select(B.c.bundle_no).order_by(B.c.bundle_no.desc()).limit(1));no=(last['bundle_no'] if last else 0)+1
    m=d.OfflineManifest(bundle_id=uuid4(),bundle_no=no,schema_version=SCHEMA,min_app_version=MIN_APP,content_hash=hashlib.sha256(payload).hexdigest(),signing_key_id=cfg.emergency_signing_key_id,signature='pending',issued_at=at,expires_at=end)
    sig=private_key.sign(signing_bytes(m),ec.ECDSA(hashes.SHA256()));m=m.model_copy(update={'signature':b64(sig)})
    verify(m,payload,cfg)
    s.execute(insert(B).values(id=m.bundle_id,bundle_no=no,schema_version=SCHEMA,min_app_version=MIN_APP,object_uri='db-reconstruct:v1',content_hash=bytes.fromhex(m.content_hash),signing_key_id=m.signing_key_id,signature=sig,issued_at=at,expires_at=end))
    s.execute(insert(M),[{'bundle_id':m.bundle_id,'protocol_id':v} for v in ids]);return m

def latest(s,cfg=None):
    cfg=cfg or get_settings();repo=LearningRepository(s)
    row=repo.one(select(B).order_by(B.c.bundle_no.desc()).limit(1))
    if not row:return None,[]
    # Every predecessor is superseded; client retains its monotonic high-water mark.
    revoked=[r['bundle_no'] for r in repo.rows(select(B.c.bundle_no).where(B.c.revoked_at.is_not(None)).order_by(B.c.bundle_no.desc()).limit(1000))]
    try:
        if row['revoked_at'] or row['object_uri']!='db-reconstruct:v1':raise ValueError('revoked')
        ids=[r['protocol_id'] for r in repo.rows(select(M.c.protocol_id).where(M.c.bundle_id==row['id']).limit(MAX_MEMBERS+1))]
        payload,deadline=materialize(s,ids);m=manifest(row)
        if m.expires_at>deadline:raise ValueError('member expires earlier')
        verify(m,payload,cfg)
        return d.OfflineBundle(manifest=m,payload_base64=b64(payload)),revoked
    except Exception:
        return None,sorted(set(revoked+[row['bundle_no']]))
