"""TASK-14 administrative routes follow TASK-04 contracts. Fail closed by default."""
from datetime import date
from uuid import UUID
from fastapi import APIRouter,Depends,Header,Request,Response
from pydantic import ValidationError
from sqlalchemy import select,update
from backend.app.api.auth_router import body,guard
from backend.app.api.learning_router import query,catalog_gate
from backend.app.api.router import success
from backend.app.core.access import require_roles
from backend.app.core.db import transaction
from backend.app.services.admin_content import AdminContent,admin_gate,E,R,A,READ,KINDS,fail,upload,audit,kst_day,lock
from backend.app.services.learning import page,LearningService
from backend.app.repositories.learning import LearningRepository,V
from backend.app.models.schema import TABLES as T
from backend.contracts import models as d

admin_router=APIRouter(prefix='/api/v1',dependencies=[Depends(admin_gate),Depends(guard)])
card_router=APIRouter(prefix='/api/v1',dependencies=[Depends(catalog_gate)])
editor=require_roles(*E);reviewer=require_roles(*R);administrator=require_roles(*A);read_admin=require_roles(*READ);revoke_actor=require_roles(*(R|A))
def run(request,actor,method,*args):
    try:
        with transaction() as s:return success(request,getattr(AdminContent(s,actor,request.state.request_id),method)(*args))
    except (ValueError,KeyError,TypeError,OSError):raise fail('VALIDATION_ERROR',422) from None

def install_crud(segment,stem,kind,cls):
    path='/admin/'+segment
    def listing(request:Request,q=Depends(query(d.AdminQuery)),actor=Depends(read_admin)):return run(request,actor,'list',q,kind)
    def create(request:Request,p=Depends(body(cls)),actor=Depends(editor),idempotency_key:str=Header(default='')):return run(request,actor,'create',kind,p,idempotency_key)
    def detail(id:UUID,request:Request,actor=Depends(read_admin)):return run(request,actor,'detail',kind,id)
    def patch(id:UUID,request:Request,p=Depends(body(cls)),actor=Depends(editor),idempotency_key:str=Header(default='')):return run(request,actor,'create',kind,p,idempotency_key,id)
    def delete(id:UUID,request:Request,actor=Depends(administrator)):run(request,actor,'archive',kind,id);return Response(status_code=204)
    for method,suffix,op,fn,status in [('GET','','list',listing,200),('POST','','create',create,201),('GET','/{id}','detail',detail,200),('PATCH','/{id}','update',patch,201),('DELETE','/{id}','archive',delete,204)]:
        admin_router.add_api_route(path+suffix,fn,methods=[method],operation_id='admin_'+stem+'_'+op,status_code=status)
for segment,stem,kind in [('videos','video','video'),('quizzes','quiz','quiz'),('simulations','simulation','simulation'),('rag/documents','rag_document','rag_document'),('card-news','card','card_news'),('emergency/protocols','protocol','emergency')]:install_crud(segment,stem,kind,KINDS[kind])

async def large_upload(request:Request):
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='application/json':raise fail('BAD_REQUEST',400)
    chunks=[];size=0
    async for chunk in request.stream():
        size+=len(chunk)
        if size>28_100_000:raise fail('PAYLOAD_TOO_LARGE',413)
        chunks.append(chunk)
    try:return d.UploadIn.model_validate_json(b''.join(chunks))
    except ValidationError:raise fail('VALIDATION_ERROR',422) from None
@admin_router.post('/admin/rag/uploads',operation_id='rag_upload',status_code=201)
def rag_upload(request:Request,actor=Depends(editor),p=Depends(large_upload)):
    with transaction() as s:
        svc=AdminContent(s,actor,request.state.request_id);svc.authorize(E,True);result=upload(p,actor.user_id);audit(s,actor.user_id,'rag_upload',None,svc.rid,'upload')
    return success(request,result)
