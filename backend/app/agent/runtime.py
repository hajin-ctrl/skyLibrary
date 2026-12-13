"""Isolated development job and conversation service; expiring encrypted Redis state.
No durable transcript until policy/outbox/retention work is completed. All calls owner-bound.
"""
from datetime import datetime,timezone,timedelta
from uuid import UUID,uuid4
import hashlib,json,secrets
from sqlalchemy import select
from backend.app.core.config import get_settings
from backend.app.core.db import transaction
from backend.app.core.errors import ServiceError
from backend.app.core.access import Principal
from backend.app.services.auth import AuthService,gate,rate,roles
from backend.app.models.schema import TABLES as T
from backend.app.agent.state import RedisState,StateConflict
from backend.app.agent.graph import AgentGraph,route,fallback
from backend.app.agent.emergency import load_protocol
from backend.app.agent.ollama import OllamaChat
from backend.app.agent.tools import Dispatcher,handlers
from backend.app.rag.embedding import OllamaEmbedding
from backend.app.rag.service import EducationRetrieval,validate_citations
from backend.app.rag.store import RagStore
from backend.app.services.learning import LearningService
from backend.app.repositories.learning import LearningRepository
from zoneinfo import ZoneInfo
from backend.contracts import models as d

NOW=lambda:datetime.now(timezone.utc)
def stamp():return NOW().isoformat()
def dt(x):return datetime.fromisoformat(x)
def fail(status,code,msg='요청을 처리할 수 없습니다.',retry=False):return ServiceError(status,code,msg,retry)
def missing():return fail(404,'NOT_FOUND')
def ai_gate():
    cfg=get_settings();cfg.assert_development();gate()
    if not cfg.enable_ai_test:raise fail(403,'POLICY_BLOCKED','개발용 AI 기능이 비활성화되어 있습니다.')
def scope(p):return f'actor:{p.user_id}:{p.family_id}:{p.auth_version}'
def actor_check(p,history=False):
    ai_gate()
    with transaction() as s:
        AuthService().locked_actor(s,p)
        if 'USER' not in roles(s,p.user_id): raise fail(403,'FORBIDDEN')
        if history:
            V=T['policy_versions'];C=T['user_consents']
            policy=s.execute(select(V.c.id).where(V.c.policy_type=='ai_history',V.c.effective_at<=NOW()).order_by(V.c.effective_at.desc(),V.c.id.desc()).limit(1)).scalar_one_or_none()
            if not policy or s.execute(select(C.c.decision).where(C.c.user_id==p.user_id,C.c.policy_version_id==policy).order_by(C.c.created_at.desc(),C.c.id.desc()).limit(1)).scalar_one_or_none()!='accepted':raise fail(403,'POLICY_BLOCKED','대화 기록 처리 동의가 필요합니다.')

def changes(store,p,fn,create=False):
    try:return store.change(scope(p),fn,create=create)
    except StateConflict:raise fail(409,'REVISION_CONFLICT','상태를 다시 조회하세요.') from None

def job_dto(j):
    return d.AIJob(id=UUID(j['id']),kind='ai_chat',status=j['status'],deadline=dt(j['deadline']),error_code=j.get('error_code'),finished_at=dt(j['finished_at']) if j.get('finished_at') else None,result=d.ChatResult.model_validate_json(json.dumps(j['result'])) if j.get('result') else None)
def conv_dto(c):return d.Conversation(id=UUID(c['id']),title=c['title'],mode=c['mode'],expires_at=dt(c['expires_at']),updated_at=dt(c['updated_at']))
def expire(state):
    now=NOW()
    state.setdefault('scope_expires_at',(now+timedelta(minutes=15)).isoformat())
    for j in state.get('jobs',{}).values():
        if j['status'] in ('queued','running') and dt(j['deadline'])<=now:
            j.update(status='expired',finished_at=stamp(),error_code='SERVICE_UNAVAILABLE');j.pop('payload',None);j.pop('context',None)
    for cid in list(state.get('convs',{})):
        if dt(state['convs'][cid]['expires_at'])<=now: del state['convs'][cid]
    for cid in list(state.get('contexts',{})):
        if dt(state['contexts'][cid]['expires_at'])<=now: del state['contexts'][cid]

def idem_key(key):
    if not isinstance(key,str) or not 8<=len(key)<=128 or not key.isascii() or not all(c.isalnum() or c in '-_.' for c in key): raise fail(400,'BAD_REQUEST','Idempotency-Key를 확인하세요.')
    return hashlib.sha256(key.encode()).hexdigest()
