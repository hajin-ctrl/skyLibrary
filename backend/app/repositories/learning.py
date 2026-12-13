"""Approved catalog and owner-bound persistence queries; no implicit commits."""
from sqlalchemy import select, and_, or_, exists, func, table, column, tuple_
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy import Text, DateTime, Table, MetaData, Column
from backend.app.models.schema import TABLES as T
from backend.app.core.errors import ServiceError
from backend.app.core.auth_crypto import now

V=T['content_versions']; C=T['contents']; P=T['content_publications']; R=T['content_reviews']; S=T['content_sources']; VS=T['content_version_sources']; G=T['content_grade_mappings']; M=T['content_category_mappings']; CAT=T['education_categories']; VAL=T['video_validation_logs']
# View installed by migration 0002. Never select raw drafts for public content.
PUB=Table('published_content',MetaData(),Column('version_id',UUID(as_uuid=True)),Column('content_id',UUID(as_uuid=True)),Column('kind',Text),Column('publication_id',UUID(as_uuid=True)),schema='skylibrary')

def missing(): return ServiceError(404,'NOT_FOUND','요청한 자료를 찾을 수 없습니다.')
def unpublished(): return ServiceError(404,'NOT_PUBLISHED','공개된 자료를 찾을 수 없습니다.')
def invalid(): return ServiceError(409,'INVALID_STATE','자료 또는 처리 상태를 확인하세요.')

class LearningRepository:
    def __init__(self,s): self.s=s
    def rows(self,q): return list(self.s.execute(q).mappings())
    def one(self,q): return self.s.execute(q).mappings().one_or_none()
    def owned(self,table,id_col,uid,id_value,lock=False):
        q=select(table).where(table.c.user_id==uid,id_col==id_value)
        r=self.one(q.with_for_update() if lock else q)
        if not r: raise missing()
        return r
    def approved(self,kind):
        # View plus strict current review, latest video validation and usable verified source fields.
        t=now(); later=R.alias('later_review'); vv=VAL.alias('latest_video_validation')
        review_newer=exists(select(1).select_from(later).where(later.c.version_id==V.c.id,or_(later.c.created_at>R.c.created_at,and_(later.c.created_at==R.c.created_at,later.c.id>R.c.id)))).correlate(V,R)
        invalid_source=exists(select(1).select_from(VS.join(S,VS.c.source_id==S.c.id)).where(VS.c.version_id==V.c.id,or_(S.c.source_status!='verified',S.c.fetched_at.is_(None),~S.c.canonical_url.like('https://%')))).correlate(V)
        q=select(V.c.id.label('version_id'),V.c.content_id,V.c.version_no,V.c.title).select_from(V.join(PUB,PUB.c.version_id==V.c.id).join(P,P.c.id==PUB.c.publication_id).join(R,R.c.id==P.c.review_id).join(C,C.c.id==V.c.content_id)).where(V.c.kind==kind,PUB.c.kind==kind,P.c.revoked_at.is_(None),P.c.published_at<=t,or_(P.c.expires_at.is_(None),P.c.expires_at>t),C.c.archived_at.is_(None),V.c.sealed_at.is_not(None),R.c.version_id==V.c.id,R.c.decision=='approved',R.c.reviewed_hash==V.c.body_hash,~review_newer,~invalid_source)
        if kind=='video':
            latest=select(vv.c.result).where(vv.c.video_version_id==V.c.id).order_by(vv.c.created_at.desc(),vv.c.id.desc()).limit(1).scalar_subquery().correlate(V)
            q=q.where(latest=='pass')
        return q
    def require_current_rights(self,vid):
        # Read-time gate shared with the administrator seal/publish checks.
        # File/permission failures are not user-visible content or filesystem errors.
        from backend.app.services.admin_content import verify_version_sources
        try:
            verify_version_sources(self.s,vid)
        except (ServiceError,ValueError,TypeError,KeyError,OSError,AttributeError):
            raise unpublished() from None
    def resolve(self,kind,*,content_id=None,version_id=None,lock=False):
        q=self.approved(kind)
        if content_id is not None: q=q.where(V.c.content_id==content_id)
        if version_id is not None: q=q.where(V.c.id==version_id)
        if lock:
            # Coordinate writes and future publisher/revoker via version + publication locks.
            q=q.with_for_update(of=[V,P])
        r=self.one(q)
        if not r: raise unpublished()
        if kind in ('video','quiz','simulation','card_news'): self.require_current_rights(r['version_id'])
        return r
    def is_approved(self,kind,vid):
        if self.one(self.approved(kind).where(V.c.id==vid)) is None:return False
        if kind in ('video','quiz','simulation','card_news'):
            try:self.require_current_rights(vid)
            except ServiceError:return False
        return True
    def catalog(self,kind,grade,category,qtext):
        q=self.approved(kind)
        if category is not None:
            cat=self.one(select(CAT).where(CAT.c.id==category))
            if not cat or (grade and cat['grade_code']!=grade): raise missing()
            grade=cat['grade_code']
            # Parent filters include descendant categories (max depth 3); bound IDs only.
            child=select(CAT.c.id).where(CAT.c.parent_id==category,CAT.c.grade_code==grade)
            grandchild=select(CAT.c.id).where(CAT.c.parent_id.in_(child),CAT.c.grade_code==grade)
            q=q.where(exists(select(1).select_from(M).where(M.c.version_id==V.c.id,M.c.grade_code==grade,or_(M.c.category_id==category,M.c.category_id.in_(child),M.c.category_id.in_(grandchild)))).correlate(V))
        if grade: q=q.where(exists(select(1).select_from(G).where(G.c.version_id==V.c.id,G.c.grade_code==grade)).correlate(V))
        if qtext: q=q.where(V.c.title.icontains(qtext,autoescape=True))
        return q
    def sources(self,vid):
        return self.rows(select(S.c.id.label('source_id'),S.c.agency,S.c.title,S.c.canonical_url.label('source_url'),S.c.published_on,S.c.fetched_at,VS.c.locator).select_from(VS.join(S,VS.c.source_id==S.c.id)).where(VS.c.version_id==vid,S.c.source_status=='verified').order_by(S.c.id,VS.c.locator))
