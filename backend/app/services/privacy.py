"""Development-only, synthetic accounts. Bounded redacted export and no push delivery."""
import base64, hashlib, hmac, json, re, secrets
from datetime import timedelta
from uuid import UUID,uuid4
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import select,insert,update,delete
from backend.app.core import auth_crypto as c
from backend.app.core.config import get_settings
from backend.app.services.auth import AuthService,consume_grant,policy_block,err,row,allow_email
from backend.app.models.schema import TABLES as T
from backend.app.models.privacy_runtime import exports as X
from backend.contracts import models as d
J=T['jobs']; N=T['notification_tokens']; I=T['idempotency_keys']; U=T['users']; P=T['policy_versions']; C=T['user_consents']
MAX_ROWS=1000; MAX_BYTES=750_000

def privacy_gate():
    cfg=get_settings();cfg.assert_development()
    if not cfg.enable_privacy_test:raise policy_block()

def synthetic_actor(s,p,require_consent=True):
    privacy_gate();u=AuthService().locked_actor(s,p)
    if not u['email'].lower().endswith('@example.invalid') or not allow_email(u['email']):raise policy_block()
    if require_consent:
        try: pid=UUID(get_settings().privacy_test_policy_id)
        except ValueError:raise policy_block() from None
        policy=row(s,P,P.c.id==pid,P.c.policy_type=='development_privacy_test',P.c.effective_at<=c.now())
        latest=s.execute(select(C.c.decision).where(C.c.user_id==p.user_id,C.c.policy_version_id==pid).order_by(C.c.created_at.desc(),C.c.id.desc()).limit(1)).scalar_one_or_none()
        if not policy or latest!='accepted':raise policy_block()
    return u

def token_for(j,x,uid):
    # Stable for status polling; bound to session and auth version; not a DB credential.
    return str(j['id'])+'.'+c.digest('export-download',f"{j['id']}:{uid}:{x['family_id']}:{x['auth_version']}").hex()

def aad(jid,uid,family,ver):return f'export17:{jid}:{uid}:{family}:{ver}'.encode()
def encrypt(raw,associated):
    nonce=secrets.token_bytes(12);return nonce+AESGCM(c.key('export-encryption')).encrypt(nonce,raw,associated)
def decrypt(raw,associated):return AESGCM(c.key('export-encryption')).decrypt(raw[:12],raw[12:],associated)