def hash_payload(p):return hashlib.sha256(p.model_dump_json().encode()).hexdigest()
def check_receipt(state,key,body_hash,kind):
    r=state.setdefault('receipts',{}).get(key)
    if r and (r['hash']!=body_hash or r['kind']!=kind):raise fail(409,'IDEMPOTENCY_CONFLICT')
    if not r and len(state['receipts'])>=50:raise fail(429,'QUEUE_FULL')
    return r

def fetch_context(state,p):
    if p.conversation_id is not None:
        c=state.get('convs',{}).get(str(p.conversation_id))
        if not c:raise missing()
        return c
    if p.context_token is not None:
        c=state.get('contexts',{}).get(hashlib.sha256(p.context_token.encode()).hexdigest())
        if not c:raise missing()
        return c
    return None

def published_citations(result,query):
    if result.mode!='education':return result.mode!='emergency_redirect'
    try:
        q=d.EducationSearch.model_validate_json(json.dumps(query));
        with transaction() as s:
            store=RagStore(s);rel=store.release()
            if not rel:return False
            # Exact current publication/manifest lookup via existing filtered rows; no second model inference.
            rows=store.rows(rel,[1.0]+[0.0]*1023,q.grade_code,q.category_id)
            ids={c.chunk_id for c in result.citations};fresh=d.EvidenceList(items=[store.evidence(rel,r) for r in rows if r['chunk_id'] in ids])
            return validate_citations(result.citations,fresh) and len(fresh.items)==1 and fresh.items[0].excerpt==result.answer
    except Exception:return False

