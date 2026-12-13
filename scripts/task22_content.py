"""Operator-only local intake. No automatic publication or expert sign-off."""
import argparse,json
from pathlib import Path
from uuid import uuid4
from backend.app.content import pipeline as p
from backend.app.content import task22 as t
from backend.app.core.config import get_settings

def main():
    ap=argparse.ArgumentParser(); sp=ap.add_subparsers(dest='cmd',required=True)
    sp.add_parser('validate'); r=sp.add_parser('register-new'); r.add_argument('--apply',action='store_true')
    for name in ('extract-local','stage-check'):
        a=sp.add_parser(name); a.add_argument('source_id');a.add_argument('original');a.add_argument('permission');
    st=sp.add_parser('stage-private');st.add_argument('manifest');st.add_argument('--release',type=int,required=True);st.add_argument('--apply',action='store_true')
    a=ap.parse_args();cfg=get_settings();cfg.assert_development()
    if a.cmd=='validate': result=t.validate_audit()
    elif a.cmd=='register-new':
        t.validate_audit(); src,items,em=t.new_catalog()
        if a.apply:
            from backend.app.core.db import transaction
            with transaction() as s: result=p.register_drafts(s,src,items,em)
        else:result={'dry_run':True,'new_candidate_sources':len(src),'new_candidate_items':len(items),'database_written':False,'publication':'UNPUBLISHED'}
    elif a.cmd=='stage-private':
        result=stage_private(a.manifest,a.release,a.apply,cfg)
    else:
        src,_,_=p.load_catalog(); source=next((s for s in src if s['id']==a.source_id),None)
        if source is None:raise ValueError('existing TASK09 source ID required; new video/board metadata is not a RAG source')
        perm=t.local_file(a.permission,p.ROOT/'data/raw',4*1024*1024)
        record=json.loads(perm.read_text(encoding='utf8')); prepared=t.intake(source,a.original,record,root=p.ROOT)
        if a.cmd=='stage-check':result=t.stage_preflight(source,prepared,record)
        else:
            folder=p.ROOT/'data/processed/task22';folder.mkdir(parents=True,exist_ok=True)
            if not folder.resolve().is_relative_to((p.ROOT/'data/processed').resolve()) or folder.is_symlink():raise ValueError('unsafe output')
            path=folder/f'{uuid4()}.json'
            with path.open('x',encoding='utf8') as f:json.dump(prepared,f,ensure_ascii=False,indent=2)
            result={'private_extraction':str(path.relative_to(p.ROOT)),'prepared_sha256':p.digest(prepared).hex(),'sections':len(prepared['sections']),'publication':'UNPUBLISHED','database_written':False,'model_called':False}
    print(json.dumps(result,ensure_ascii=False,indent=2))
def stage_private(manifest_path,release,apply,cfg):
    """Preflight each original with exact evidence; optional real staging via existing adapter.
    Requires existing reviewed category mappings. No approval, activation, or publication.
    """
    if release<1:raise ValueError('positive release required')
    manifest=t.local_file(manifest_path,p.ROOT/'data/raw',4*1024*1024)
    rows=json.loads(manifest.read_text(encoding='utf8'))
    if not isinstance(rows,list) or not 1<=len(rows)<=100:raise ValueError('1–100 documents required')
    src,_,_=p.load_catalog(); byid={s['id']:s for s in src}; docs=[];seen=set()
    for r in rows:
        if not isinstance(r,dict) or set(r)!={'source_id','original','permission'} or r['source_id'] not in byid:raise ValueError('invalid source manifest')
        source=byid[r['source_id']]; path=t.local_file(r['original'],p.ROOT/'data/raw',p.MAX_BYTES)
        permission=t.local_file(r['permission'],p.ROOT/'data/raw',4*1024*1024)
        record=json.loads(permission.read_text(encoding='utf8')); prepared=t.intake(source,path,record,root=p.ROOT)
        t.stage_preflight(source,prepared,record)
        key=(source['id'],prepared['file_sha256'])
        if key in seen:raise ValueError('duplicate original')
        seen.add(key);docs.append((source,path,record,prepared))
    if not apply:return {'documents':len(docs),'status':'LOCAL_PRECHECK_ONLY','model_called':False,'database_written':False,'publication':'UNPUBLISHED'}
    from backend.app.models.vector import VECTOR_DRIVER_AVAILABLE
    if not VECTOR_DRIVER_AVAILABLE:raise RuntimeError('pgvector driver unavailable')
    from backend.app.rag.embedding import OllamaEmbedding
    from backend.app.rag.store import prepare,stage,MAX_CORPUS
    from backend.app.core.db import transaction
    # Actual model calls outside the DB write transaction. Re-extract with existing guard.
    with OllamaEmbedding(cfg.ollama_base_url,cfg.rag_embedding_digest) as emb:
        staged=[]; total=0
        for source,path,record,prepared in docs:
            pp,mapping,records=prepare(source,path,record,emb)
            if p.digest(pp)!=p.digest(prepared):raise ValueError('extraction changed')
            total+=len(records)
            if total>MAX_CORPUS:raise ValueError('corpus limit exceeded')
            staged.append((source,path,record,pp,mapping,records))
        # Recheck byte/evidence integrity and validity after model work, before committing.
        for source,path,record,prepared in docs:
            if p.digest(t.intake(source,path,record,root=p.ROOT))!=p.digest(prepared):raise ValueError('original or evidence changed')
        with transaction() as s:
            p.register_drafts(s,src,[],[])
            index=stage(s,staged,emb,release)
    return {'index_id':str(index),'documents':len(staged),'chunks':total,'status':'staging','publication':'UNPUBLISHED'}
if __name__=='__main__':main()
