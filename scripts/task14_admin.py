"""Local trusted operator commands. Token obtained from existing MFA login, entered without echo.
No embedded key, no production approval, no source download. See guide for manual evidence prerequisites.
"""
import argparse,getpass,json,hashlib
from datetime import timedelta
from pathlib import Path
from uuid import UUID,uuid4
from sqlalchemy import select,update,delete
from cryptography.hazmat.primitives import serialization
from backend.app.core.config import get_settings
from backend.app.core.db import transaction
from backend.app.core import auth_crypto as crypto
from backend.app.services.auth import AuthService
from backend.app.services.admin_content import AdminContent,verify_source,revoke_source,admin_gate,E,R,fail,audit,raw_path,C,V,VS,put,lock
from backend.app.services.admin_jobs import queued_actor,finish,J,O,consume_one,schedule_daily
from backend.app.models.admin_runtime import requests
from backend.app.models.schema import TABLES as T
from backend.app.agent.graph import normalized
from backend.app.emergency.bundles import issue
from backend.contracts import models as d

def actor():
    admin_gate();return AuthService().principal(getpass.getpass('MFA-verified access token: '))
def record(path):
    p=Path(path).resolve()
    if p.stat().st_size>1_000_000:raise ValueError('oversize evidence')
    return json.loads(p.read_text(encoding='utf-8'))
def adopt(s,p,rid,vid):
    # Attach provenance to an unsealed TASK-10 operator-staged version only; never publish here.
    svc=AdminContent(s,p,rid);svc.authorize(E,True);v=svc.version(vid);c=svc.row(C,C.c.id==v['content_id']);doc=svc.row(T['rag_documents'],T['rag_documents'].c.id==vid)
    if v['kind']!='rag_document' or v['sealed_at'] or v['created_by'] or c['created_by'] or c['archived_at'] or not doc or doc['extraction_status']!='pending':raise fail()
    ch=T['rag_chunks'];mem=T['rag_index_members'];idx=T['rag_index_versions'];rows=svc.r.rows(select(idx).where(idx.c.status=='staging',idx.c.id.in_(select(mem.c.index_id).join(ch,ch.c.id==mem.c.chunk_id).where(ch.c.document_version_id==vid))).limit(2))
    if len(rows)!=1 or not any(x['document']==str(vid) and x['prepared_sha256']==bytes(v['body_hash']).hex() and x['file_sha256']==bytes(doc['file_sha256']).hex() for x in rows[0]['config'].get('manifest',{}).values()):raise fail()
    manifests=[x for x in rows[0]['config']['manifest'].values() if x['document']==str(vid)]
    links={(UUID(x['source']),x['locator']) for x in manifests}
    existing=set(s.execute(select(VS.c.source_id).where(VS.c.version_id==vid)).scalars())
    if not links or len(links)>100 or {a for a,b in links}!=existing:raise fail()
    s.execute(delete(VS).where(VS.c.version_id==vid))
    for sid,locator in sorted(links,key=lambda x:(str(x[0]),x[1])):put(s,'content_version_sources',id=uuid4(),version_id=vid,source_id=sid,locator=locator)
    s.execute(update(V).where(V.c.id==vid).values(created_by=p.user_id));s.execute(update(C).where(C.c.id==v['content_id']).values(created_by=p.user_id));audit(s,p.user_id,'adopt_staged_rag',vid,rid)
def extraction(s,p,rid,vid,proof):
    svc=AdminContent(s,p,rid);svc.authorize(R,True);v=svc.version(vid);svc.independent(v);doc=svc.row(T['rag_documents'],T['rag_documents'].c.id==vid)
    if not doc or v['sealed_at'] or doc['extraction_status']!='pending' or proof.get('version_id')!=str(vid) or proof.get('file_sha256')!=bytes(doc['file_sha256']).hex() or proof.get('prepared_sha256')!=bytes(v['body_hash']).hex() or proof.get('extraction')!='PASS' or not proof.get('evidence_ref','').strip():raise fail()
    path=raw_path(doc['object_uri'].removeprefix('data/raw/'))
    if not path.is_file() or path.stat().st_size>64*1024*1024 or hashlib.sha256(path.read_bytes()).digest()!=bytes(doc['file_sha256']):raise fail()
    svc.verified_sources(vid)
    ch=T['rag_chunks'];mem=T['rag_index_members'];idx=T['rag_index_versions'];r=svc.r.rows(select(idx).where(idx.c.status=='staging',idx.c.id.in_(select(mem.c.index_id).join(ch,ch.c.id==mem.c.chunk_id).where(ch.c.document_version_id==vid))).limit(1))
    if not r:raise fail()
    s.execute(update(T['rag_documents']).where(T['rag_documents'].c.id==vid).values(extraction_status='passed'));audit(s,p.user_id,'rag_extraction_pass',vid,rid)