class ChatService:
    def __init__(self,store=None,enqueue=None,check=actor_check):self.store=store or RedisState();self.enqueue=enqueue or send_job;self.check=check
    def submit(self,p,body,key):
        self.check(p,body.conversation_id is not None)
        mode=route(body.message)
        if mode=='emergency_redirect':return fallback(body.revision,True),200
        if mode=='abstain' or (mode=='education' and not body.grade_code):raise fail(422,'VALIDATION_ERROR','개인정보 없이 학습 주제와 학년 또는 지역을 선택하세요.')
        k=idem_key(key);h=hash_payload(body);jid=str(uuid4());deadline=(NOW()+timedelta(seconds=30)).isoformat()
        def write(state):
            expire(state);jobs=state.setdefault('jobs',{});r=check_receipt(state,k,h,'chat')
            if r:
                j=jobs.get(r['id']);
                if not j:raise missing()
                return j,False
            if len(jobs)>=20 or any(j['status'] in ('queued','running') for j in jobs.values()):raise fail(429,'QUEUE_FULL','이전 AI 요청을 마치거나 취소하세요.',True)
            ctx=fetch_context(state,body)
            if (ctx and (ctx['revision']!=body.revision or ctx['mode']!=mode or (ctx.get('grade') and ctx['grade']!=body.grade_code))) or (not ctx and body.revision!=0):raise fail(409,'REVISION_CONFLICT')
            if not ctx and len(state.setdefault('contexts',{}))>=10:raise fail(429,'QUEUE_FULL')
            if ctx and len(ctx.get('messages',[]))>=20:raise fail(429,'QUEUE_FULL','대화 기록 한도에 도달했습니다.')
            j={'id':jid,'status':'queued','deadline':deadline,'payload':body.model_dump(mode='json'),'context':list(ctx.get('turns',[]))[-3:] if ctx else [],'mode':mode,'conversation_id':str(body.conversation_id) if body.conversation_id else None}
            jobs[jid]=j;state['receipts'][k]={'id':jid,'hash':h,'kind':'chat'};return j,True
        j,created=changes(self.store,p,write,True)
        if created:
            try:self.enqueue(p,jid)
            except Exception:
                def mark(s):
                    x=s['jobs'].get(jid)
                    if x and x['status']=='queued':x.update(status='failed',error_code='UPSTREAM_UNAVAILABLE',finished_at=stamp());x.pop('payload',None);x.pop('context',None)
                changes(self.store,p,mark)
                raise fail(503,'UPSTREAM_UNAVAILABLE','AI 작업을 접수하지 못했습니다.',True) from None
        return (job_dto(j) if created else self.get(p,UUID(j['id']))),202
    def get(self,p,jid):
        self.check(p)
        def read(s):
            expire(s); j=s.get('jobs',{}).get(str(jid))
            if not j:raise missing()
            return dict(j)
        j=changes(self.store,p,read);res=job_dto(j)
        if j.get('conversation_id'):self.check(p,True)
        if res.result and res.result.mode=='education' and not published_citations(res.result,j.get('query')):
            safe=fallback(res.result.revision).model_copy(update={'context_token':res.result.context_token})
            res=res.model_copy(update={'result':safe})
        return res
    def cancel(self,p,jid):
        self.check(p)
        def f(s):
            j=s.get('jobs',{}).get(str(jid))
            if not j:raise missing()
            if j['status'] in ('queued','running'):j.update(status='cancelled',finished_at=stamp());j.pop('payload',None);j.pop('context',None)
        changes(self.store,p,f)
    def create(self,p,body,key):
        self.check(p,True)
        from backend.app.agent.graph import PII,INJECT,RISK
        if PII.search(body.title) or INJECT.search(body.title) or RISK.search(body.title):raise fail(422,'VALIDATION_ERROR')
        k=idem_key(key);h=hash_payload(body)
        def f(s):
            expire(s);cs=s.setdefault('convs',{});r=check_receipt(s,k,h,'conversation')
            if r:
                if r['id'] not in cs:raise missing()
                return conv_dto(cs[r['id']])
            if len(cs)>=10:raise fail(429,'QUEUE_FULL')
            cid=str(uuid4());c=dict(id=cid,title=body.title,mode=body.mode,expires_at=s['scope_expires_at'],updated_at=stamp(),revision=0,turns=[],messages=[]);cs[cid]=c;s['receipts'][k]={'id':cid,'hash':h,'kind':'conversation'};return conv_dto(c)
        return changes(self.store,p,f,True)
    def list(self,p,q):
        self.check(p,True);s=self.store.read(scope(p)) or {};expire(s);rows=sorted(s.get('convs',{}).values(),key=lambda c:c['id']);rows=[c for c in rows if not q.cursor or c['id']>q.cursor];return {'items':[conv_dto(c) for c in rows[:q.limit]],'next_cursor':rows[q.limit-1]['id'] if len(rows)>q.limit else None}
    def detail(self,p,cid,q):
        self.check(p,True);s=self.store.read(scope(p)) or {};expire(s);c=s.get('convs',{}).get(str(cid))
        if not c:raise missing()
        try:offset=int(q.cursor or '0');assert 0<=offset<=len(c['messages'])
        except (ValueError,AssertionError):raise fail(400,'BAD_REQUEST') from None
        msgs=[]
        for m in c['messages'][offset:offset+q.limit]:
            # All assistant messages with citations must be rechecked. Never show revoked content.
            if m['role']=='assistant' and m.get('result'):
                r=d.ChatResult.model_validate_json(json.dumps(m['result']))
                if r.mode=='education' and not published_citations(r,m.get('query')):m={**m,'body':'자료의 공개 상태를 다시 확인할 수 없습니다.','citations':[]}
            msgs.append(d.ChatMessage.model_validate_json(json.dumps({k:v for k,v in m.items() if k not in ('result','query')})))
        return d.ConversationDetail(**conv_dto(c).model_dump(),messages=msgs,next_cursor=str(offset+q.limit) if offset+q.limit<len(c['messages']) else None)
    def delete(self,p,cid):
        self.check(p,True)
        def f(s):
            if str(cid) not in s.get('convs',{}):raise missing()
            del s['convs'][str(cid)]
            for jid,j in list(s.get('jobs',{}).items()):
                if j.get('conversation_id')==str(cid) or (j.get('payload') or {}).get('conversation_id')==str(cid):del s['jobs'][jid]
        changes(self.store,p,f)

def send_job(p,jid):
    from backend.app.workers.celery_app import app
    app.send_task('skylibrary.ai.chat',args=[str(p.user_id),str(p.family_id),p.auth_version,p.mfa_verified,jid],queue='ai',expires=30,retry=False)

