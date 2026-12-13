"""Disposable PostgreSQL integration probe with synthetic vectors only. All writes roll back.
No network, real source text, actual expert approval or production publication.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from datetime import datetime,timezone,timedelta
from hashlib import sha256
import json
from sqlalchemy import select,insert,update,func,text
from backend.app.core.config import get_settings
from backend.app.core.db import transaction,check_database
from backend.app.models.schema import TABLES as T
from backend.app.content import pipeline as p
from backend.app.rag import store
from backend.app.rag.embedding import Embedded
from backend.app.rag.evaluation import evaluate_staging
from backend.app.rag.ranking import rank

class RollbackProbe(Exception): pass
class SyntheticEmbedding:
    digest='a'*64
    def embed(self,text): return Embedded([1.0]+[0.0]*1023,8)

NAMES=('users','contents','content_sources','education_categories','rag_documents','rag_chunks','rag_embeddings','embedding_models','rag_index_versions','rag_evaluation_runs')
def empty(s):
    for n in NAMES:
        if s.execute(select(func.count()).select_from(T[n])).scalar_one()!=0: raise RuntimeError('fresh disposable DB required')

def main():
    get_settings().assert_development()
    if not check_database(): raise RuntimeError('database not ready')
    old_p,old_s=p.ROOT,store.ROOT
    try:
        with TemporaryDirectory(prefix='skylibrary-task10-fixture-') as temp:
            root=Path(temp); (root/'data/raw').mkdir(parents=True);p.ROOT=store.ROOT=root
            f=root/'data/raw/test.html';f.write_text('<p>합성 검색 실험 문장</p>',encoding='utf8')
            source={'id':'synthetic-fixture','agency':'SYNTHETIC ONLY','title':'SYNTHETIC ONLY','url':'https://www.schoolsafe24.or.kr/skylibrary-synthetic-fixture-not-a-real-source','rights':'UNKNOWN','rights_note':'synthetic test, never publish','grades':['H'],'posted':None,'modified':None,'checked_on':None,'review':'PENDING_REVIEW','publication':'UNPUBLISHED'}
            try:
                with transaction() as s:
                    empty(s)
                    p.register_drafts(s,[source],[],[])
                    parent=None; cats=[]
                    for i in range(1,4):
                        k=uuid4(); s.execute(insert(T['education_categories']).values(id=k,grade_code='H',parent_id=parent,depth=i,code=f'fixture{i}',label='synthetic'));parent=k;cats.append(k)
                    permission={'source_id':source['id'],'source_url':source['url'],'sha256':sha256(f.read_bytes()).hexdigest(),'allow_private_extraction':True,'evidence':'synthetic only','reviewed_by':'fixture','allow_private_embedding':True,'scope':'education_only','embedding_evidence':'synthetic only','contains_emergency_procedures':False,'mapping_evidence':'synthetic','category_ids_by_grade':{'H':[str(cats[-1])]}}
                    permission['prepared_sha256']=p.digest(p.extract(f,source,permission)).hex()
                    em=SyntheticEmbedding(); a,m,r=store.prepare(source,f,permission,em)
                    index=store.stage(s,[(source,f,permission,a,m,r)],em,1)
                    repo=store.RagStore(s); rel=repo.release(index,public=False); assert rel is not None
                    assert repo.release() is None
                    assert s.execute(text('SELECT count(*) FROM skylibrary.public_rag_candidates')).scalar_one()==0
                    q=em.embed('합성 검색').values
                    hits=rank('합성 검색',repo.rows(rel,q,'H',cats[0],public=False));assert len(hits)==1 and abs(hits[0]['distance'])<1e-6
                    assert not repo.rows(rel,q,'M',None,public=False)
                    assert not repo.rows(rel,q,'H',uuid4(),public=False)
                    vid=hits[0]['document_version_id']
                    metrics=evaluate_staging(s,index,em,{'kind':'synthetic','review_evidence':'synthetic only','cases':[{'query':'합성 검색','grade':'H','category_id':str(cats[0]),'expected_document_versions':[str(vid)]}]})
                    assert metrics['hit_at_5']==1 and metrics['release_eligible'] is False
                    assert s.execute(select(T['rag_evaluation_runs'].c.result)).scalar_one()=='invalid'
                    # Deliberate synthetic tamper (transaction never commits) must disappear from search.
                    s.execute(update(T['rag_chunks']).where(T['rag_chunks'].c.id==hits[0]['chunk_id']).values(body='changed'))
                    assert not repo.rows(rel,q,'H',cats[0],public=False)
                    assert s.execute(text('SELECT count(*) FROM skylibrary.public_rag_candidates')).scalar_one()==0
                    raise RollbackProbe()
            except RollbackProbe: pass
        with transaction() as s: empty(s)
    finally: p.ROOT=old_p;store.ROOT=old_s
    print(json.dumps({'result':'PASS','scope':'synthetic PostgreSQL staging, actual vector distance, grade/category filtering, evaluation, tamper and rollback; no model or real content verification'}))
if __name__=='__main__': main()
