"""Auth service for isolated development only. All state changes own transactions.
PostgreSQL row locks serialize user/family mutations; invalid attempts commit before errors.
"""
from datetime import timedelta
from uuid import uuid4, UUID
from urllib.parse import quote
import hmac, secrets
from sqlalchemy import select, insert, update, delete, func, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from backend.app.core import auth_crypto as c
from backend.app.core.config import get_settings
from backend.app.core.db import transaction
from backend.app.core.errors import ServiceError
from backend.app.models.schema import TABLES as T
from backend.app.models.auth_runtime import challenges as C, rate_limits as R, sessions as S, mfa_counters as M
from backend.contracts import models as d
from .auth_mail import send_mail

U=T['users']; UR=T['user_roles']; E=T['email_verifications']; F=T['refresh_tokens']; P=T['password_reset_tokens']; A=T['admin_mfa_credentials']; I=T['admin_invites']; V=T['policy_versions']; CO=T['user_consents']; US=T['user_settings']; D=T['deletion_requests']; AUD=T['audit_logs']
ADMIN_ROLES={'CONTENT_EDITOR','CONTENT_REVIEWER','ADMIN','SUPER_ADMIN'}
def err(status=401,code='INVALID_CREDENTIALS',message='인증 정보를 확인하세요.',retry=False): return ServiceError(status,code,message,retry)
def denied(): return err(403,'FORBIDDEN','접근 권한이 없습니다.')
def policy_block(): return err(403,'POLICY_BLOCKED','개발용 인증 기능 또는 개인정보 처리가 허용되지 않았습니다.')
def normalize(value): return value.strip().lower()
def gate():
    settings=get_settings(); settings.assert_development()
    if not settings.enable_auth_test: raise policy_block()
    c.key('check'); c.jwt_key()
def allow_email(email):
    return normalize(email) in {normalize(x) for x in get_settings().auth_test_email_allowlist.split(',') if x.strip()}
def rate(scope, identity, limit=10, seconds=300):
    # Separate committed transaction: unsuccessful authentication still consumes budget.
    t=c.now(); bucket=int(t.timestamp())//seconds
    key=c.digest('rate',scope+'|'+identity)
    with transaction() as s:
        q=pg_insert(R).values(key_digest=key,bucket=bucket,count=1,expires_at=t+timedelta(seconds=seconds*2))
        n=s.execute(q.on_conflict_do_update(index_elements=[R.c.key_digest,R.c.bucket],set_={'count':R.c.count+1}).returning(R.c.count)).scalar_one()
    if n>limit: raise err(429,'RATE_LIMITED','잠시 후 다시 시도하세요.',True)
def row(s,t,*conds,lock=False):
    q=select(t).where(*conds)
    if lock: q=q.with_for_update()
    return s.execute(q).mappings().first()
def roles(s,uid): return frozenset(s.execute(select(UR.c.role_code).where(UR.c.user_id==uid)).scalars())
def user_row(s,uid,lock=True):
    u=row(s,U,U.c.id==uid,lock=lock)
    if not u or u['status']!='active' or not u['email_verified_at'] or not allow_email(u['email']): raise err(401,'INVALID_TOKEN')
    return u
def dto(s,u): return d.User(id=u['id'],username=u['username'],display_name=u['display_name'],email=u['email'],roles=sorted(roles(s,u['id'])),status=u['status'],created_at=u['created_at'])
def active_credential(s,uid): return row(s,A,A.c.user_id==uid,A.c.method=='totp',A.c.revoked_at.is_(None),lock=True)
def revoke(s,uid,family=None,bump=False):
    cond=[F.c.user_id==uid]; conds=[S.c.user_id==uid]
    if family is not None: cond.append(F.c.family_id==family); conds.append(S.c.family_id==family)
    s.execute(update(F).where(*cond,F.c.revoked_at.is_(None)).values(revoked_at=c.now())); s.execute(delete(S).where(*conds))
    if bump:
        s.execute(update(U).where(U.c.id==uid).values(auth_version=U.c.auth_version+1,updated_at=c.now()))
        s.execute(delete(C).where(C.c.user_id==uid))
