"""Public errors contain no exception strings, raw values, SQL or credentials."""
from fastapi import Request
from fastapi.responses import JSONResponse
from backend.contracts.models import ErrorResponse, ErrorDetail, Meta

class ServiceError(Exception):
    def __init__(self, status: int, code: str, message: str, retryable: bool=False):
        self.status, self.code, self.message, self.retryable = status, code, message, retryable
        super().__init__(code)

def error_response(request: Request, exc: ServiceError):
    model = ErrorResponse(success=False,error=ErrorDetail(code=exc.code,message=exc.message,retryable=exc.retryable),meta=Meta(request_id=request.state.request_id))
    return JSONResponse(status_code=exc.status,content=model.model_dump(mode='json'),headers={'Retry-After':'300'} if exc.status==429 else None)
