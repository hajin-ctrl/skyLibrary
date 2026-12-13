"""Existing TASK-04 contracts; all private test operations fail closed by default."""
from uuid import UUID
from fastapi import APIRouter,Depends,Header,Request,Response
from backend.app.api.auth_router import guard,body
from backend.app.api.router import success
from backend.app.core.access import require_active,require_roles
from backend.app.core.db import transaction
from backend.app.services import privacy,release
from backend.app.services.admin_content import admin_gate
from backend.app.services.auth import rate
from backend.contracts import models as d
privacy_router=APIRouter(prefix='/api/v1',dependencies=[Depends(privacy.privacy_gate),Depends(guard)])
release_router=APIRouter(prefix='/api/v1',dependencies=[Depends(admin_gate),Depends(guard),Depends(release.release_gate)])
@privacy_router.post('/users/me/export',status_code=202,operation_id='export')
def export(request:Request,p=Depends(body(d.DeleteIn)),actor=Depends(require_active),idempotency_key:str=Header(default='')):
    rate('export',str(actor.user_id),3,300)
    with transaction() as s:return success(request,privacy.create(s,actor,p.reauth_token,idempotency_key,request.state.request_id))
@privacy_router.get('/users/me/export/{id}',operation_id='export_status')
def export_status(id:UUID,request:Request,actor=Depends(require_active)):
    with transaction() as s:return success(request,privacy.status(s,actor,id))
@privacy_router.post('/users/me/export/download',operation_id='export_download')
def export_download(request:Request,p=Depends(body(d.ExportDownloadIn)),actor=Depends(require_active)):
    rate('export_download',str(actor.user_id),5,300)
    with transaction() as s:return success(request,privacy.download(s,actor,p.download_token))
@privacy_router.post('/users/me/notifications',status_code=204,operation_id='notification_register')
def notification_register(p=Depends(body(d.NotificationIn)),actor=Depends(require_active)):
    rate('notification',str(actor.user_id),5,300)
    with transaction() as s:privacy.notification(s,actor,p.token,True)
    return Response(status_code=204)
@privacy_router.delete('/users/me/notifications',status_code=204,operation_id='notification_revoke')
def notification_revoke(p=Depends(body(d.NotificationIn)),actor=Depends(require_active)):
    with transaction() as s:privacy.notification(s,actor,p.token,False)
    return Response(status_code=204)
@release_router.post('/admin/app/versions',status_code=201,operation_id='app_release')
def app_release(request:Request,p=Depends(body(d.AppVersionIn)),actor=Depends(require_roles('SUPER_ADMIN'))):
    rate('private_release',str(actor.user_id),3,300)
    approver=release.proof(p)
    with transaction() as s:return success(request,release.register(s,actor,p,approver,request.state.request_id))
