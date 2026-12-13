"""Operator-only CLI; default dry-run; never grants approval or publishes."""
import argparse,json
from hashlib import sha256
from pathlib import Path
from backend.app.content.pipeline import load_catalog,extract,register_drafts,register_document,ROOT,review_packet
from backend.app.core.config import get_settings
from backend.app.core.db import transaction

def main():
    p=argparse.ArgumentParser(); sp=p.add_subparsers(dest='command',required=True)
    sp.add_parser('validate'); h=sp.add_parser('hash'); h.add_argument('candidate_id'); rv=sp.add_parser('review'); rv.add_argument('record',type=Path); r=sp.add_parser('register'); r.add_argument('--apply',action='store_true')
    ex=sp.add_parser('extract'); ex.add_argument('source_id'); ex.add_argument('original',type=Path); ex.add_argument('permission',type=Path); ex.add_argument('--register',action='store_true')
    a=p.parse_args(); get_settings().assert_development(); src,items,emergencies=load_catalog()
    if a.command=='hash':
        from backend.app.content.pipeline import digest
        item=next(x for x in src+items+emergencies if x['id']==a.candidate_id); print(digest(item).hex()); return
    if a.command=='review':
        record=json.loads(a.record.read_text(encoding='utf8')); item=next(x for x in src+items+emergencies if x['id']==record['candidate_id']); result=review_packet(item,record)
        out=ROOT/'data/processed'/'reviews'; out.mkdir(parents=True,exist_ok=True)
        from uuid import uuid4
        path=out/f'{uuid4()}.json'
        with path.open('x',encoding='utf8') as f: json.dump(result,f,ensure_ascii=False,indent=2)
        print(json.dumps({'decision':result['decision'],'publication':'UNPUBLISHED','record':str(path.relative_to(ROOT))})); return
    if a.command=='validate' or (a.command=='register' and not a.apply):
        print(json.dumps({'source_metadata':len(src),'draft_items':len(items),'emergency_candidates':len(emergencies),'publications':0,'database_written':False})); return
    if a.command=='register':
        with transaction() as s: result=register_drafts(s,src,items,emergencies)
        print(json.dumps(result)); return
    source=next(x for x in src if x['id']==a.source_id); path=a.original.resolve()
    if not path.is_relative_to((ROOT/'data/raw').resolve()): raise ValueError('place rights-cleared original under data/raw')
    receipt=json.loads(a.permission.read_text(encoding='utf8'))
    from backend.app.content.task22 import intake
    try: prepared=intake(source,path,receipt,root=ROOT)
    except Exception as exc:
        from datetime import datetime,timezone
        from uuid import uuid4
        folder=ROOT/'data/processed'/'failures'; folder.mkdir(parents=True,exist_ok=True)
        # Log only source ID and exception class, not document text/paths/credentials.
        (folder/f'{uuid4()}.json').write_text(json.dumps({'source_id':source['id'],'failed_at':datetime.now(timezone.utc).isoformat(),'error_type':type(exc).__name__,'publication':'UNPUBLISHED'}),encoding='utf8')
        raise
    out=ROOT/'data/processed'/f"{source['id']}-{prepared['file_sha256']}.json"
    out.parent.mkdir(exist_ok=True); out.write_text(json.dumps(prepared,ensure_ascii=False,indent=2),encoding='utf8')
    result={'private_file':str(out.relative_to(ROOT)),'sections':len(prepared['sections']),'publication':'UNPUBLISHED'}
    if a.register:
        with transaction() as s:
            register_drafts(s,src,items,emergencies); result['draft_document_version']=register_document(s,source,prepared,path)
    print(json.dumps(result))
if __name__=='__main__': main()
