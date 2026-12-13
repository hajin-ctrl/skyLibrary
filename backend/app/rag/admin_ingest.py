"""Bridge TASK-14 quarantine upload to TASK-10 private index. Operator MFA only.
Extract and embed outside DB transaction; recheck exact snapshot before staging.
Never mark extraction passed, seal, approve, publish or activate automatically.
"""
from pathlib import Path
from uuid import UUID,uuid4
from sqlalchemy import select,insert,update,delete,func
from backend.app.models.schema import TABLES as T
from backend.app.models.admin_runtime import source_evidence as SE
from backend.app.models.vector import VECTOR_DRIVER_AVAILABLE
from backend.app.services.admin_content import AdminContent,E,V,VS,G,M,audit,raw_path,fail
from backend.app.content.pipeline import ROOT,digest,uid,_ensure,extract
from backend.app.content.task22 import receipt_digest,verify_receipt
from backend.app.rag.store import prepare,POLICY,RANK_VERSION,MODEL,MAX_CORPUS
from backend.app.rag.embedding import vector,vector_digest,DIM
from backend.app.core import auth_crypto as c
DOC=T['rag_documents'];CH=T['rag_chunks'];EM=T['rag_embeddings'];IDX=T['rag_index_versions'];MEM=T['rag_index_members']

def snapshot(s,actor,rid,vid,permission):
    svc=AdminContent(s,actor,rid);svc.authorize(E,True);v=svc.version(vid);doc=svc.row(DOC,DOC.c.id==vid)
    if v['kind']!='rag_document' or v['created_by']!=actor.user_id or v['sealed_at'] or svc.current(v['content_id'],'rag_document')['id']!=vid or not doc or doc['extraction_status']!='pending' or s.execute(select(CH.c.id).where(CH.c.document_version_id==vid)).first():raise fail()
    sources=svc.verified_sources(vid,required=('private_extraction','rag_use'));source_ids={r['id'] for r in sources}
    if len(source_ids)!=1:raise fail() # one exact original per document version
    src=sources[0];ev=svc.row(SE,SE.c.source_id==src['id']);sha=bytes(doc['file_sha256']).hex()
    if not ev or ev['verified_by']==actor.user_id or bytes(ev['original_sha256']).hex()!=sha or permission.get('reviewed_by')!=str(ev['verified_by']):raise fail()
    path=raw_path(doc['object_uri'].removeprefix('data/raw/'))
    if not doc['object_uri'].startswith('data/raw/') or path.stat().st_size>64*1024*1024 or __import__('hashlib').sha256(path.read_bytes()).hexdigest()!=sha:raise fail()
    from backend.app.services.admin_content import stored_scope
    try:
        if permission.get('prepared_by')!=str(actor.user_id) or receipt_digest(permission)!=receipt_digest(stored_scope(ev)):raise ValueError()
        verify_receipt({'id':str(src['id']),'url':src['canonical_url']},path,permission,root=ROOT,required=('private_extraction','rag_use'))
    except (ValueError,KeyError,TypeError,OSError):raise fail() from None
    grades=sorted(s.execute(select(G.c.grade_code).where(G.c.version_id==vid)).scalars());mapping={g:[] for g in grades}
    for g,i in s.execute(select(M.c.grade_code,M.c.category_id).where(M.c.version_id==vid)).all():
        if g not in mapping:raise fail()
        mapping[g].append(str(i))
    mapping={g:sorted(ids) for g,ids in mapping.items()}
    if not grades or any(not ids for ids in mapping.values()) or permission.get('category_ids_by_grade')!=mapping:raise fail()
    source={'id':str(src['id']),'url':src['canonical_url'],'agency':src['agency'],'title':src['title'],'grades':grades}
    return {'source':source,'path':str(path),'mapping':mapping,'sha':sha,'content_hash':bytes(v['body_hash']).hex(),'evidence_expiry':ev['expires_at'].isoformat(),'permission_hash':digest(permission).hex()}

def materialize(s,actor,rid,vid,permission,snap,prepared,mapping,records,embedder):
    if s.bind.dialect.name!='postgresql' or not VECTOR_DRIVER_AVAILABLE:raise fail('UPSTREAM_UNAVAILABLE',503)
    if snapshot(s,actor,rid,vid,permission)!=snap or mapping!=snap['mapping'] or prepared['file_sha256']!=snap['sha'] or digest(prepared).hex()!=permission['prepared_sha256'] or not records or len(records)>MAX_CORPUS:raise fail('REVISION_CONFLICT')
    # Global admin advisory lock from snapshot serializes index release numbering.
    source=snap['source'];sid=UUID(source['id']);model_id=uid('task10-model',MODEL,embedder.digest)
    _ensure(s,'embedding_models',{'id':model_id},dict(id=model_id,model_name=MODEL,model_digest=embedder.digest,dimension=DIM,config={'adapter':'ollama-embed-v1','truncate':False}))
    manifest={};members=[];locators=set()
    for ch,e in records:
        cid=uid('task10-chunk',str(vid),ch.ordinal,ch.body_sha256,ch.locator);eid=uid('task10-embedding',str(cid),str(model_id));vec=vector(e.values)
        s.execute(insert(CH).values(id=cid,document_version_id=vid,ordinal=ch.ordinal,body=ch.body,locator=ch.locator,token_count=e.token_count,body_sha256=bytes.fromhex(ch.body_sha256)))
        s.execute(insert(EM).values(id=eid,chunk_id=cid,model_id=model_id,dimension=DIM,embedding=vec))
        manifest[str(cid)]={'document':str(vid),'hash':ch.body_sha256,'locator':ch.locator,'embedding':str(eid),'source':str(sid),'mapping':mapping,'file_sha256':snap['sha'],'rights_sha256':digest(permission).hex(),'rights_receipt_sha256':receipt_digest(permission),'prepared_sha256':digest(prepared).hex(),'source_url':source['url'],'source_agency':source['agency'],'vector_sha256':vector_digest(vec)}
        members.append((cid,eid));locators.add(ch.locator)
    if len(locators)>100:raise fail() # existing source response contract bound
    s.execute(delete(VS).where(VS.c.version_id==vid))
    for locator in sorted(locators):s.execute(insert(VS).values(id=uuid4(),version_id=vid,source_id=sid,locator=locator))
    s.execute(update(V).where(V.c.id==vid).values(body_hash=digest(prepared)))
    s.execute(update(DOC).where(DOC.c.id==vid).values(extractor_version=prepared['extractor_version']))
    no=(s.execute(select(func.max(IDX.c.release_no))).scalar_one() or 0)+1;index=uuid4()
    s.execute(insert(IDX).values(id=index,model_id=model_id,release_no=no,status='staging',config={'policy':POLICY,'rank':RANK_VERSION,'manifest':manifest,'manifest_sha256':digest(manifest).hex()}))
    s.execute(insert(MEM),[dict(index_id=index,model_id=model_id,chunk_id=i,embedding_id=e) for i,e in members]);audit(s,actor.user_id,'rag_quarantine_ingest',vid,rid)
    return index
