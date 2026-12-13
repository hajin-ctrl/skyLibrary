"""Public-provider snapshots in existing api_cache and integration_status tables.
Only fixed server-side keys; never store user locations or queries. Atomic replace.
"""
from datetime import timedelta
from sqlalchemy import select, delete
from sqlalchemy.dialects.postgresql import insert
from backend.app.core.db import transaction
from backend.app.core.config import get_settings
from backend.app.models.schema import TABLES as T
from .providers import NOW,SPECS,source,Unavailable
from backend.contracts import models as d

CACHE=T['api_cache']; STATUS=T['integration_status']

def reviewed(kind,cfg=None):
    cfg=cfg or get_settings();cfg.assert_development()
    return cfg.enable_integrations_test and kind in {v.strip() for v in cfg.live_reviewed_providers.split(',') if v.strip()}

def unavailable():return d.LiveMeta(freshness='unavailable',fetched_at=None,expires_at=None,observed_at=None,source=None)

def _key(kind,scope):
    # scope is fixed configuration (station UUID or global); never client query/location
    if kind not in SPECS or not (scope=='global' or (kind=='air' and len(scope)==36 and all(c in '0123456789abcdef-' for c in scope))):raise ValueError('invalid cache scope')
    return f'task12:{kind}:{scope}'

class SnapshotStore:
    def __init__(self,tx=transaction):self.tx=tx
    def save(self,kind,scope,rows,at):
        key=_key(kind,scope);payload={'rows':rows};expires=at+timedelta(seconds=SPECS[kind][4]);
        with self.tx() as s:
            q=insert(CACHE).values(cache_key=key,provider=kind,payload=payload,fetched_at=at,expires_at=expires)
            s.execute(q.on_conflict_do_update(index_elements=[CACHE.c.cache_key],set_={'payload':q.excluded.payload,'fetched_at':q.excluded.fetched_at,'expires_at':q.excluded.expires_at},where=CACHE.c.fetched_at<=at))
            self.mark(s,key,'ok',at)
    def mark(self,s,key,state,at):
        q=insert(STATUS).values(provider=key,status=state,last_attempt_at=at,last_success_at=at if state=='ok' else None,error_code=None if state=='ok' else 'UPSTREAM_UNAVAILABLE',updated_at=at)
        changes={'status':state,'last_attempt_at':at,'updated_at':at,'error_code':q.excluded.error_code}
        if state=='ok':changes['last_success_at']=at
        s.execute(q.on_conflict_do_update(index_elements=[STATUS.c.provider],set_=changes,where=(STATUS.c.last_attempt_at.is_(None)| (STATUS.c.last_attempt_at<=at))))
    def failed(self,kind,scope):
        with self.tx() as s:self.mark(s,_key(kind,scope),'degraded',NOW())
    def load(self,kind,scope='global'):
        if not reviewed(kind):return None,unavailable()
        key=_key(kind,scope)
        try:
            with self.tx() as s:
                r=s.execute(select(CACHE,STATUS.c.status.label('integration_state')).outerjoin(STATUS,STATUS.c.provider==CACHE.c.cache_key).where(CACHE.c.cache_key==key)).mappings().one_or_none()
            if not r:return None,unavailable()
            return classify(kind,r,NOW())
        except Exception:return None,unavailable()
    def purge(self):
        with self.tx() as s:
            s.execute(delete(CACHE).where(CACHE.c.cache_key.like('task12:%'),CACHE.c.fetched_at<NOW()-timedelta(days=3)))

def classify(kind,r,now):
    age=(now-r['fetched_at']).total_seconds()
    if age<0 or age>SPECS[kind][5]:return None,unavailable()
    rows=r['payload']['rows']
    if not isinstance(rows,list):return None,unavailable()
    fresh=now<r['expires_at'] and r['integration_state']=='ok'
    # An empty stale result must never be mistaken for no warnings.
    if not fresh and not rows:return None,unavailable()
    return rows,d.LiveMeta(freshness='fresh' if fresh else 'stale',fetched_at=r['fetched_at'],expires_at=r['expires_at'],observed_at=None,source=source(kind,r['fetched_at']))

class RedisBudget:
    """Distributed request quota per provider/day, conservative developer defaults.
    Redis failure denies upstream requests. No request content/coordinates in keys.
    """
    def __init__(self,client=None):
        if client is None:
            import redis
            url=get_settings().redis_url.get_secret_value()
            if not url:raise Unavailable('redis absent')
            client=redis.Redis.from_url(url,socket_connect_timeout=1,socket_timeout=1)
        self.client=client
    def __call__(self,kind):
        cfg=get_settings(); limit=cfg.live_daily_request_limit
        if not 1<=limit<=100000:raise Unavailable('quota configuration')
        from .providers import KST
        key='task12:quota:'+kind+':'+NOW().astimezone(KST).date().isoformat()
        n=self.client.eval("local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],172800) end; return n",1,key)
        if n>limit:raise Unavailable('quota exhausted')
    def lock(self,kind):return self.client.lock('task12:refresh:'+kind,timeout=3600,blocking=False)
