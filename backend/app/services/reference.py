from backend.app.repositories.reference import ReferenceRepository
from backend.contracts.models import GradeItem

class ReferenceService:
    def __init__(self, session): self.repo=ReferenceRepository(session)
    def grades(self):
        return [GradeItem(code=r.code,label=r.label,sort_order=r.sort_order) for r in self.repo.grades()]
