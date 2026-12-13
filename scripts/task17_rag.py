"""Trusted operator: existing uploaded draft -> private staging index, not public.
Use task14_admin extraction-pass, seal/review/publish and index evaluate/approve/activate separately.
"""
import argparse,json
from pathlib import Path
from uuid import UUID,uuid4
from backend.app.core.config import get_settings
from backend.app.core.db import transaction
from backend.app.content.pipeline import ROOT,digest
from backend.app.content.task22 import intake
from backend.app.rag.store import prepare
from backend.app.rag.embedding import OllamaEmbedding
from backend.app.rag.admin_ingest import snapshot,materialize
from scripts.task14_admin import actor,record

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['extraction-hash','stage']);p.add_argument('version',type=UUID);p.add_argument('permission');p.add_argument('--apply',action='store_true');a=p.parse_args()
    who=actor();rid=uuid4();permission=record(a.permission)
    with transaction() as s:snap=snapshot(s,who,rid,a.version,permission)
    path=Path(snap['path']);src=snap['source']
    if a.command=='extraction-hash':print(json.dumps({'prepared_sha256':digest(intake(src,path,permission,root=ROOT)).hex(),'publication':'UNPUBLISHED'}));return
    if not a.apply:print(json.dumps({'dry_run':True,'model_called':False,'publication':'UNPUBLISHED'}));return
    cfg=get_settings()
    with OllamaEmbedding(cfg.ollama_base_url,cfg.rag_embedding_digest) as emb:
        prepared,mapping,records=prepare(src,path,permission,emb)
        with transaction() as s:idx=materialize(s,who,rid,a.version,permission,snap,prepared,mapping,records,emb)
    print(json.dumps({'index_id':str(idx),'chunks':len(records),'extraction':'pending','publication':'UNPUBLISHED'}))
if __name__=='__main__':main()
