"""Real PostgreSQL integration probe, fresh disposable development DB only; rollback all writes."""
from sqlalchemy import select,func,text
from backend.app.core.config import get_settings
from backend.app.core.db import transaction,check_database
from backend.app.content.pipeline import load_catalog,register_drafts,uid
from backend.app.models.schema import TABLES as T
from backend.app.repositories.learning import LearningRepository

class RollbackProbe(Exception): pass

def main():
    get_settings().assert_development()
    if not check_database(): raise RuntimeError('DB not ready')
    catalog=load_catalog()
    try:
        with transaction() as s:
            for n in ('users','content_sources','contents','education_categories','content_publications','rag_documents','emergency_protocol_versions'):
                if s.execute(select(func.count()).select_from(T[n])).scalar_one()!=0: raise RuntimeError('fresh disposable DB required')
            a=register_drafts(s,*catalog); assert a['new_draft_versions']==len(catalog[1])
            assert register_drafts(s,*catalog)['new_draft_versions']==0
            for i in catalog[1]: assert not LearningRepository(s).is_approved(i['kind'],uid('version',i['id'],1))
            for n in ('content_publications','content_reviews','video_validation_logs','rag_documents','emergency_protocol_versions','education_categories'):
                assert s.execute(select(func.count()).select_from(T[n])).scalar_one()==0
            raise RollbackProbe()
    except RollbackProbe: pass
    with transaction() as s:
        for n in ('content_sources','contents','content_versions'):
            assert s.execute(select(func.count()).select_from(T[n])).scalar_one()==0
    print('PASS: real PostgreSQL private registration/idempotency/public view/rollback; not expert or rights review')
if __name__=='__main__':main()
