"""TASK-15 mobile configuration, release lookup and minimized test reports."""
from uuid import uuid4
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select, insert
from backend.app.core.config import get_settings
from backend.app.core.db import transaction
from backend.app.core.errors import ServiceError
from backend.app.api.router import success
from backend.app.api.auth_router import body, optional_actor
from backend.app.api.learning_router import catalog_gate
from backend.app.services.auth import rate, gate
from backend.app.repositories.learning import LearningRepository, V
from backend.app.models.schema import TABLES as T
from backend.contracts import models as d

app_router=APIRouter(prefix='/api/v1')

@app_router.get('/app/config',operation_id='app_config')
def config(request:Request):
    s=get_settings();s.assert_development()
    # Production feature flags remain closed; even test accounts require server allowlists.
    return success(request,d.AppConfig(registration_enabled=False,personal_records_enabled=False,
        ai_enabled=False,history_enabled=False,emergency_online_enabled=s.enable_emergency_test,
        notification_enabled=False,maintenance=True))

@app_router.get('/app/version',operation_id='app_version')
def version(request:Request):
    get_settings().assert_development()
    # Only signed private DEBUG metadata; no production release in this package.
    from backend.app.services import release
    if not get_settings().enable_release_test:
        raise ServiceError(404,'NOT_PUBLISHED','승인된 배포 버전이 없습니다.')
    try:
        with transaction() as s:p,at=release.latest(s)
        approver=release.proof(p)
        with transaction() as s:
            release.check_approver(s,approver)
            # Verification of files takes place outside the DB transaction.
            # Refuse stale metadata if a newer release or withdrawal arrived meanwhile.
            current,current_at=release.latest(s)
            if current!=p or current_at!=at:raise release.invalid()
        return success(request,d.AppVersion(**p.model_dump(),released_at=at))
    except ServiceError:
        raise ServiceError(404,'NOT_PUBLISHED','승인된 배포 버전이 없습니다.') from None

@app_router.post('/content/reports',operation_id='report',status_code=201,dependencies=[Depends(catalog_gate)])
def report(request:Request,p=Depends(body(d.ReportIn)),actor=Depends(optional_actor)):
    gate() # only isolated, allowlisted development; no public/student submissions
    rate('content_report',request.client.host if request.client else 'unknown',5,300)
    if p.note is not None:raise ServiceError(422,'VALIDATION_ERROR','개인정보 보호를 위해 자유 입력을 받지 않습니다.')
    with transaction() as s:
        repo=LearningRepository(s)
        kind=s.execute(select(V.c.kind).where(V.c.id==p.version_id)).scalar_one_or_none()
        if kind not in ('video','quiz','simulation','card_news','emergency','rag_document'):
            raise ServiceError(404,'NOT_PUBLISHED','공개된 자료가 없습니다.')
        repo.resolve(kind,version_id=p.version_id,lock=True)
        rid=uuid4()
        # No reporter ID, free text, location or client address is persisted here.
        s.execute(insert(T['content_reports']).values(id=rid,version_id=p.version_id,reason_code=p.reason_code,status='open'))
    return success(request,d.Report(id=rid,status='open'))
