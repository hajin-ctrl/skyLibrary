"""TASK-07 HTTP endpoints; test gate before processing personal data."""
from uuid import UUID
from fastapi import APIRouter, Depends, Request, Header, Response
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from backend.app.core.access import Principal, current_principal, require_active, require_roles
from backend.app.services.auth import AuthService, gate, rate, err
from backend.contracts import models as d
from backend.app.core.errors import ServiceError
from backend.app.api.router import success

service=AuthService()
def guard(request: Request):
    gate()
    # Connection peer only; untrusted forwarding headers not accepted. Nginx remains closed.
    # Route templates, not attacker-controlled UUIDs or arbitrary URL text.
    route=request.scope.get('route')
    operation=getattr(route,'operation_id',None) or 'unknown'
    rate('peer:'+operation,request.client.host if request.client else 'unknown',40,60)

auth_router=APIRouter(prefix='/api/v1',dependencies=[Depends(guard)])

def body(cls):
    async def parse(request: Request):
        if request.headers.get('content-type','').split(';')[0].strip().lower()!='application/json': raise err(400,'BAD_REQUEST','JSON 요청이 필요합니다.')
        chunks=[]; size=0
        async for chunk in request.stream():
            size+=len(chunk)
            if size>65536: raise err(413,'PAYLOAD_TOO_LARGE','요청 크기가 너무 큽니다.')
            chunks.append(chunk)
        try: return cls.model_validate_json(b''.join(chunks))
        except ValidationError: raise err(422,'VALIDATION_ERROR','요청 형식을 확인하세요.') from None
    return parse

def optional_actor(authorization: str | None=Header(default=None)):
    if authorization is None: return None
    return current_principal(authorization)

def done(): return Response(status_code=204)
admin= require_roles('ADMIN','SUPER_ADMIN'); superadmin=require_roles('SUPER_ADMIN')

