"""Cryptographic primitives for auth. No token/secret logging."""
import base64, hashlib, hmac, secrets, struct, time, re
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .config import get_settings
from .errors import ServiceError

ISSUER='skylibrary-dev'; AUDIENCE='skylibrary-android'
PASSWORDS=PasswordHasher(time_cost=3,memory_cost=65536,parallelism=2,hash_len=32,salt_len=16,type=Type.ID)
DUMMY_HASH=PASSWORDS.hash(secrets.token_urlsafe(32))
def now(): return datetime.now(timezone.utc)
def opaque(): return secrets.token_urlsafe(32)
def key(purpose):
    raw=get_settings().auth_crypto_key.get_secret_value()
    if len(raw)<64: raise ServiceError(503,'SERVICE_UNAVAILABLE','인증 비밀키가 설정되지 않았습니다.')
    return hmac.digest(raw.encode(),purpose.encode(),'sha256')
def jwt_key():
    raw=get_settings().jwt_secret_key.get_secret_value()
    if len(raw)<64: raise ServiceError(503,'SERVICE_UNAVAILABLE','JWT 키가 설정되지 않았습니다.')
    return raw

def digest(purpose,value): return hmac.digest(key('digest:'+purpose),value.encode(),'sha256')
def hash_password(value): return PASSWORDS.hash(value)
def verify_password(value,encoded):
    if len(value)>128: return False
    try: return PASSWORDS.verify(encoded or DUMMY_HASH,value) and encoded is not None
    except (VerificationError,InvalidHashError): return False

def seal(value,aad):
    nonce=secrets.token_bytes(12)
    return nonce+AESGCM(key('mfa-encryption')).encrypt(nonce,value,aad.encode())
def unseal(value,aad): return AESGCM(key('mfa-encryption')).decrypt(value[:12],value[12:],aad.encode())
def new_seed(): return secrets.token_bytes(20)
def base32(seed): return base64.b32encode(seed).decode().rstrip('=')
def totp(seed,counter):
    mac=hmac.digest(seed,struct.pack('>Q',counter),'sha1'); offset=mac[-1]&15
    return f'{(struct.unpack_from(">I",mac,offset)[0]&0x7fffffff)%1000000:06d}'
def match_totp(seed,code,last=-1,clock=None):
    c=int(time.time() if clock is None else clock)//30
    for candidate in (c,c-1,c+1):
        if candidate>=0 and candidate>last and hmac.compare_digest(totp(seed,candidate),code): return candidate
    return None

def issue_access(user_id,family,version,mfa):
    t=now(); return jwt.encode({'iss':ISSUER,'aud':AUDIENCE,'sub':str(user_id),'sid':str(family),'ver':version,'mfa':mfa,'iat':t,'nbf':t,'exp':t+timedelta(minutes=15),'jti':str(uuid4()),'typ':'access'},jwt_key(),algorithm='HS256')
def decode_access(token):
    try:
        # Strict canonical compact JWS before library parsing (CVE-2026-102269).
        if not isinstance(token,str) or len(token)>4096: raise ValueError()
        parts=token.split('.')
        if len(parts)!=3: raise ValueError()
        for part in parts:
            if not re.fullmatch(r'[A-Za-z0-9_-]+',part): raise ValueError()
            raw=base64.urlsafe_b64decode(part+'='*(-len(part)%4))
            if base64.urlsafe_b64encode(raw).decode().rstrip('=')!=part: raise ValueError()
        if len(raw)!=32: raise ValueError() # HS256 signature only
        c=jwt.decode(token,jwt_key(),algorithms=['HS256'],issuer=ISSUER,audience=AUDIENCE,options={'require':['iss','aud','sub','sid','ver','mfa','iat','nbf','exp','jti','typ']})
        if c['typ']!='access' or type(c['ver']) is not int or type(c['mfa']) is not bool: raise ValueError()
        c['sub']=UUID(c['sub']); c['sid']=UUID(c['sid']); UUID(c['jti']); return c
    except jwt.ExpiredSignatureError: raise ServiceError(401,'TOKEN_EXPIRED','인증이 만료되었습니다.') from None
    except (jwt.PyJWTError,ValueError,TypeError): raise ServiceError(401,'INVALID_TOKEN','인증 정보가 올바르지 않습니다.') from None
