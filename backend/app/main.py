"""Development-only foundation; all business publication flags remain off."""
from contextlib import asynccontextmanager
from uuid import uuid4
import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from backend.app.core.config import get_settings
from backend.app.core.errors import ServiceError,error_response
from backend.app.api.router import router

logger=logging.getLogger('skylibrary')
@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings().assert_development()
    yield

app=FastAPI(title='SkyLibrary TASK-18 (development only)',version='0.0.18',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
@app.middleware('http')
async def request_id(request: Request, call_next):
    request.state.request_id=uuid4()
    try:
        response=await call_next(request)
    except Exception:
        logger.error('request_failed request_id=%s',request.state.request_id)
        response=error_response(request,ServiceError(500,'INTERNAL_ERROR','요청을 처리할 수 없습니다.'))
    response.headers['X-Request-ID']=str(request.state.request_id)
    response.headers['Cache-Control']='no-store'
    return response

@app.exception_handler(ServiceError)
async def service_error(request,exc): return error_response(request,exc)
@app.exception_handler(RequestValidationError)
async def validation_error(request,exc):
    return error_response(request,ServiceError(422,'VALIDATION_ERROR','요청 형식을 확인하세요.'))
@app.exception_handler(HTTPException)
async def http_error(request,exc):
    codes={401:'AUTH_REQUIRED',403:'FORBIDDEN',404:'NOT_FOUND',409:'INVALID_STATE',413:'PAYLOAD_TOO_LARGE',422:'VALIDATION_ERROR',429:'RATE_LIMITED',503:'SERVICE_UNAVAILABLE'}
    code=codes.get(exc.status_code,'INTERNAL_ERROR' if exc.status_code>=500 else 'BAD_REQUEST')
    return error_response(request,ServiceError(exc.status_code,code,'요청을 처리할 수 없습니다.'))
@app.exception_handler(IntegrityError)
async def integrity_error(request,exc):
    constraint=getattr(getattr(exc.orig,'diag',None),'constraint_name',None)
    if constraint in ('ix_users_01','ix_users_02'):
        return error_response(request,ServiceError(409,'DUPLICATE_ACCOUNT','계정을 생성하거나 변경할 수 없습니다.'))
    return error_response(request,ServiceError(409,'INVALID_STATE','데이터 상태를 확인하세요.'))
@app.exception_handler(SQLAlchemyError)
async def database_error(request,exc):
    logger.warning('database_failed request_id=%s',request.state.request_id)
    return error_response(request,ServiceError(503,'UPSTREAM_UNAVAILABLE','데이터베이스를 이용할 수 없습니다.',True))
app.include_router(router)

from backend.app.api.auth_router import auth_router
app.include_router(auth_router)

from backend.app.api.learning_router import learning_router
app.include_router(learning_router)

from backend.app.api.agent_router import ai_router, emergency_router
app.include_router(ai_router)
app.include_router(emergency_router)

from backend.app.api.live_router import live_router
app.include_router(live_router)

from backend.app.api.admin_router import admin_router, card_router
app.include_router(admin_router)
app.include_router(card_router)

from backend.app.api.app_router import app_router
app.include_router(app_router)

from backend.app.api.privacy_router import privacy_router, release_router
app.include_router(privacy_router)
app.include_router(release_router)