def create_family(s,u,mfa,family=None,parent=None,expiry=None):
    t=c.now(); uid=u['id']; raw=c.opaque(); expires=expiry or t+timedelta(days=14)
    if family is None:
        family=uuid4(); s.execute(insert(S).values(family_id=family,user_id=uid,auth_version=u['auth_version'],mfa_verified=mfa,expires_at=expires))
    s.execute(insert(F).values(id=uuid4(),user_id=uid,family_id=family,token_digest=c.digest('refresh',raw),parent_id=parent,created_at=t,expires_at=expires))
    return d.TokenPair(access_token=c.issue_access(uid,family,u['auth_version'],mfa),refresh_token=raw,expires_in=900)
def challenge(s,kind,uid=None,version=None,email_id=None,raw=None,payload=None,ttl=300,id=None):
    id=id or uuid4(); s.execute(insert(C).values(id=id,kind=kind,user_id=uid,auth_version=version,email_challenge_id=email_id,digest=c.digest(kind,raw) if raw else None,encrypted_payload=payload,attempts=0,expires_at=c.now()+timedelta(seconds=ttl))); return id
def valid(ch): return ch and ch['used_at'] is None and ch['expires_at']>c.now() and ch['attempts']<5
def use(s,ch): s.execute(update(C).where(C.c.id==ch['id']).values(used_at=c.now(),encrypted_payload=None))
def attempt(s,ch): s.execute(update(C).where(C.c.id==ch['id']).values(attempts=C.c.attempts+1))
def consume_grant(s,raw,kind,uid=None,version=None):
    ch=row(s,C,C.c.digest==c.digest(kind,raw),C.c.kind==kind,lock=True)
    if not valid(ch) or ch['user_id']!=uid or ch['auth_version']!=version: raise err(401,'INVALID_TOKEN')
    use(s,ch); return ch
def audit(s,actor,action,target,request_id): s.execute(insert(AUD).values(id=uuid4(),actor_id=actor,action=action,target_type='user',target_id=target,outcome='success',request_id=request_id))
def super_lock(s): s.execute(text('SELECT pg_advisory_xact_lock(704071)'))
def protect_last_super(s,uid):
    if 'SUPER_ADMIN' in roles(s,uid):
        count=s.execute(select(func.count()).select_from(UR.join(U,UR.c.user_id==U.c.id)).where(UR.c.role_code=='SUPER_ADMIN',U.c.status=='active')).scalar_one()
        if count<=1: raise denied()
def verify_mfa(s,uid,code):
    a=active_credential(s,uid)
    if not a: return False
    state=row(s,M,M.c.credential_id==a['id'],lock=True)
    counter=c.match_totp(c.unseal(a['encrypted_secret'],str(uid)),code,state['last_counter'] if state else -1)
    if counter is None: return False
    if state: s.execute(update(M).where(M.c.credential_id==a['id']).values(last_counter=counter))
    else: s.execute(insert(M).values(credential_id=a['id'],last_counter=counter))
    return True

