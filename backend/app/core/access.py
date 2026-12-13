"""Fail-closed identity boundary. TASK-07 must supply a verified principal dependency."""
from dataclasses import dataclass
from uuid import UUID
from fastapi import Depends, Header
from .errors import ServiceError

@dataclass(frozen=True)
class Principal:
    user_id: UUID
    roles: frozenset[str]
    active: bool
    mfa_verified: bool = False
    family_id: UUID | None = None
    auth_version: int | None = None

# Do not read user ID/role from client headers, body or unverified JWT.
def current_principal(authorization: str | None = Header(default=None)) -> Principal:
    if not isinstance(authorization,str) or not authorization.startswith('Bearer ') or len(authorization)>4096:
        raise ServiceError(401,'AUTH_REQUIRED','인증이 필요합니다.')
    from backend.app.services.auth import gate, AuthService
    gate()
    return AuthService().principal(authorization[7:])

def require_active(principal: Principal = Depends(current_principal)) -> Principal:
    if not principal.active or not principal.roles:
        raise ServiceError(403,'FORBIDDEN','접근 권한이 없습니다.')
    return principal

def require_roles(*roles: str, mfa: bool=True):
    allowed = frozenset(roles)
    def dependency(principal: Principal = Depends(require_active)) -> Principal:
        if not allowed.intersection(principal.roles) or (mfa and not principal.mfa_verified):
            raise ServiceError(403,'FORBIDDEN','접근 권한이 없습니다.')
        return principal
    return dependency
