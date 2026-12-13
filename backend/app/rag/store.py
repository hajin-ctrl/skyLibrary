"""Operator-only staging writes, publication-gated reads. Never approve or activate content."""
from hashlib import sha256
import json
from uuid import UUID
from sqlalchemy import select,insert,text,bindparam
from backend.app.models.schema import TABLES as T
from backend.app.models.vector import Vector,VECTOR_DRIVER_AVAILABLE
from backend.app.content.pipeline import digest,uid,extract,register_document,_ensure,official_url,ROOT
from .chunking import chunks
from .embedding import MODEL,DIM,vector,vector_digest,RagUnavailable
from .ranking import MAX_CORPUS,RANK_VERSION

POLICY='task10-education-only-v1'

def prepare(source,path,permission,embedder,*,max_bytes=1800,overlap_bytes=180):
    # Exact original re-extraction, explicit education-only rights, not a self-approval mechanism.
    if permission.get('allow_private_embedding') is not True or permission.get('scope')!='education_only' or not str(permission.get('embedding_evidence','')).strip() or permission.get('contains_emergency_procedures') is not False: raise ValueError('separate education-only embedding permission required')
    if not path.resolve().is_relative_to((ROOT/'data/raw').resolve()): raise ValueError('original outside private raw directory')
    from backend.app.content.task22 import intake, stage_preflight, verify_receipt
    prepared=intake(source,path,permission,root=ROOT)
    stage_preflight(source,prepared,permission)
    mapping=permission.get('category_ids_by_grade')
    if not source['grades'] or not isinstance(mapping,dict) or set(mapping)!=set(source['grades']) or any(not isinstance(v,list) or not v or len(v)>100 or len(set(v))!=len(v) for v in mapping.values()): raise ValueError('reviewed grade/category mapping required')
    mapping={g:sorted(str(UUID(v)) for v in ids) for g,ids in mapping.items()}
    if permission.get('prepared_sha256')!=digest(prepared).hex() or not str(permission.get('mapping_evidence','')).strip(): raise ValueError('exact extraction and mapping evidence required')
    cs=chunks(prepared['sections'],max_bytes=max_bytes,overlap_bytes=overlap_bytes)
    records=[]
    for c in cs:
        e=embedder.embed(c.body)
        if not 1<=e.token_count<=800: raise ValueError('model count exceeds chunk budget; reduce byte budget')
        records.append((c,e))
    verify_receipt(source,path,permission,root=ROOT,required=('private_extraction','rag_use'))
    return prepared,mapping,records

def stage(s,documents,embedder,release_no):
    """documents: (source, path, permission, prepared, mapping, [(Chunk,Embedded)]).
    All writes in caller transaction. No public status changes. Fresh release number required.
    """
    if s.bind.dialect.name!='postgresql' or not VECTOR_DRIVER_AVAILABLE: raise RagUnavailable('PostgreSQL and pgvector required')
    if type(release_no) is not int or release_no<1 or not documents: raise ValueError('empty or invalid release')
    if s.execute(select(T['rag_index_versions'].c.id).where(T['rag_index_versions'].c.release_no==release_no)).first(): raise ValueError('release exists; choose new release number')
    model_id=uid('task10-model',MODEL,embedder.digest)
    _ensure(s,'embedding_models',{'id':model_id},dict(id=model_id,model_name=MODEL,model_digest=embedder.digest,dimension=DIM,config={'adapter':'ollama-embed-v1','truncate':False}))
    manifest={}; members=[]; doc_ids=set()
    for source,path,permission,prepared,mapping,records in documents:
        from backend.app.content.task22 import verify_receipt, stage_preflight, receipt_digest
        verify_receipt(source,path,permission,root=ROOT,required=('private_extraction','rag_use'))
        stage_preflight(source,prepared,permission)
        if prepared['file_sha256']!=permission['sha256']: raise ValueError('original changed before staging')
        vid=UUID(register_document(s,source,prepared,path))
        if vid in doc_ids: raise ValueError('duplicate document')
        doc_ids.add(vid)
        # Never change mapping underneath an earlier release.
        mapping_table=T['content_category_mappings']
        existing={(g,str(i)) for g,i in s.execute(select(mapping_table.c.grade_code,mapping_table.c.category_id).where(mapping_table.c.version_id==vid)).all()}
        expected={(g,i) for g,ids in mapping.items() for i in ids}
        if existing and existing!=expected: raise ValueError('mapping changed; new reviewed document version required')
        # Exact DB category identity; human verification of official taxonomy is external.
        for grade,ids in mapping.items():
            for i in ids:
                cid=UUID(i)
                if not s.execute(select(T['education_categories'].c.id).where(T['education_categories'].c.id==cid,T['education_categories'].c.grade_code==grade)).first(): raise ValueError('category not registered for grade')
                _ensure(s,'content_category_mappings',{'version_id':vid,'category_id':cid},dict(version_id=vid,category_id=cid,grade_code=grade))
        for c,e in records:
            chunk_id=uid('task10-chunk',str(vid),c.ordinal,c.body_sha256,c.locator)
            emb_id=uid('task10-embedding',str(chunk_id),str(model_id))
            _ensure(s,'rag_chunks',{'id':chunk_id},dict(id=chunk_id,document_version_id=vid,ordinal=c.ordinal,body=c.body,locator=c.locator,token_count=e.token_count,body_sha256=bytes.fromhex(c.body_sha256)))
            # Avoid comparing numpy arrays from pgvector using generic _ensure.
            old=s.execute(select(T['rag_embeddings'].c.embedding).where(T['rag_embeddings'].c.id==emb_id)).scalar_one_or_none()
            v=vector(e.values)
            if old is None: s.execute(insert(T['rag_embeddings']).values(id=emb_id,chunk_id=chunk_id,model_id=model_id,dimension=DIM,embedding=v))
            elif vector_digest([float(x) for x in old])!=vector_digest(v): raise ValueError('embedding differs; new model version required')
            manifest[str(chunk_id)]={'document':str(vid),'hash':c.body_sha256,'locator':c.locator,'embedding':str(emb_id),'source':str(uid('source',source['agency'],source['url'])),'mapping':mapping,'file_sha256':prepared['file_sha256'],'rights_sha256':digest(permission).hex(),'rights_receipt_sha256':receipt_digest(permission),'prepared_sha256':digest(prepared).hex(),'source_url':source['url'],'source_agency':source['agency'],'vector_sha256':vector_digest(v)}
            members.append((chunk_id,emb_id))
    if not members or len(members)>MAX_CORPUS: raise ValueError('release size exceeds exact-search limit')
    idx=uid('task10-release',release_no)
    config={'policy':POLICY,'rank':RANK_VERSION,'manifest':manifest,'manifest_sha256':digest(manifest).hex()}
    s.execute(insert(T['rag_index_versions']).values(id=idx,model_id=model_id,release_no=release_no,status='staging',config=config))
    s.execute(insert(T['rag_index_members']),[dict(index_id=idx,model_id=model_id,chunk_id=c,embedding_id=e) for c,e in members])
    return idx

