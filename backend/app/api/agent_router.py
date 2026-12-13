"""Emergency fallback independent of auth/queue; AI routes isolated test-only."""
from uuid import UUID
import secrets
from fastapi import APIRouter,Depends,Header,Request,Response
from fastapi.responses import JSONResponse
from backend.app.api.auth_router import body
from backend.app.api.learning_router import query
from backend.app.api.router import success
from backend.app.core.access import require_active
from backend.app.core.config import get_settings
from backend.app.core.db import transaction
from backend.app.agent.runtime import ChatService,ai_gate,rate
from backend.app.agent.emergency import load_protocol,select_by_description,fallback
from backend.app.agent.state import RedisState
from backend.contracts import models as d
from fastapi.encoders import jsonable_encoder

ai_router=APIRouter(prefix='/api/v1',dependencies=[Depends(ai_gate)])
emergency_router=APIRouter(prefix='/api/v1')
@ai_router.post('/ai/chat',operation_id='ai_chat',status_code=202)
def chat(request:Request,p=Depends(body(d.ChatIn)),actor=Depends(require_active),idempotency_key:str=Header(default='')):
    # Emergency or unknown must return without touching Redis or task queue.
    from backend.app.agent.graph import route,fallback as chat_fallback
    mode=route(p.message)
    if mode=='emergency_redirect':return JSONResponse(status_code=200,content=jsonable_encoder(success(request,chat_fallback(p.revision,True))))
    rate('ai_chat',str(actor.user_id),8,60)
    result,status=ChatService().submit(actor,p,idempotency_key)
    return JSONResponse(status_code=status,content=jsonable_encoder(success(request,result)))
@ai_router.get('/ai/jobs/{id}',operation_id='ai_job')
def job(id:UUID,request:Request,actor=Depends(require_active)):return success(request,ChatService().get(actor,id))
@ai_router.delete('/ai/jobs/{id}',operation_id='ai_cancel',status_code=204)
def cancel(id:UUID,actor=Depends(require_active)):ChatService().cancel(actor,id);return Response(status_code=204)
@ai_router.post('/ai/conversations',operation_id='conversation_create',status_code=201)
def create(request:Request,p=Depends(body(d.ConversationCreate)),actor=Depends(require_active),idempotency_key:str=Header(default='')):return success(request,ChatService().create(actor,p,idempotency_key))
@ai_router.get('/ai/conversations',operation_id='conversations')
def convs(request:Request,q=Depends(query(d.PageQuery)),actor=Depends(require_active)):return success(request,ChatService().list(actor,q))
@ai_router.get('/ai/conversations/{id}',operation_id='conversation')
def conv(id:UUID,request:Request,q=Depends(query(d.PageQuery)),actor=Depends(require_active)):return success(request,ChatService().detail(actor,id,q))
@ai_router.delete('/ai/conversations/{id}',operation_id='conversation_delete',status_code=204)
def delete(id:UUID,actor=Depends(require_active)):ChatService().delete(actor,id);return Response(status_code=204)

def emergency_enabled():
    cfg=get_settings();cfg.assert_development();return cfg.enable_emergency_test
@emergency_router.post('/emergency/analyze',operation_id='emergency_analyze')
def analyze(request:Request,p=Depends(body(d.EmergencyAnalyzeIn))):
    # No raw emergency text saved or sent to model. Explicit scenario needed for detailed guidance.
    result=fallback()
    if emergency_enabled() and not (p.scenario_id and p.message):
        try:
            token=secrets.token_urlsafe(32);store=RedisState()
            with transaction() as s:
                protocol=load_protocol(s,scenario_id=p.scenario_id) if p.scenario_id else select_by_description(s,p.message)
                if protocol is None:return success(request,fallback())
                state=protocol.new();result=protocol.render(state,token)
            if result.mode=='approved_protocol' and not result.terminal:
                store.change('emergency:'+token,lambda x:x.update(state),create=True)
            # revalidate approval and sealed graph before returning
            with transaction() as s:
                if load_protocol(s,version_id=protocol.version_id).fingerprint!=protocol.fingerprint:result=fallback()
        except Exception:result=fallback()
    return success(request,result)