class AuthService:
    def policies(self):
        with transaction() as s:
            return [d.Policy(id=x['id'],policy_type=x['policy_type'],version=x['version'],document_url=x['document_uri'],effective_at=x['effective_at']) for x in s.execute(select(V).where(V.c.effective_at<=c.now()).order_by(V.c.effective_at.desc())).mappings()]
    def check_id(self,name):
        with transaction() as s: return d.Availability(available=not bool(row(s,U,func.lower(U.c.username)==normalize(name))))
    def send_email(self,p,actor=None):
        email=normalize(p.email); uid=actor.user_id if actor else None; version=actor.auth_version if actor else None
        if p.purpose=='change_email' and not actor: raise err(401,'AUTH_REQUIRED')
        if p.purpose=='register' and actor: uid=version=None
        rate('email_send',email,3,300)
        if not allow_email(email): raise policy_block()
        code=f'{secrets.randbelow(1000000):06d}'; eid=uuid4(); t=c.now()
        with transaction() as s:
            if uid: user_row(s,uid)
            s.execute(insert(E).values(id=eid,email_normalized=email,purpose=p.purpose,code_digest=c.digest('otp',str(eid)+code),created_at=t,expires_at=t+timedelta(minutes=5),attempt_count=0))
            challenge(s,'email_binding',uid,version,email_id=eid,id=eid)
        try: send_mail(email,'SkyLibrary 개발용 이메일 확인',f'인증번호: {code}\n5분 이내에 입력하세요. 요청하지 않았다면 무시하세요.')
        except ServiceError:
            with transaction() as s: s.execute(update(E).where(E.c.id==eid).values(consumed_at=c.now()))
            raise
        return d.Challenge(challenge_id=eid,expires_in=300)
    def verify_email(self,p):
        raw=None
        with transaction() as s:
            e=row(s,E,E.c.id==p.challenge_id,lock=True); b=row(s,C,C.c.id==p.challenge_id,lock=True)
            if e and valid(b) and e['consumed_at'] is None and e['verified_at'] is None and e['expires_at']>c.now() and e['attempt_count']<5:
                s.execute(update(E).where(E.c.id==e['id']).values(attempt_count=E.c.attempt_count+1))
                if hmac.compare_digest(e['code_digest'],c.digest('otp',str(e['id'])+p.code)):
                    raw=c.opaque(); s.execute(update(E).where(E.c.id==e['id']).values(verified_at=c.now())); use(s,b)
                    challenge(s,'email_grant',b['user_id'],b['auth_version'],email_id=e['id'],raw=raw,ttl=300)
        if not raw: raise err()
        return d.VerificationGrant(verification_grant=raw,expires_in=300)
    def email_grant(self,s,raw,email,purpose,uid=None,version=None):
        g=consume_grant(s,raw,'email_grant',uid,version); e=row(s,E,E.c.id==g['email_challenge_id'],lock=True)
        if not e or e['consumed_at'] or not e['verified_at'] or e['email_normalized']!=email or e['purpose']!=purpose: raise err(401,'INVALID_TOKEN')
        s.execute(update(E).where(E.c.id==e['id']).values(consumed_at=c.now()))
    def register(self,p):
        email=normalize(p.email)
        if not allow_email(email): raise policy_block()
        try: required={UUID(x.strip()) for x in get_settings().auth_test_policy_ids.split(',') if x.strip()}
        except ValueError: raise policy_block() from None
        if not required or {x.policy_version_id for x in p.consents if x.decision=='accepted'}!=required or len(p.consents)!=len(required): raise policy_block()
        hashed=c.hash_password(p.password); uid=uuid4(); t=c.now()
        with transaction() as s:
            for pid in required:
                if not row(s,V,V.c.id==pid,V.c.effective_at<=t): raise policy_block()
            self.email_grant(s,p.verification_grant,email,'register')
            if row(s,U,(func.lower(U.c.username)==normalize(p.username)) | (func.lower(U.c.email)==email)): raise err(409,'DUPLICATE_ACCOUNT','계정을 생성할 수 없습니다.')
            s.execute(insert(U).values(id=uid,username=normalize(p.username),email=email,display_name=p.display_name,password_hash=hashed,status='active',email_verified_at=t,auth_version=0,created_at=t,updated_at=t))
            s.execute(insert(UR).values(user_id=uid,role_code='USER',granted_at=t)); s.execute(insert(US).values(user_id=uid,notifications_enabled=False,save_ai_history=False,updated_at=t))
            for pid in required: s.execute(insert(CO).values(id=uuid4(),user_id=uid,policy_version_id=pid,decision='accepted',legal_basis_code='development_test_only',created_at=t))
            return dto(s,row(s,U,U.c.id==uid))
    def login(self,p):
        name=normalize(p.username); rate('login',name,5,300)
        with transaction() as s:
            u=row(s,U,func.lower(U.c.username)==name,lock=True)
            ok=c.verify_password(p.password,u['password_hash'] if u else None)
            if not ok or not u or u['status']!='active' or not u['email_verified_at'] or not allow_email(u['email']): raise err()
            rs=roles(s,u['id'])
            if ADMIN_ROLES & rs and active_credential(s,u['id']):
                cid=challenge(s,'mfa_login',u['id'],u['auth_version']); return d.LoginResult(mfa_challenge=d.Challenge(challenge_id=cid,expires_in=300))
            # Enrolled privileged accounts always require MFA; pending enrollment token is USER-only.
            return d.LoginResult(tokens=create_family(s,u,False))
    def mfa_login(self,p):
        result=None
        with transaction() as s:
            initial=row(s,C,C.c.id==p.challenge_id,C.c.kind=='mfa_login')
            if initial and initial['user_id']:
                u=user_row(s,initial['user_id']); ch=row(s,C,C.c.id==p.challenge_id,lock=True)
                if valid(ch) and ch['auth_version']==u['auth_version']:
                    attempt(s,ch)
                    if verify_mfa(s,u['id'],p.code): use(s,ch); result=create_family(s,u,True)
        if not result: raise err()
        return result
    def refresh(self,raw):
        result=None
        with transaction() as s:
            digest=c.digest('refresh',raw); initial=row(s,F,F.c.token_digest==digest)
            if initial:
                u=user_row(s,initial['user_id']); f=row(s,F,F.c.id==initial['id'],lock=True); st=row(s,S,S.c.family_id==f['family_id'],lock=True)
                if f['used_at'] or f['revoked_at']:
                    revoke(s,u['id'],f['family_id'])
                elif st and f['expires_at']>c.now()+timedelta(seconds=1) and st['expires_at']>c.now() and st['auth_version']==u['auth_version']:
                    s.execute(update(F).where(F.c.id==f['id']).values(used_at=c.now())); result=create_family(s,u,st['mfa_verified'],f['family_id'],f['id'],st['expires_at'])
        if not result: raise err(401,'INVALID_TOKEN')
        return result
    def principal(self,token):
        from backend.app.core.access import Principal
        claims=c.decode_access(token)
        with transaction() as s:
            u=user_row(s,claims['sub'],lock=False); st=row(s,S,S.c.family_id==claims['sid'],S.c.user_id==u['id'])
            if not st or st['expires_at']<=c.now() or st['auth_version']!=u['auth_version'] or claims['ver']!=u['auth_version'] or claims['mfa']!=st['mfa_verified']: raise err(401,'INVALID_TOKEN')
            rs=roles(s,u['id']); mfa=bool(st['mfa_verified'])
            if not mfa: rs=rs-ADMIN_ROLES
            return Principal(u['id'],rs,True,mfa,claims['sid'],u['auth_version'])
    def locked_actor(self,s,p):
        u=user_row(s,p.user_id); st=row(s,S,S.c.family_id==p.family_id,S.c.user_id==p.user_id)
        if not st or st['expires_at']<=c.now() or st['auth_version']!=u['auth_version'] or p.auth_version!=u['auth_version'] or st['mfa_verified']!=p.mfa_verified: raise err(401,'INVALID_TOKEN')
        return u
    def logout(self,p,raw):
        with transaction() as s:
            self.locked_actor(s,p); f=row(s,F,F.c.token_digest==c.digest('refresh',raw),F.c.user_id==p.user_id,F.c.family_id==p.family_id,lock=True)
            if not f: raise err(401,'INVALID_TOKEN')
            revoke(s,p.user_id,p.family_id)
    def forgot(self,email):
        email=normalize(email); rate('forgot',email,3,900); raw=None
        if allow_email(email):
            with transaction() as s:
                u=row(s,U,func.lower(U.c.email)==email,lock=True)
                if u and u['status']=='active' and u['email_verified_at']:
                    t=c.now(); raw=c.opaque(); s.execute(update(P).where(P.c.user_id==u['id'],P.c.consumed_at.is_(None)).values(consumed_at=t)); s.execute(insert(P).values(id=uuid4(),user_id=u['id'],token_digest=c.digest('reset',raw),created_at=t,expires_at=t+timedelta(minutes=15)))
            if raw:
                try: send_mail(email,'SkyLibrary 개발용 비밀번호 재설정',f'재설정 토큰: {raw}\n15분 이내 앱에서 입력하세요.')
                except ServiceError:
                    with transaction() as s: s.execute(update(P).where(P.c.token_digest==c.digest('reset',raw)).values(consumed_at=c.now()))
        return d.Ack()
    def set_password(self,s,uid,hashed):
        s.execute(update(U).where(U.c.id==uid).values(password_hash=hashed,updated_at=c.now())); s.execute(update(P).where(P.c.user_id==uid,P.c.consumed_at.is_(None)).values(consumed_at=c.now())); revoke(s,uid,bump=True)
    def reset(self,p):
        hashed=c.hash_password(p.new_password)
        with transaction() as s:
            r=row(s,P,P.c.token_digest==c.digest('reset',p.reset_token))
            if not r: raise err(401,'INVALID_TOKEN')
            u=user_row(s,r['user_id']); r=row(s,P,P.c.id==r['id'],lock=True)
            if r['consumed_at'] or r['expires_at']<=c.now(): raise err(401,'INVALID_TOKEN')
            self.set_password(s,u['id'],hashed)
    def change_password(self,p,body):
        with transaction() as s:
            u=self.locked_actor(s,p)
            if not c.verify_password(body.current_password,u['password_hash']): raise err()
            self.set_password(s,p.user_id,c.hash_password(body.new_password))
    def reauth(self,p,body):
        with transaction() as s:
            u=self.locked_actor(s,p); rs=roles(s,u['id'])
            if not c.verify_password(body.password,u['password_hash']): raise err()
            if ADMIN_ROLES & rs and active_credential(s,u['id']) and (not p.mfa_verified or not body.mfa_code or not verify_mfa(s,u['id'],body.mfa_code)): raise err(401,'MFA_REQUIRED')
            raw=c.opaque(); challenge(s,'reauth:'+body.action,u['id'],u['auth_version'],raw=raw)
            return d.ReauthGrant(reauth_token=raw,action=body.action,expires_in=300)
    def me(self,p):
        with transaction() as s: return dto(s,self.locked_actor(s,p))
    def patch_me(self,p,body):
        with transaction() as s:
            u=self.locked_actor(s,p); vals={'updated_at':c.now()}
            if body.display_name is not None: vals['display_name']=body.display_name
            if body.email is not None:
                email=normalize(body.email)
                if not allow_email(email): raise policy_block()
                self.email_grant(s,body.verification_grant,email,'change_email',p.user_id,p.auth_version)
                vals.update(email=email,email_verified_at=c.now()); revoke(s,p.user_id,bump=True)
            s.execute(update(U).where(U.c.id==p.user_id).values(**vals)); return dto(s,row(s,U,U.c.id==p.user_id))
    def settings(self,p,body=None):
        with transaction() as s:
            self.locked_actor(s,p)
            if body:
                vals=body.model_dump(exclude_unset=True)
                if vals.get('save_ai_history') or vals.get('notifications_enabled'): raise policy_block()
                for k in ('notifications_enabled','save_ai_history'):
                    if k in vals and vals[k] is None: raise err(422,'VALIDATION_ERROR','설정을 확인하세요.')
                if vals: s.execute(update(US).where(US.c.user_id==p.user_id).values(**vals,updated_at=c.now()))
            x=row(s,US,US.c.user_id==p.user_id); return d.Settings(grade_code=x['grade_code'],notifications_enabled=x['notifications_enabled'],save_ai_history=x['save_ai_history']) if x else d.Settings()
    def deletion(self,p,raw,idem):
        if not idem or not 16<=len(idem)<=128 or not idem.isascii(): raise err(422,'VALIDATION_ERROR','Idempotency-Key가 필요합니다.')
        with transaction() as s:
            super_lock(s); u=self.locked_actor(s,p); protect_last_super(s,p.user_id); consume_grant(s,raw,'reauth:delete_account',p.user_id,p.auth_version)
            return self.disable_for_deletion(s,u)
    def disable_for_deletion(self,s,u):
        uid=u['id']; rid=uuid4(); receipt=c.opaque(); t=c.now()
        s.execute(update(U).where(U.c.id==uid).values(status='deleting',updated_at=t)); revoke(s,uid,bump=True)
        from backend.app.services.privacy import clear_account_artifacts
        clear_account_artifacts(s,uid)
        s.execute(insert(D).values(id=rid,user_id=uid,subject_digest=c.digest('delete_receipt',receipt),status='pending',created_at=t,expires_at=t+timedelta(days=30)))
        return d.DeletionReceipt(id=rid,status='pending',receipt_token=receipt)
    def deletion_status(self,raw):
        with transaction() as s:
            r=row(s,D,D.c.subject_digest==c.digest('delete_receipt',raw),D.c.expires_at>c.now())
            if not r: raise err(404,'NOT_FOUND','요청을 찾을 수 없습니다.')
            return d.DeletionStatus(id=r['id'],status=r['status'],completed_at=r['completed_at'])
    def consent(self,p,body):
        with transaction() as s:
            super_lock(s); u=self.locked_actor(s,p)
            if not row(s,V,V.c.id==body.policy_version_id,V.c.effective_at<=c.now()): raise err(404,'NOT_FOUND','정책을 찾을 수 없습니다.')
            s.execute(insert(CO).values(id=uuid4(),user_id=p.user_id,policy_version_id=body.policy_version_id,decision=body.decision,legal_basis_code='development_test_only',created_at=c.now()))
            if body.decision=='withdrawn':
                protect_last_super(s,p.user_id); self.disable_for_deletion(s,u)
    def invite_create(self,p,body,raw,request_id):
        if body.role not in ADMIN_ROLES-{'SUPER_ADMIN'}: raise denied()
        with transaction() as s:
            super_lock(s); self.locked_actor(s,p); consume_grant(s,raw,'reauth:create_invite',p.user_id,p.auth_version)
            code=c.opaque(); iid=uuid4(); t=c.now(); exp=t+timedelta(seconds=body.expires_in)
            s.execute(insert(I).values(id=iid,code_digest=c.digest('invite',code),role_code=body.role,created_by=p.user_id,created_at=t,expires_at=exp)); audit(s,p.user_id,'invite_create',iid,request_id); return d.Invite(id=iid,code=code,expires_at=exp)
    def invite_accept(self,p,code,request_id):
        with transaction() as s:
            super_lock(s); self.locked_actor(s,p); i=row(s,I,I.c.code_digest==c.digest('invite',code),lock=True)
            if not i or i['used_at'] or i['expires_at']<=c.now() or i['role_code'] not in ADMIN_ROLES-{'SUPER_ADMIN'}: raise err(401,'INVALID_TOKEN')
            issuer=row(s,U,U.c.id==i['created_by'])
            if not issuer or issuer['status']!='active' or 'SUPER_ADMIN' not in roles(s,issuer['id']): raise denied()
            if i['role_code'] not in roles(s,p.user_id): s.execute(insert(UR).values(user_id=p.user_id,role_code=i['role_code'],granted_by=i['created_by'],granted_at=c.now()))
            s.execute(update(I).where(I.c.id==i['id']).values(used_by=p.user_id,used_at=c.now())); revoke(s,p.user_id,bump=True); audit(s,p.user_id,'invite_accept',p.user_id,request_id)
    def mfa_setup(self,p,raw):
        with transaction() as s:
            u=self.locked_actor(s,p)
            if not ADMIN_ROLES & roles(s,p.user_id) or active_credential(s,p.user_id): raise denied()
            consume_grant(s,raw,'reauth:mfa_setup',p.user_id,p.auth_version)
            s.execute(delete(C).where(C.c.user_id==p.user_id,C.c.kind=='mfa_setup'))
            seed=c.new_seed(); cid=uuid4(); challenge(s,'mfa_setup',p.user_id,p.auth_version,payload=c.seal(seed,str(cid)),id=cid)
            uri=f'otpauth://totp/SkyLibrary:{quote(u["username"])}?secret={c.base32(seed)}&issuer=SkyLibrary&algorithm=SHA1&digits=6&period=30'
            return d.MFASetup(challenge_id=cid,provisioning_uri=uri,expires_in=300)
    def mfa_confirm(self,p,body):
        ok=False
        with transaction() as s:
            self.locked_actor(s,p); ch=row(s,C,C.c.id==body.challenge_id,C.c.kind=='mfa_setup',C.c.user_id==p.user_id,lock=True)
            if valid(ch) and ch['auth_version']==p.auth_version and not active_credential(s,p.user_id):
                attempt(s,ch); seed=c.unseal(ch['encrypted_payload'],str(ch['id'])); counter=c.match_totp(seed,body.code)
                if counter is not None:
                    aid=uuid4(); s.execute(insert(A).values(id=aid,user_id=p.user_id,method='totp',credential_id=secrets.token_bytes(32),encrypted_secret=c.seal(seed,str(p.user_id)),created_at=c.now())); s.execute(insert(M).values(credential_id=aid,last_counter=counter)); use(s,ch); revoke(s,p.user_id,bump=True); ok=True
        if not ok: raise err()
    def admin_patch(self,p,uid,body,request_id):
        with transaction() as s:
            super_lock(s); self.locked_actor(s,p)
            if uid==p.user_id: raise denied()
            target=row(s,U,U.c.id==uid,lock=True)
            if not target: raise err(404,'NOT_FOUND','계정을 찾을 수 없습니다.')
            target_roles=roles(s,uid)
            if target['status']=='deleting' or 'SUPER_ADMIN' in target_roles or ('ADMIN' in target_roles and 'SUPER_ADMIN' not in p.roles): raise denied()
            if body.status=='active' and (not target['email_verified_at'] or not allow_email(target['email'])): raise denied()
            s.execute(update(U).where(U.c.id==uid).values(status=body.status,updated_at=c.now())); revoke(s,uid,bump=True)
            if body.status=='disabled':
                from backend.app.services.privacy import clear_account_artifacts
                clear_account_artifacts(s,uid)
            audit(s,p.user_id,'admin_status',uid,request_id); return dto(s,row(s,U,U.c.id==uid))
    def admin_roles(self,p,uid,body,raw,request_id):
        new=set(body.roles)
        if uid==p.user_id or 'USER' not in new or 'SUPER_ADMIN' in new: raise denied()
        with transaction() as s:
            super_lock(s); self.locked_actor(s,p); consume_grant(s,raw,'reauth:change_roles',p.user_id,p.auth_version)
            u=user_row(s,uid); protect_last_super(s,uid)
            if 'SUPER_ADMIN' in roles(s,uid): raise denied()
            s.execute(delete(UR).where(UR.c.user_id==uid)); s.execute(insert(UR),[dict(user_id=uid,role_code=r,granted_by=p.user_id,granted_at=c.now()) for r in new]); revoke(s,uid,bump=True); audit(s,p.user_id,'admin_roles',uid,request_id); return dto(s,u)
    def admin_users(self,p,limit,cursor,q,request_id):
        import base64,json
        cursor_scope=str(p.user_id)+'|'+(q or '')
        start=None
        if cursor:
            try:
                data,sig=cursor.split('.'); expected=c.digest('admin_cursor',cursor_scope+'|'+data).hex()
                if not hmac.compare_digest(sig,expected): raise ValueError()
                obj=json.loads(base64.urlsafe_b64decode(data+'='*(-len(data)%4)))
                if obj['exp']<c.now().timestamp(): raise ValueError()
                start=UUID(obj['id'])
            except (ValueError,KeyError,TypeError): raise err(422,'VALIDATION_ERROR','페이지 정보를 확인하세요.') from None
        with transaction() as s:
            self.locked_actor(s,p); query=select(U)
            if start: query=query.where(U.c.id>start)
            if q: query=query.where(U.c.username.icontains(q,autoescape=True))
            rows=s.execute(query.order_by(U.c.id).limit(limit+1)).mappings().all()
            items=[dto(s,x) for x in rows[:limit]]; next_cursor=None
            if len(rows)>limit:
                payload=base64.urlsafe_b64encode(json.dumps({'id':str(rows[limit-1]['id']),'exp':int(c.now().timestamp())+300}).encode()).decode().rstrip('=')
                next_cursor=payload+'.'+c.digest('admin_cursor',cursor_scope+'|'+payload).hex()
            audit(s,p.user_id,'admin_users_list',None,request_id)
            return {'items':items,'next_cursor':next_cursor}
