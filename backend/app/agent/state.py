"""Encrypted, expiring state in Redis; optimistic CAS, no plaintext payload in broker.
Single state key per session scope; no cross-session history. No production data permitted.
"""
import json, secrets, hmac
from hashlib import sha256
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from backend.app.core.config import get_settings
from backend.app.core.errors import ServiceError

TTL=900
EPOCH_KEY='skylibrary:task16:state-epoch'

def invalidate_namespace(client=None):
    """Logical invalidation of temporary encrypted state; no broad Redis key scan/deletion."""
    if client is None:
        import redis
        url=get_settings().redis_url.get_secret_value()
        if not url:raise RuntimeError('redis absent')
        client=redis.Redis.from_url(url,socket_connect_timeout=1,socket_timeout=1)
    # Fresh random namespace prevents resurrection even if outbox replay is out of order.
    if not client.set(EPOCH_KEY,secrets.token_hex(32)):raise RuntimeError('redis invalidation failed')

class StateConflict(Exception): pass
class RedisState:
    def __init__(self,client=None,key=None,*,managed=None):
        self.managed=(client is None) if managed is None else managed
        cfg=get_settings(); secret=cfg.auth_crypto_key.get_secret_value()
        if key is None and len(secret)<64: raise ServiceError(503,'SERVICE_UNAVAILABLE','임시 상태 키가 없습니다.')
        self.key=key or hmac.digest(secret.encode(),b'task11-state-v1','sha256')
        if client is None:
            try: import redis
            except ImportError: raise ServiceError(503,'UPSTREAM_UNAVAILABLE','임시 상태 모듈을 이용할 수 없습니다.',True) from None
            url=cfg.redis_url.get_secret_value()
            if not url: raise ServiceError(503,'UPSTREAM_UNAVAILABLE','임시 상태를 이용할 수 없습니다.',True)
            client=redis.Redis.from_url(url,socket_connect_timeout=1,socket_timeout=1,decode_responses=False)
        self.client=client
    def name(self,scope):
        epoch=b'0'
        if self.managed:
            try:epoch=self.client.get(EPOCH_KEY) or b'0'
            except Exception:raise ServiceError(503,'UPSTREAM_UNAVAILABLE','임시 상태를 이용할 수 없습니다.',True) from None
            if isinstance(epoch,str):epoch=epoch.encode()
            if not isinstance(epoch,bytes) or len(epoch) not in (1,64):raise ServiceError(503,'UPSTREAM_UNAVAILABLE','임시 상태를 이용할 수 없습니다.',True)
        return 'skylibrary:task11:'+hmac.digest(self.key,epoch+b':'+scope.encode(),'sha256').hex()
    def encode(self,key,data):
        raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()
        if len(raw)>262144: raise ServiceError(429,'QUEUE_FULL','임시 상태 용량을 초과했습니다.')
        nonce=secrets.token_bytes(12); return nonce+AESGCM(self.key).encrypt(nonce,raw,key.encode())
    def decode(self,key,value): return json.loads(AESGCM(self.key).decrypt(value[:12],value[12:],key.encode())) if value else None
    def read(self,scope):
        key=self.name(scope)
        try:return self.decode(key,self.client.get(key))
        except Exception:raise ServiceError(503,'UPSTREAM_UNAVAILABLE','임시 상태를 이용할 수 없습니다.',True) from None
    def change(self,scope,fn,*,create=False):
        key=self.name(scope)
        # fn only mutates local copy; never perform external I/O inside a retried transaction.
        for _ in range(4):
            with self.client.pipeline() as pipe:
                try:
                    pipe.watch(key); old=pipe.get(key); ttl=pipe.ttl(key)
                    if old is None and not create: raise ServiceError(404,'NOT_FOUND','임시 상태를 찾을 수 없습니다.')
                    if old is not None and ttl<=0: raise ServiceError(409,'SESSION_EXPIRED','세션이 만료되었습니다.')
                    data=self.decode(key,old) if old else {}; result=fn(data)
                    pipe.multi();pipe.set(key,self.encode(key,data),ex=min(TTL,ttl) if old else TTL);pipe.execute(); return result
                except Exception as e:
                    if isinstance(e,ServiceError):raise
                    if e.__class__.__name__!='WatchError':raise ServiceError(503,'UPSTREAM_UNAVAILABLE','임시 상태를 이용할 수 없습니다.',True) from None
        raise StateConflict()
    def delete(self,scope): self.client.delete(self.name(scope))