@emergency_router.post('/emergency/respond',operation_id='emergency_respond')
def respond(request:Request,p=Depends(body(d.EmergencyRespondIn))):
    result=fallback()
    if emergency_enabled():
        try:
            store=RedisState();key='emergency:'+p.session_token;state=store.read(key)
            if state:
                with transaction() as s:protocol=load_protocol(s,version_id=UUID(state['version']))
                result=store.change(key,lambda x:protocol.respond(x,p,p.session_token))
                with transaction() as s:
                    if load_protocol(s,version_id=protocol.version_id).fingerprint!=protocol.fingerprint:result=fallback()
        except Exception:result=fallback()
    return success(request,result)

# TASK-13: guest catalog and signed offline distribution. No auth, queue or model.
from backend.app.core.errors import ServiceError
from backend.app.repositories.learning import LearningRepository,V
from backend.app.models.schema import TABLES as T
from backend.app.services.learning import page
from backend.app.emergency.bundles import latest
from sqlalchemy import select

def _unavailable():return ServiceError(503,'UPSTREAM_UNAVAILABLE','검수된 긴급 지침을 확인할 수 없습니다.',True)
def _not_published():return ServiceError(404,'NOT_PUBLISHED','공개된 긴급 지침이 없습니다.')
def _scenario(s,row):
    p=load_protocol(s,version_id=row['version_id'])
    code=LearningRepository(s).one(select(T['emergency_protocol_versions'].c.scenario_code).where(T['emergency_protocol_versions'].c.id==p.version_id))['scenario_code']
    return d.EmergencyScenario(content_id=p.scenario_id,version_id=p.version_id,version_no=row['version_no'],title=row['title'],sources=p.sources,scenario_code=code)
@emergency_router.get('/emergency/scenarios',operation_id='emergency_scenarios')
def scenarios(request:Request,q=Depends(query(d.PageQuery))):
    if not emergency_enabled():return success(request,{'items':[],'next_cursor':None})
    try:
        with transaction() as s:
            repo=LearningRepository(s)
            # Fail closed for an invalid catalog rather than exposing unverified titles.
            result=page(repo,repo.approved('emergency'),[V.c.id],q,['emergency'],lambda r:_scenario(s,r))
        return success(request,result)
    except ServiceError:raise
    except Exception:raise _unavailable() from None
@emergency_router.get('/emergency/scenarios/{id}',operation_id='emergency_scenario')
def scenario(id:UUID,request:Request):
    if not emergency_enabled():raise _not_published()
    try:
        with transaction() as s:
            row=LearningRepository(s).resolve('emergency',content_id=id);ref=_scenario(s,row)
            # Detail is metadata only until explicit analyze starts a session.
            return success(request,d.EmergencyScenarioDetail(**ref.model_dump(),entry=fallback()))
    except ServiceError:raise
    except Exception:raise _unavailable() from None
@emergency_router.get('/emergency/offline-version',operation_id='offline_version')
def offline_version(request:Request):
    if not emergency_enabled():return success(request,d.OfflineVersion(manifest=None,revoked_bundle_nos=[]))
    try:
        with transaction() as s: bundle,revoked=latest(s)
        return success(request,d.OfflineVersion(manifest=bundle.manifest if bundle else None,revoked_bundle_nos=revoked))
    except Exception:raise _unavailable() from None
@emergency_router.get('/emergency/offline-bundle',operation_id='offline_bundle')
def offline_bundle(request:Request):
    if not emergency_enabled():raise _not_published()
    try:
        with transaction() as s: bundle,_=latest(s)
    except Exception:raise _unavailable() from None
    if bundle is None:raise _not_published()
    return success(request,bundle)