@auth_router.get('/policies',operation_id='policies')
def policies(request:Request): return success(request,service.policies())
@auth_router.post('/auth/check-id',operation_id='check_id')
def check_id(request:Request,p=Depends(body(d.UsernameIn))): return success(request,service.check_id(p.username))
@auth_router.post('/auth/check-email',operation_id='check_email')
def check_email(request:Request,p=Depends(body(d.EmailIn))): return success(request,d.Ack())
@auth_router.post('/auth/email/send',status_code=202,operation_id='email_send')
def email_send(request:Request,p=Depends(body(d.EmailSendIn)),actor=Depends(optional_actor)): return success(request,service.send_email(p,actor))
@auth_router.post('/auth/email/verify',operation_id='email_verify')
def email_verify(request:Request,p=Depends(body(d.EmailVerifyIn))): return success(request,service.verify_email(p))
@auth_router.post('/auth/register',status_code=201,operation_id='register')
def register(request:Request,p=Depends(body(d.RegisterIn))): return success(request,service.register(p))
@auth_router.post('/auth/login',operation_id='login')
def login(request:Request,p=Depends(body(d.LoginIn))): return success(request,service.login(p))
@auth_router.post('/auth/mfa/verify',operation_id='mfa_verify')
def mfa_verify(request:Request,p=Depends(body(d.MFAIn))): return success(request,service.mfa_login(p))
@auth_router.post('/auth/refresh',operation_id='refresh')
def refresh(request:Request,p=Depends(body(d.RefreshIn))): return success(request,service.refresh(p.refresh_token))
@auth_router.post('/auth/logout',status_code=204,operation_id='logout')
def logout(p=Depends(body(d.RefreshIn)),actor=Depends(require_active)): service.logout(actor,p.refresh_token); return done()
@auth_router.post('/auth/password/forgot',status_code=202,operation_id='password_forgot')
def forgot(request:Request,p=Depends(body(d.EmailIn))): return success(request,service.forgot(p.email))
@auth_router.post('/auth/password/reset',status_code=204,operation_id='password_reset')
def reset(p=Depends(body(d.PasswordResetIn))): service.reset(p); return done()
@auth_router.post('/auth/password/change',status_code=204,operation_id='password_change')
def change(p=Depends(body(d.PasswordChangeIn)),actor=Depends(require_active)): rate('password_change',str(actor.user_id),5,300); service.change_password(actor,p); return done()
@auth_router.post('/auth/reauth',operation_id='reauth')
def reauth(request:Request,p=Depends(body(d.ReauthIn)),actor=Depends(require_active)): rate('reauth',str(actor.user_id),5,300); return success(request,service.reauth(actor,p))
@auth_router.post('/auth/admin-invites/accept',status_code=204,operation_id='invite_accept')
def invite_accept(request:Request,p=Depends(body(d.InviteAccept)),actor=Depends(require_active)): service.invite_accept(actor,p.code,request.state.request_id); return done()
@auth_router.post('/auth/mfa/setup',operation_id='mfa_setup')
def mfa_setup(request:Request,actor=Depends(require_active),x_reauth_token:str=Header(default='')): return success(request,service.mfa_setup(actor,x_reauth_token))
@auth_router.post('/auth/mfa/confirm',status_code=204,operation_id='mfa_confirm')
def mfa_confirm(p=Depends(body(d.MFAIn)),actor=Depends(require_active)): service.mfa_confirm(actor,p); return done()
@auth_router.get('/users/me',operation_id='me')
def me(request:Request,actor=Depends(require_active)): return success(request,service.me(actor))
@auth_router.patch('/users/me',operation_id='patch_me')
def patch_me(request:Request,p=Depends(body(d.UserPatch)),actor=Depends(require_active)): return success(request,service.patch_me(actor,p))
@auth_router.delete('/users/me',status_code=202,operation_id='delete_me')
def delete_me(request:Request,p=Depends(body(d.DeleteIn)),actor=Depends(require_active),idempotency_key:str=Header(default='')): return success(request,service.deletion(actor,p.reauth_token,idempotency_key))
@auth_router.post('/users/deletion-status',operation_id='deletion_status')
def deletion_status(request:Request,p=Depends(body(d.DeleteStatusIn))): return success(request,service.deletion_status(p.receipt_token))
@auth_router.get('/users/me/settings',operation_id='settings')
def settings(request:Request,actor=Depends(require_active)): return success(request,service.settings(actor))
@auth_router.patch('/users/me/settings',operation_id='patch_settings')
def patch_settings(request:Request,p=Depends(body(d.SettingsPatch)),actor=Depends(require_active)): return success(request,service.settings(actor,p))
@auth_router.post('/users/me/consents',status_code=204,operation_id='consent')
def consent(p=Depends(body(d.ConsentInput)),actor=Depends(require_active)): service.consent(actor,p); return done()
@auth_router.post('/admin/invites',status_code=201,operation_id='admin_invite')
def invite_create(request:Request,p=Depends(body(d.InviteIn)),actor=Depends(superadmin),x_reauth_token:str=Header(default='')): return success(request,service.invite_create(actor,p,x_reauth_token,request.state.request_id))
@auth_router.patch('/admin/users/{id}',operation_id='admin_user_patch')
def admin_patch(id:UUID,request:Request,p=Depends(body(d.AdminUserPatch)),actor=Depends(admin)): return success(request,service.admin_patch(actor,id,p,request.state.request_id))
@auth_router.put('/admin/users/{id}/roles',operation_id='admin_roles')
def admin_roles(id:UUID,request:Request,p=Depends(body(d.RolesIn)),actor=Depends(superadmin),x_reauth_token:str=Header(default='')): return success(request,service.admin_roles(actor,id,p,x_reauth_token,request.state.request_id))
@auth_router.get('/admin/users',operation_id='admin_users')
def admin_users(request:Request,actor=Depends(admin)):
    params=request.query_params
    if set(params.keys())-{'limit','cursor','q'} or len(params.multi_items())!=len(params): raise err(422,'VALIDATION_ERROR','조회 조건을 확인하세요.')
    try:
        q=d.AdminQuery.model_validate({'limit':int(params.get('limit','20')),**{k:params[k] for k in ('cursor','q') if k in params}})
    except (ValidationError,ValueError): raise err(422,'VALIDATION_ERROR','조회 조건을 확인하세요.') from None
    return success(request,service.admin_users(actor,q.limit,q.cursor,q.q,request.state.request_id))