def snapshot(s,u):
    uid=u['id'];out={'schema_version':2,'scope':'synthetic_account_export','account':{k:u[k] for k in ('id','username','display_name','email','created_at','status','updated_at','email_verified_at')}}
    # Explicit owner joins; never export correct-answer keys, credentials, raw AI history,
    # exact locations, third-party identifiers, reviewer notes or push tokens.
    specs={
        'user_settings':('grade_code','notifications_enabled','save_ai_history','updated_at'),
        'user_consents':('policy_version_id','decision','created_at'),
        'learning_progress':('video_version_id','position_seconds','verified_watch_seconds','progress_percent','revision','status','completed_at','updated_at'),
        'learning_history':('video_version_id','event_type','position_seconds','created_at'),
        'quiz_results':('id','quiz_version_id','status','score','max_score','submitted_at','created_at','revision'),
        'simulation_sessions':('id','scenario_version_id','current_step_id','revision','status','created_at','updated_at'),
        'user_roles':('role_code','granted_at'),
        'notification_tokens':('created_at','last_seen_at','revoked_at'),
        'deletion_requests':('id','status','created_at','completed_at','expires_at'),
    }
    def collect(name,t,fields,owner,from_clause=None):
        q=select(*(t.c[k] for k in fields)).where(owner)
        if from_clause is not None:q=q.select_from(from_clause)
        rows=s.execute(q.order_by(*t.primary_key.columns).limit(MAX_ROWS+1)).mappings().all()
        if len(rows)>MAX_ROWS:raise err(409,'INVALID_STATE','내보내기 범위를 초과했습니다. 운영자 확인이 필요합니다.')
        out[name]=[dict(r) for r in rows]
    for name,fields in specs.items():
        t=T[name];collect(name,t,fields,t.c.user_id==uid)
    for name,parent,fk,fields in (
        ('quiz_answers','quiz_results','result_id',('result_id','quiz_version_id','question_id','choice_id','awarded_points','answered_at')),
        ('simulation_answers','simulation_sessions','session_id',('session_id','scenario_version_id','step_id','choice_id','revision','awarded_points','created_at')),
        ('simulation_results','simulation_sessions','session_id',('session_id','score','max_score','completed_at')),
    ):
        t=T[name];p=T[parent];collect(name,t,fields,p.c.user_id==uid,t.join(p,t.c[fk]==p.c.id))
    out['excluded_scopes']=['authentication_secrets','third_party_data','raw_ai_and_emergency_text','redis_temporary_state','backups','internal_audit_and_security_logs']
    raw=json.dumps(out,default=str,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    if len(raw)>MAX_BYTES:raise err(409,'INVALID_STATE','내보내기 범위를 초과했습니다.')
    return raw

def clean_expired(s,uid):
    # Delete ciphertext, retain job status temporarily. Operator sweep also provided.
    ids=select(J.c.id).where(J.c.user_id==uid,J.c.kind=='privacy_export')
    s.execute(update(X).where(X.c.job_id.in_(ids),X.c.expires_at<=c.now(),X.c.consumed_at.is_(None)).values(ciphertext=None,consumed_at=c.now()))

def status(s,p,jid):
    synthetic_actor(s,p);clean_expired(s,p.user_id)
    j=row(s,J,J.c.id==jid,J.c.user_id==p.user_id,J.c.kind=='privacy_export');x=row(s,X,X.c.job_id==jid)
    if not j or not x or x['family_id']!=p.family_id or x['auth_version']!=p.auth_version:raise err(404,'NOT_FOUND','요청을 찾을 수 없습니다.')
    active=x['consumed_at'] is None and x['expires_at']>c.now()
    job=d.Job(id=jid,kind=j['kind'],status='succeeded' if active else 'expired',deadline=j['deadline'],finished_at=j['finished_at'])
    return d.ExportStatus(job=job,download_token=token_for(j,x,p.user_id) if active else None)

def create(s,p,grant,key,rid):
    u=synthetic_actor(s,p);clean_expired(s,p.user_id)
    if not isinstance(key,str) or not 16<=len(key)<=128 or not key.isascii():raise err(422,'VALIDATION_ERROR','Idempotency-Key가 필요합니다.')
    kd=c.digest('export-idem',key);rd=c.digest('export-request',grant)
    old=row(s,I,I.c.user_id==p.user_id,I.c.operation=='export',I.c.key_digest==kd)
    if old:
        if not hmac.compare_digest(old['request_digest'],rd) or old['expires_at']<=c.now():raise err(409,'IDEMPOTENCY_CONFLICT')
        return status(s,p,old['resource_id'])
    consume_grant(s,grant,'reauth:export_data',p.user_id,p.auth_version)
    raw=snapshot(s,u);jid=uuid4();now=c.now();exp=now+timedelta(minutes=5)
    s.execute(insert(J).values(id=jid,user_id=p.user_id,kind='privacy_export',request_id=rid,status='succeeded',deadline=exp,finished_at=now,created_at=now,updated_at=now))
    s.execute(insert(X).values(job_id=jid,family_id=p.family_id,auth_version=p.auth_version,ciphertext=encrypt(raw,aad(jid,p.user_id,p.family_id,p.auth_version)),expires_at=exp))
    s.execute(insert(I).values(id=uuid4(),user_id=p.user_id,operation='export',key_digest=kd,request_digest=rd,resource_id=jid,status='completed',expires_at=exp,created_at=now))
    return status(s,p,jid)

def download(s,p,token):
    synthetic_actor(s,p);clean_expired(s,p.user_id)
    try:jid=UUID(token.split('.')[0])
    except (ValueError,AttributeError):raise err(404,'NOT_FOUND','요청을 찾을 수 없습니다.') from None
    j=row(s,J,J.c.id==jid,J.c.user_id==p.user_id,J.c.kind=='privacy_export');x=row(s,X,X.c.job_id==jid,lock=True)
    if not j or not x or x['family_id']!=p.family_id or x['auth_version']!=p.auth_version or x['consumed_at'] is not None or x['expires_at']<=c.now() or not hmac.compare_digest(token_for(j,x,p.user_id),token):raise err(404,'NOT_FOUND','요청을 찾을 수 없습니다.')
    raw=decrypt(x['ciphertext'],aad(jid,p.user_id,p.family_id,p.auth_version));s.execute(update(X).where(X.c.job_id==jid).values(ciphertext=None,consumed_at=c.now()))
    return d.ExportData(archive_base64=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest())

def notification(s,p,token,register):
    synthetic_actor(s,p,require_consent=register)
    # Only explicitly synthetic tokens; no real FCM key or delivery path.
    if not re.fullmatch(r'test_[A-Za-z0-9_-]{24,128}',token):raise policy_block()
    kd=c.digest('notification',token);r=row(s,N,N.c.token_digest==kd,lock=True)
    if r and r['user_id']!=p.user_id:raise err(404,'NOT_FOUND','요청을 찾을 수 없습니다.')
    if not register:
        if r:s.execute(delete(N).where(N.c.id==r['id']))
        return
    now=c.now();cipher=encrypt(token.encode(),f'notification17:{p.user_id}'.encode())
    if r:s.execute(update(N).where(N.c.id==r['id']).values(token_ciphertext=cipher,revoked_at=None,last_seen_at=now))
    else:s.execute(insert(N).values(id=uuid4(),user_id=p.user_id,token_digest=kd,token_ciphertext=cipher,last_seen_at=now,created_at=now))


def clear_account_artifacts(s, uid):
    """Caller holds account lock. No network, no real push, no full account purge."""
    jobs=select(J.c.id).where(J.c.user_id==uid,J.c.kind=='privacy_export')
    s.execute(update(X).where(X.c.job_id.in_(jobs),X.c.consumed_at.is_(None)).values(ciphertext=None,consumed_at=c.now()))
    s.execute(delete(N).where(N.c.user_id==uid))
