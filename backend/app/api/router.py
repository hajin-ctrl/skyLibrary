from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from backend.app.core.db import check_database, get_session
from backend.app.core.errors import ServiceError
from backend.app.services.reference import ReferenceService
from backend.contracts.models import Health, Meta

router = APIRouter(prefix='/api/v1')
def success(request, data):
    return {'success':True,'data':data,'meta':Meta(request_id=request.state.request_id)}

@router.get('/health',operation_id='health')
def health(request: Request): return success(request,Health(status='ok'))

@router.get('/ready',operation_id='ready')
def ready(request: Request):
    try:
        ok = check_database()
    except Exception:
        ok = False
    if not ok: raise ServiceError(503,'UPSTREAM_UNAVAILABLE','데이터베이스가 준비되지 않았습니다.',True)
    return success(request,Health(status='ok'))

@router.get('/education/grades',operation_id='grades')
def grades(request: Request, session: Session=Depends(get_session)):
    return success(request,ReferenceService(session).grades())
