"""Private operator CLI. Never activates, publishes, or exports source text."""
import argparse,json
from pathlib import Path
from uuid import UUID
from backend.app.content.pipeline import ROOT,load_catalog,register_drafts,digest
from backend.app.core.config import get_settings
from backend.app.core.db import transaction
from backend.app.rag.embedding import OllamaEmbedding
from backend.app.rag.store import prepare,stage
from backend.app.rag.evaluation import evaluate_staging

def private_path(value):
    p=Path(value).resolve()
    if not p.is_relative_to((ROOT/'data/raw').resolve()) or not p.is_file(): raise ValueError('local file under data/raw required')
    return p

def private_json(value):
    p=private_path(value)
    if p.stat().st_size>4*1024*1024: raise ValueError('oversized JSON')
    return json.loads(p.read_text(encoding='utf-8'))

def main():
    parser=argparse.ArgumentParser(); sub=parser.add_subparsers(dest='cmd',required=True)
    sub.add_parser('status'); h=sub.add_parser('hash-extraction'); h.add_argument('path',type=Path)
    sub.add_parser('probe-model')
    b=sub.add_parser('stage'); b.add_argument('manifest'); b.add_argument('--apply',action='store_true'); b.add_argument('--release',type=int,required=True); b.add_argument('--max-bytes',type=int,default=1800); b.add_argument('--overlap-bytes',type=int,default=180)
    e=sub.add_parser('evaluate'); e.add_argument('index_id',type=UUID); e.add_argument('dataset'); e.add_argument('--apply',action='store_true')
    a=parser.parse_args(); cfg=get_settings(); cfg.assert_development()
    if a.cmd=='status':
        from sqlalchemy import select,func,text
        from backend.app.models.schema import TABLES as T
        with transaction() as s:
            counts={n:s.execute(select(func.count()).select_from(T[n])).scalar_one() for n in ('rag_documents','rag_chunks','rag_embeddings','rag_index_versions','rag_evaluation_runs')}
            counts['public_candidates']=s.execute(text('SELECT count(*) FROM skylibrary.public_rag_candidates')).scalar_one()
        print(json.dumps(counts)); return
    if a.cmd=='hash-extraction':
        p=a.path.resolve()
        if not p.is_relative_to((ROOT/'data/processed').resolve()) or p.stat().st_size>64*1024*1024: raise ValueError('private extraction path required')
        print(digest(json.loads(p.read_text(encoding='utf8'))).hex()); return
    if a.cmd in ('stage','evaluate') and not a.apply:
        private_json(a.manifest if a.cmd=='stage' else a.dataset)
        print(json.dumps({'dry_run':True,'database_written':False,'model_called':False,'publication':'UNPUBLISHED'}));return
    expected=cfg.rag_embedding_digest
    with OllamaEmbedding(cfg.ollama_base_url,expected) as emb:
        if a.cmd=='probe-model':
            out=emb.embed('SkyLibrary synthetic embedding probe')
            print(json.dumps({'dimension':len(out.values),'token_count':out.token_count,'model_digest':emb.digest})); return
        if a.cmd=='evaluate':
            with transaction() as s: result=evaluate_staging(s,a.index_id,emb,private_json(a.dataset))
            print(json.dumps(result)); return
        src,items,emergencies=load_catalog(); by_id={x['id']:x for x in src}
        manifest=private_json(a.manifest)
        if not isinstance(manifest,list) or not 1<=len(manifest)<=100: raise ValueError('1–100 documents required')
        docs=[]; total=0
        for row in manifest:
            source=by_id[row['source_id']]; path=private_path(row['original']); permission=private_json(row['permission'])
            p,m,r=prepare(source,path,permission,emb,max_bytes=a.max_bytes,overlap_bytes=a.overlap_bytes)
            total+=len(r)
            if total>10000: raise ValueError('release size exceeds exact-search limit')
            docs.append((source,path,permission,p,m,r))
        with transaction() as s:
            register_drafts(s,src,items,emergencies)
            index=stage(s,docs,emb,a.release)
        print(json.dumps({'index_id':str(index),'documents':len(docs),'chunks':sum(len(d[-1]) for d in docs),'status':'staging','publication':'UNPUBLISHED'}))
if __name__=='__main__':main()