def actual_graph():
    cfg=get_settings()
    def search(q):
        with transaction() as s,OllamaEmbedding(cfg.ollama_base_url,cfg.rag_embedding_digest) as embed:
            return EducationRetrieval(s,embed).search(q,mode='education',actor_authorized=True,development_test=True)
    def learning(q):
        with transaction() as s:return d.ContentList(items=LearningService(s).catalog('video',d.CatalogQuery(grade_code=q.grade_code,category_id=q.category_id,limit=20))['items'])
    def sim(q):
        with transaction() as s:return LearningService(s).detail('simulation',q.scenario_id)
    def cards(q):
        day=q.publish_date or NOW().astimezone(ZoneInfo('Asia/Seoul')).date()
        if day>NOW().astimezone(ZoneInfo('Asia/Seoul')).date():return d.CardList(items=[])
        with transaction() as s:
            repo=LearningRepository(s); svc=LearningService(s); card=T['card_news']; slot=T['daily_card_slots']; v=T['content_versions']
            rows=repo.rows(repo.approved('card_news').join(card,card.c.id==v.c.id).join(slot,(slot.c.content_id==v.c.content_id)&(slot.c.publish_date==card.c.publish_date)&(slot.c.slot==card.c.slot)).where(card.c.publish_date==day).add_columns(card.c.publish_date,card.c.slot,card.c.body).order_by(card.c.slot).limit(3))
            items=[]
            for r in rows:
                if repo.is_approved('card_news',r['version_id']):
                    items.append(d.CardNews(**svc.content(r),publish_date=r['publish_date'],slot=r['slot'],body=r['body']))
            return d.CardList(items=items)
    def protocol(q):
        if not cfg.enable_emergency_test:raise fail(403,'POLICY_BLOCKED')
        with transaction() as s:
            p=load_protocol(s,scenario_id=q.scenario_id,version_id=q.protocol_version_id)
            return d.ProtocolReference(scenario_id=p.scenario_id,protocol_version_id=p.version_id,entry_step_id=UUID(p.entry),source_ids=list(dict.fromkeys(x.source_id for x in p.sources)))
    model=OllamaChat(cfg.ollama_base_url,cfg.ai_llm_digest)
    graph=AgentGraph(model,lambda mode,grade:Dispatcher(handlers(search,learning,sim,cards,protocol),mode=mode,grade=grade,authorized=True),search)
    return model,graph

def worker(uid,family,version,mfa,jid,*,store=None,check=actor_check,execute=None):
    p=Principal(UUID(uid),frozenset({'USER'}),True,mfa,UUID(family),version);store=store or RedisState()
    def claim(s):
        expire(s);j=s.get('jobs',{}).get(jid)
        if not j or j['status']!='queued':return None
        j['status']='running';return dict(j)
    j=changes(store,p,claim)
    if not j:return
    payload=d.ChatIn.model_validate_json(json.dumps(j['payload']));res=fallback(payload.revision);query=None
    try:
        check(p,payload.conversation_id is not None)
        inp={'message':payload.message,'grade':payload.grade_code,'revision':payload.revision+1,'context':j['context']}
        if execute: out=execute(inp)
        else:
            model,graph=actual_graph()
            with model:out=graph.compile().invoke(inp,config={'recursion_limit':8})
        res=out['result'];query=out.get('query')
        if res.mode=='education' and not published_citations(res,query):res=fallback(payload.revision+1)
        check(p,payload.conversation_id is not None)
    except Exception:res=fallback(payload.revision+1);query=None
    def finish(s):
        expire(s);job=s.get('jobs',{}).get(jid)
        if not job or job['status']!='running':return
        # Recheck context revision; cancellation and deletion discard late results.
        try:ctx=fetch_context(s,payload)
        except ServiceError:job.update(status='cancelled',finished_at=stamp());job.pop('payload',None);job.pop('context',None);return
        if ctx and ctx['revision']!=payload.revision:job.update(status='cancelled',finished_at=stamp());job.pop('payload',None);job.pop('context',None);return
        # Never persist emergency inputs, even if worker classifies differently. No answer claims on failed inference.
        result=res
        if result.mode not in ('emergency_redirect','abstain'):
            if ctx is None:
                raw=secrets.token_urlsafe(32);ctx={'mode':j['mode'],'expires_at':s['scope_expires_at'],'revision':0,'turns':[]};s.setdefault('contexts',{})[hashlib.sha256(raw.encode()).hexdigest()]=ctx;result=result.model_copy(update={'context_token':raw})
            elif payload.context_token:result=result.model_copy(update={'context_token':payload.context_token})
            ctx.update(revision=result.revision,grade=payload.grade_code,updated_at=stamp(),turns=(ctx['turns']+[payload.message])[-3:])
            if payload.conversation_id:
                job['conversation_id']=str(payload.conversation_id);ms=ctx['messages']
                if len(ms)<20:
                    for role,body in [('user',payload.message),('assistant',result.answer or '응답 보류')]:
                        m=dict(id=str(uuid4()),role=role,body=body,ordinal=len(ms),citations=[x.model_dump(mode='json') for x in result.citations] if role=='assistant' else [],created_at=stamp())
                        if role=='assistant':m.update(result=result.model_dump(mode='json'),query=query)
                        ms.append(m)
        else:result=result.model_copy(update={'revision':payload.revision})
        job.update(status='succeeded',finished_at=stamp(),result=result.model_dump(mode='json'),query=query);job.pop('payload',None);job.pop('context',None)
    changes(store,p,finish)
