from sqlalchemy import select
from backend.app.models.schema import EducationGrades, EducationCategories

class ReferenceRepository:
    def __init__(self, session): self.session = session
    def grades(self):
        return self.session.scalars(select(EducationGrades).order_by(EducationGrades.sort_order)).all()
    def categories(self, grade_code, parent_id, limit=20):
        if not 1 <= limit <= 100: raise ValueError('invalid limit')
        return self.session.scalars(select(EducationCategories).where(EducationCategories.grade_code==grade_code, EducationCategories.parent_id==parent_id).order_by(EducationCategories.sort_order,EducationCategories.id).limit(limit)).all()