@admin_router.post('/admin/videos/validate',operation_id='video_validate',status_code=201)
def video_validate(request:Request,p=Depends(body(d.ValidateVideoIn)),actor=Depends(reviewer)):return run(request,actor,'video_validation',p)
@admin_router.get('/admin/content/versions',operation_id='content_versions')
def versions(request:Request,q=Depends(query(d.ContentStatusQuery)),actor=Depends(read_admin)):return run(request,actor,'list',q,q.kind)
@admin_router.post('/admin/content/versions/{id}/seal',operation_id='content_seal')
def seal(id:UUID,request:Request,actor=Depends(editor)):return run(request,actor,'seal',id)
@admin_router.patch('/admin/content/review',operation_id='content_review',status_code=201)
def review(request:Request,p=Depends(body(d.ReviewIn)),actor=Depends(reviewer)):return run(request,actor,'review',p)
@admin_router.post('/admin/content/publish',operation_id='content_publish',status_code=201)
def publish(request:Request,p=Depends(body(d.PublishIn)),actor=Depends(administrator),idempotency_key:str=Header(default='')):return run(request,actor,'publish',p,idempotency_key)
@admin_router.post('/admin/content/revoke',operation_id='content_revoke',status_code=204)
def revoke(request:Request,p=Depends(body(d.RevokeIn)),actor=Depends(revoke_actor)):run(request,actor,'revoke',p);return Response(status_code=204)
@admin_router.post('/admin/quizzes/generate',operation_id='quiz_generate',status_code=202)
def quiz_generate(request:Request,p=Depends(body(d.GenerateQuizIn)),actor=Depends(editor),idempotency_key:str=Header(default='')):return run(request,actor,'queue','quiz_generate',p,idempotency_key)
@admin_router.post('/admin/card-news/generate',operation_id='card_generate',status_code=202)
def card_generate(request:Request,p=Depends(body(d.GenerateCardIn)),actor=Depends(editor),idempotency_key:str=Header(default='')):return run(request,actor,'queue','card_generate',p,idempotency_key)
@admin_router.post('/admin/rag/reindex',operation_id='rag_reindex',status_code=202)
def reindex(request:Request,p=Depends(body(d.ReindexIn)),actor=Depends(editor),idempotency_key:str=Header(default='')):return run(request,actor,'queue','rag_reindex',p,idempotency_key)
@admin_router.get('/admin/jobs/{id}',operation_id='admin_job')
def job(id:UUID,request:Request,actor=Depends(read_admin)):return run(request,actor,'job',id)
@admin_router.get('/admin/rag/jobs/{id}',operation_id='rag_job')
def rag_job(id:UUID,request:Request,actor=Depends(read_admin)):
    result=run(request,actor,'job',id)
    if result['data'].kind!='rag_reindex':raise fail('NOT_FOUND',404)
    return result
@admin_router.get('/admin/rag/indexes',operation_id='rag_indexes')
def indexes(request:Request,q=Depends(query(d.PageQuery)),actor=Depends(read_admin)):
    with transaction() as s:
        svc=AdminContent(s,actor,request.state.request_id);svc.authorize(READ);t=T['rag_index_versions'];result=page(svc.r,select(t),[t.c.id],q,['indexes',str(actor.user_id)],svc.index_info)
    return success(request,result)
@admin_router.post('/admin/rag/indexes/{id}/approve',operation_id='rag_approve')
def index_approve(id:UUID,request:Request,p=Depends(body(d.IndexReviewIn)),actor=Depends(reviewer)):return run(request,actor,'index_approve',id,p)
@admin_router.post('/admin/rag/indexes/{id}/activate',operation_id='rag_activate')
def index_activate(id:UUID,request:Request,actor=Depends(administrator)):return run(request,actor,'index_activate',id)
@admin_router.post('/admin/emergency/bundles',operation_id='bundle_create',status_code=202)
def bundle_create(request:Request,p=Depends(body(d.BundleIn)),actor=Depends(administrator),idempotency_key:str=Header(default='')):return run(request,actor,'queue','bundle_issue',p,idempotency_key)
@admin_router.delete('/admin/emergency/bundles/{id}',operation_id='bundle_revoke',status_code=204)
def bundle_revoke(id:UUID,request:Request,actor=Depends(revoke_actor)):run(request,actor,'bundle_revoke',id);return Response(status_code=204)
@admin_router.get('/admin/audit-logs',operation_id='audit_logs')
def audit_logs(request:Request,q=Depends(query(d.PageQuery)),actor=Depends(administrator)):
    with transaction() as s:
        svc=AdminContent(s,actor,request.state.request_id);svc.authorize(A);t=T['audit_logs'];result=page(svc.r,select(t),[t.c.id],q,['audit',str(actor.user_id)],lambda x:d.AuditItem(**{k:x[k] for k in d.AuditItem.model_fields}));audit(s,actor.user_id,'audit_read',None,svc.rid,'audit')
    return success(request,result)