# Staging deliberately cannot use the public evidence tool. Public branch uses approved view.
def candidate_statement(public):
    source='skylibrary.public_rag_candidates p' if public else '''(SELECT m.index_id,m.chunk_id,m.embedding_id,c.body,c.locator,c.document_version_id,e.embedding FROM skylibrary.rag_index_members m JOIN skylibrary.rag_chunks c ON c.id=m.chunk_id JOIN skylibrary.rag_embeddings e ON e.id=m.embedding_id JOIN skylibrary.rag_index_versions i ON i.id=m.index_id WHERE i.status='staging') p'''
    extra=" AND d.extraction_status='passed'" if public else ''
    return text('''WITH RECURSIVE cats AS (
      SELECT id,depth FROM skylibrary.education_categories WHERE id=CAST(:category AS uuid) AND grade_code=:grade
      UNION ALL SELECT c.id,c.depth FROM skylibrary.education_categories c JOIN cats x ON c.parent_id=x.id WHERE c.grade_code=:grade AND c.depth=x.depth+1 AND c.depth<=3
    ) SELECT p.chunk_id,p.embedding_id,p.body,p.locator,p.document_version_id,d.file_sha256,v.body_hash,
        CAST(p.embedding AS text) AS embedding_text, p.embedding <=> CAST(:query AS vector) AS distance
      FROM '''+source+''' JOIN skylibrary.rag_documents d ON d.id=p.document_version_id JOIN skylibrary.content_versions v ON v.id=d.id AND v.kind='rag_document'
      WHERE p.index_id=:idx AND EXISTS (SELECT 1 FROM skylibrary.content_grade_mappings g WHERE g.version_id=p.document_version_id AND g.grade_code=:grade)
      AND EXISTS (SELECT 1 FROM skylibrary.content_category_mappings g WHERE g.version_id=p.document_version_id AND g.grade_code=:grade AND (CAST(:category AS uuid) IS NULL OR g.category_id IN (SELECT id FROM cats)))'''+extra+''' ORDER BY p.chunk_id LIMIT 10001''').bindparams(bindparam('query',type_=Vector(DIM)),bindparam('idx',type_=T['rag_index_versions'].c.id.type),bindparam('category',type_=T['education_categories'].c.id.type))