def aliases(s,p,rid,vid,values):
    svc=AdminContent(s,p,rid);svc.authorize(E,True);v=svc.version(vid);t=T['emergency_protocol_versions'];r=svc.row(t,t.c.id==vid)
    if not r or v['sealed_at'] or v['created_by']!=p.user_id or not isinstance(values,list) or len(values)>30 or any(not isinstance(x,str) or not normalized(x) or len(normalized(x))>200 for x in values):raise fail()
    a=[normalized(x) for x in values]
    if len(set(a))!=len(a):raise fail()
    old=r['required_facts'];facts=old.get('facts',[]) if isinstance(old,dict) else old
    s.execute(update(t).where(t.c.id==vid).values(required_facts={'facts':facts,'scenario_aliases':a}));audit(s,p.user_id,'protocol_aliases',vid,rid)
def sign_job(s,operator,rid,jid,key):
    svc=AdminContent(s,operator,rid);svc.authorize({'SUPER_ADMIN'},True);j=svc.row(J,J.c.id==jid);ev=svc.row(O,O.c.job_id==jid,O.c.event_type=='bundle_issue');req=s.execute(select(requests.c.payload).where(requests.c.job_id==jid)).scalar_one_or_none()
    if not j or not ev or not req or j['kind']!='bundle_issue' or j['status']!='queued' or ev['published_at'] or j['deadline']<=crypto.now() or j['user_id']==operator.user_id:raise fail()
    queued_actor(s,j,req);p=d.BundleIn.model_validate_json(json.dumps(req['input']))
    if p.expires_at<=crypto.now():raise fail()
    m=issue(s,p.protocol_version_ids,key,hours=24,expires_at=p.expires_at);finish(s,j,ev,'succeeded',result=m.bundle_id);audit(s,operator.user_id,'bundle_sign',m.bundle_id,rid,'bundle');return m.bundle_id

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    for name in ('verify-source','revoke-source','adopt-staged','extraction-pass','aliases','sign-bundle-job'):
        a=sub.add_parser(name);a.add_argument('id',type=UUID)
        if name in ('verify-source','extraction-pass','aliases'):a.add_argument('evidence')
        if name=='sign-bundle-job':a.add_argument('--key',required=True,type=Path)
    sub.add_parser('poll');sub.add_parser('schedule-daily')
    a=p.parse_args();cfg=get_settings();cfg.assert_development()
    if a.cmd=='poll':
        admin_gate()
        with transaction() as s:print({'processed':consume_one(s)})
        return
    if a.cmd=='schedule-daily':print({'job_id':str(schedule_daily())});return
    who=actor();rid=uuid4();key=None
    if a.cmd=='sign-bundle-job':
        if a.key.resolve().is_relative_to(Path.cwd().resolve()):raise ValueError('key outside project required')
        key=serialization.load_pem_private_key(a.key.read_bytes(),password=getpass.getpass('Signing key password: ').encode())
    with transaction() as s:
        if a.cmd=='verify-source':verify_source(s,who,rid,a.id,record(a.evidence))
        elif a.cmd=='revoke-source':revoke_source(s,who,rid,a.id)
        elif a.cmd=='adopt-staged':adopt(s,who,rid,a.id)
        elif a.cmd=='extraction-pass':extraction(s,who,rid,a.id,record(a.evidence))
        elif a.cmd=='aliases':aliases(s,who,rid,a.id,record(a.evidence))
        elif a.cmd=='sign-bundle-job':print({'bundle_id':str(sign_job(s,who,rid,a.id,key))})
    print('Committed; this is not production certification.')
if __name__=='__main__':main()