def integration_items(s):
    t=T['integration_status'];rows=LearningRepository(s).rows(select(t).order_by(t.c.provider).limit(100));return [d.IntegrationItem(**{k:x[k] for k in d.IntegrationItem.model_fields}) for x in rows]
@admin_router.get('/admin/integrations/status',operation_id='integrations')
def integrations(request:Request,actor=Depends(administrator)):
    with transaction() as s:
        svc=AdminContent(s,actor,request.state.request_id);svc.authorize(A);result=integration_items(s)
    return success(request,result)
@admin_router.get('/admin/system/status',operation_id='system_status')
def system_status(request:Request,actor=Depends(administrator)):
    with transaction() as s:
        svc=AdminContent(s,actor,request.state.request_id);svc.authorize(A);items=integration_items(s)
    # No claim that a missing status row means service healthy.
    return success(request,d.SystemStatus(status='degraded' if items else 'unavailable',integrations=items))
@admin_router.get('/admin/content/reports',operation_id='admin_reports')
def reports(request:Request,q=Depends(query(d.PageQuery)),actor=Depends(read_admin)):
    with transaction() as s:
        svc=AdminContent(s,actor,request.state.request_id);svc.authorize(READ);t=T['content_reports'];result=page(svc.r,select(t),[t.c.id],q,['reports',str(actor.user_id)],lambda x:d.ContentReportDetail(id=x['id'],status=x['status'],version_id=x['version_id'],reason_code=x['reason_code'],redacted_note=None))
    return success(request,result)
@admin_router.patch('/admin/content/reports/{id}',operation_id='admin_report_resolve')
def resolve_report(id:UUID,request:Request,p=Depends(body(d.ReportResolveIn)),actor=Depends(reviewer)):
    from backend.app.core.auth_crypto import now
    with transaction() as s:
        svc=AdminContent(s,actor,request.state.request_id);svc.authorize(R,True);t=T['content_reports'];row=svc.row(t,t.c.id==id)
        if not row or row['status']!='open':raise fail()
        s.execute(update(t).where(t.c.id==id).values(status=p.status,resolved_at=now()));audit(s,actor.user_id,'report_resolve',id,svc.rid,'report')
    return success(request,d.Report(id=id,status=p.status))

def card_stmt(repo,day=None):
    c=T['card_news'];slots=T['daily_card_slots'];q=repo.approved('card_news').join(c,c.c.id==V.c.id).join(slots,(slots.c.content_id==V.c.content_id)&(slots.c.publish_date==c.c.publish_date)&(slots.c.slot==c.c.slot)).add_columns(c.c.publish_date,c.c.slot,c.c.body)
    return q.where(c.c.publish_date==day) if day else q
def card_dto(s,row):return d.CardNews(**LearningService(s).content(row),publish_date=row['publish_date'],slot=row['slot'],body=row['body'])
def date_query(request:Request):
    params=request.query_params
    if set(params)-set(d.DateQuery.model_fields) or len(params.multi_items())!=len(params):raise fail('VALIDATION_ERROR',422)
    try:
        x=dict(params)
        if 'limit' in x:x['limit']=int(x['limit'])
        if 'publish_date' in x:x['publish_date']=date.fromisoformat(x['publish_date'])
        return d.DateQuery.model_validate(x)
    except (ValueError,ValidationError):raise fail('VALIDATION_ERROR',422) from None
@card_router.get('/card-news',operation_id='cards')
def cards(request:Request,q=Depends(date_query)):
    day=q.publish_date or kst_day()
    if day>kst_day():raise fail('NOT_PUBLISHED',404)
    with transaction() as s:
        repo=LearningRepository(s);c=T['card_news'];result=page(repo,card_stmt(repo,day),[c.c.slot],q,['cards',str(day)],lambda x:card_dto(s,x),omit_unpublished=True)
    return success(request,result)
@card_router.get('/card-news/{id}',operation_id='card')
def card(id:UUID,request:Request):
    with transaction() as s:
        repo=LearningRepository(s);row=repo.one(card_stmt(repo).where(V.c.content_id==id,T['card_news'].c.publish_date<=kst_day()))
        if not row:raise fail('NOT_PUBLISHED',404)
        result=card_dto(s,row)
    return success(request,result)