class RagStore:
    def __init__(self,s): self.s=s
    def release(self,index_id=None,*,public=True):
        t=T['rag_index_versions']; m=T['embedding_models']; stmt=select(t,m.c.model_name,m.c.model_digest).join(m,t.c.model_id==m.c.id).where(t.c.status==('active' if public else 'staging'))
        if public: stmt=stmt.where(t.c.approved_by.is_not(None),t.c.approved_at.is_not(None),t.c.activated_at.is_not(None))
        if index_id is not None: stmt=stmt.where(t.c.id==index_id)
        r=self.s.execute(stmt).mappings().one_or_none()
        if r is None: return None
        cfg=r['config']; manifest=cfg.get('manifest')
        if r['model_name']!=MODEL or cfg.get('policy')!=POLICY or cfg.get('rank')!=RANK_VERSION or not isinstance(manifest,dict) or not 1<=len(manifest)<=MAX_CORPUS or cfg.get('manifest_sha256')!=digest(manifest).hex(): raise RagUnavailable('unrecognized index manifest')
        return r
    def rows(self,release,query,grade,category,*,public=True):
        if not VECTOR_DRIVER_AVAILABLE: raise RagUnavailable('pgvector unavailable')
        if grade not in ('E12','E34','E56','M','H'): raise ValueError('explicit grade required')
        rows=self.s.execute(candidate_statement(public),dict(idx=release['id'],query=vector(query),grade=grade,category=category)).mappings().all()
        if len(rows)>MAX_CORPUS: raise RagUnavailable('corpus exceeds exact-search limit')
        # Batch category mappings to avoid one SQL query per chunk.
        mappings=T['content_category_mappings']; by_doc={}
        if rows:
            doc_ids={r['document_version_id'] for r in rows}
            for doc,g,i in self.s.execute(select(mappings.c.version_id,mappings.c.grade_code,mappings.c.category_id).where(mappings.c.version_id.in_(doc_ids))).all():
                by_doc.setdefault(doc,set()).add((g,str(i)))
        return [{k:v for k,v in r.items() if k!='embedding_text'} for r in rows if self.valid_row(release,r,grade,by_doc.get(r['document_version_id'],set()))]
    def valid_row(self,release,row,grade,actual_mappings):
        x=release['config']['manifest'].get(str(row['chunk_id']))
        if not x or x['document']!=str(row['document_version_id']) or x['embedding']!=str(row['embedding_id']) or x['hash']!=sha256(row['body'].encode()).hexdigest() or x['locator']!=row['locator'] or x['file_sha256']!=bytes(row['file_sha256']).hex() or x['prepared_sha256']!=bytes(row['body_hash']).hex() or grade not in x['mapping']: return False
        try:
            if vector_digest(json.loads(row['embedding_text']))!=x['vector_sha256']: return False
        except (ValueError,TypeError,RagUnavailable,KeyError): return False
        expected={(g,i) for g,ids in x['mapping'].items() for i in ids}
        if actual_mappings!=expected: return False
        return True
    def evidence(self,release,row):
        x=release['config']['manifest'][str(row['chunk_id'])]; cs=T['content_sources']; vs=T['content_version_sources']
        sources=self.s.execute(select(cs).join(vs,cs.c.id==vs.c.source_id).where(vs.c.version_id==row['document_version_id'],cs.c.source_status=='verified')).mappings().all()
        unique={str(v['id']):v for v in sources}
        if set(unique)!={x['source']}: raise RagUnavailable('source mismatch')
        src=unique[x['source']]; official_url(src['canonical_url'])
        if src['canonical_url']!=x['source_url'] or src['agency']!=x['source_agency'] or src['fetched_at'] is None: raise RagUnavailable('source fetch time required')
        # Final public citation check binds current approval and the exact source receipt.
        from backend.app.models.admin_runtime import source_evidence
        from backend.app.services.admin_content import stored_scope,raw_path
        from backend.app.content.task22 import verify_receipt,receipt_digest
        from backend.app.repositories.learning import LearningRepository
        from backend.app.core.auth_crypto import now
        try:
            LearningRepository(self.s).resolve('rag_document',version_id=row['document_version_id'])
            ev=self.s.execute(select(source_evidence).where(source_evidence.c.source_id==src['id'])).mappings().one_or_none()
            if not ev or ev['expires_at']<=now() or bytes(ev['original_sha256']).hex()!=x['file_sha256']:raise ValueError()
            rec=stored_scope(ev)
            if rec['reviewed_by']!=str(ev['verified_by']) or receipt_digest(rec)!=x.get('rights_receipt_sha256'):raise ValueError()
            verify_receipt({'id':str(src['id']),'url':src['canonical_url']},raw_path(ev['original_path']),rec,root=ROOT,required=('private_extraction','rag_use','online_display'))
        except (ValueError,KeyError,TypeError,OSError) as exc:
            raise RagUnavailable('source receipt unavailable') from None
        except Exception as exc:
            from backend.app.core.errors import ServiceError
            if isinstance(exc,ServiceError):raise RagUnavailable('source receipt unavailable') from None
            raise
        from backend.contracts.models import Evidence
        return Evidence(chunk_id=row['chunk_id'],document_version_id=row['document_version_id'],source_id=src['id'],agency=src['agency'],title=src['title'],source_url=src['canonical_url'],published_on=src['published_on'],fetched_at=src['fetched_at'],locator=row['locator'],excerpt=row['body'])
