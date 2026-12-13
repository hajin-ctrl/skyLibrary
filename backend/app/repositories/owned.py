"""Explicit owner-scoped read/lock queries. No generic unscoped CRUD endpoint."""
from sqlalchemy import select
from backend.app.core.access import Principal
from backend.app.core.errors import ServiceError
from backend.app.models.schema import QuizResults, SimulationSessions, AiConversations, LearningProgress

_ALLOWED = frozenset((QuizResults, SimulationSessions, AiConversations))
class OwnedRepository:
    def __init__(self, session, principal: Principal):
        if not principal.active or not principal.roles:
            raise ServiceError(403,'FORBIDDEN','접근 권한이 없습니다.')
        self.session, self.principal = session, principal
    def statement(self, model, resource_id, *, lock=False):
        if model not in _ALLOWED: raise ValueError('unsupported owned model')
        stmt = select(model).where(model.id==resource_id,model.user_id==self.principal.user_id)
        return stmt.with_for_update() if lock else stmt
    def get(self, model, resource_id, *, lock=False):
        row = self.session.scalar(self.statement(model,resource_id,lock=lock))
        if row is None: raise ServiceError(404,'NOT_FOUND','요청한 기록을 찾을 수 없습니다.')
        return row
    def progress(self, video_version_id, *, lock=False):
        stmt=select(LearningProgress).where(LearningProgress.user_id==self.principal.user_id,LearningProgress.video_version_id==video_version_id)
        return self.session.scalar(stmt.with_for_update() if lock else stmt)
