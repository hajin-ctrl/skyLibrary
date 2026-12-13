"""Build a complete, staging-only corpus from independently checked immutable releases.
Never transfer evaluation, approval or activation. A missing document blocks the rebuild.
"""
from copy import deepcopy
from uuid import UUID, uuid4
from sqlalchemy import select, insert, func
from backend.app.models.schema import TABLES as T
from backend.app.content.pipeline import digest
from backend.app.rag.store import POLICY, RANK_VERSION, MAX_CORPUS
from backend.app.core.errors import ServiceError
from backend.app.services.admin_content import fail

IDX=T['rag_index_versions']; MEM=T['rag_index_members']; CH=T['rag_chunks']; EM=T['rag_embeddings']
MAX_RELEASES=200

def combine(expected, candidates):
    """expected: document UUID string -> complete set of chunk UUID strings.
    candidates: iterable of (checked manifest, checked member map).
    Choose a complete snapshot per document, not a partial set of chunks.
    """
    if not expected or any(not v for v in expected.values()): raise fail('CONTENT_SHORTAGE')
    if sum(map(len,expected.values()))>MAX_CORPUS: raise fail('CONTENT_SHORTAGE')
    flat=set().union(*expected.values())
    if len(flat)!=sum(map(len,expected.values())): raise fail()
    chosen={}; manifest={}; members={}
    for m, bindings in candidates:
        if set(m)!=set(bindings): raise fail()
        grouped={}
        for cid,z in m.items():
            if str(bindings[cid])!=z['embedding']: raise fail()
            grouped.setdefault(z['document'],set()).add(cid)
        for doc, ids in grouped.items():
            if doc not in expected or ids!=expected[doc]:continue
            if doc in chosen:
                # Same document/model must not have competing immutable provenance.
                if any(manifest[cid]!=m[cid] or members[cid]!=bindings[cid] for cid in ids):raise fail('REVISION_CONFLICT')
                continue
            chosen[doc]=True
            for cid in sorted(ids):manifest[cid]=deepcopy(m[cid]);members[cid]=bindings[cid]
    if set(chosen)!=set(expected): raise fail('CONTENT_SHORTAGE')
    return {'policy':POLICY,'rank':RANK_VERSION,'manifest':manifest,'manifest_sha256':digest(manifest).hex()},members

def rebuild(s,svc,model_id):
    # AdminJob already holds the same advisory lock as publication/revocation.
    # Query all current approved documents and every chunk; no silent truncation.
    approved=svc.r.approved('rag_document').subquery()
    docs=list(s.execute(select(approved.c.version_id).distinct().limit(MAX_CORPUS+1)).scalars())
    if not docs or len(docs)>MAX_CORPUS:raise fail('CONTENT_SHORTAGE')
    expected={str(vid):set() for vid in docs}
    rows=s.execute(select(CH.c.document_version_id,CH.c.id).join(approved,approved.c.version_id==CH.c.document_version_id).distinct().limit(MAX_CORPUS+1)).all()
    if len(rows)>MAX_CORPUS:raise fail('CONTENT_SHORTAGE')
    for vid,cid in rows:expected[str(vid)].add(str(cid))
    versions=svc.r.rows(select(IDX).where(IDX.c.model_id==model_id).order_by(IDX.c.release_no.desc()).limit(MAX_RELEASES+1))
    if len(versions)>MAX_RELEASES:raise fail('CONTENT_SHORTAGE') # explicit operator review, not incomplete corpus
    def candidates():
        for r in versions:
            try:
                svc.check_index(r)
            except (ServiceError,ValueError,KeyError,TypeError):
                # Old indexes containing revoked or corrupted documents are not reused.
                continue
            bindings={str(a['chunk_id']):a['embedding_id'] for a in svc.r.rows(select(MEM).where(MEM.c.index_id==r['id'],MEM.c.model_id==model_id))}
            yield r['config']['manifest'],bindings
    config,members=combine(expected,candidates())
    no=(s.execute(select(func.max(IDX.c.release_no))).scalar_one() or 0)+1;ident=uuid4()
    s.execute(insert(IDX).values(id=ident,model_id=model_id,release_no=no,status='staging',config=config))
    s.execute(insert(MEM),[dict(index_id=ident,model_id=model_id,chunk_id=UUID(cid),embedding_id=eid) for cid,eid in members.items()])
    svc.check_index(svc.row(IDX,IDX.c.id==ident))
    return ident
