"""Actual service tests with synthetic SQLite records; no real users or signed APK."""
import base64,json,hashlib
from datetime import timedelta
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select,insert,update,DateTime
from backend.app.main import app
from backend.app.services import privacy as p,release as r,auth as a,admin_jobs as aj
from backend.app.core import auth_crypto as c
from backend.app.core.config import Settings
from backend.app.core.errors import ServiceError
from backend.app.models.schema import TABLES as T
from backend.app.models.privacy_runtime import exports as X,metadata
from backend.tests.test_task07_auth import settings,db,register,AwareSQLite
from backend.tests.test_task14_admin import env,svc
from backend.contracts import models as d

@pytest.fixture
def private_db(db,monkeypatch,settings):
    service,tx,mails,pid=db
    settings[0].enable_privacy_test=True;settings[0].privacy_test_policy_id=str(pid)
    monkeypatch.setattr(p,'get_settings',lambda:settings[0])
    tables=[T[n] for n in ('jobs','idempotency_keys','notification_tokens','learning_progress','learning_history','quiz_results','simulation_sessions','quiz_answers','simulation_answers','simulation_results')];old=[]
    for t in tables+[X]:
        for col in t.c:
            if isinstance(col.type,DateTime):old.append((col,col.type));col.type=AwareSQLite()
    try:
        with tx() as s:
            s.connection().connection.create_function('octet_length',1,len)
            for t in tables:t.create(s.connection(),checkfirst=True)
            metadata.create_all(s.connection())
            s.execute(update(T['policy_versions']).where(T['policy_versions'].c.id==pid).values(policy_type='development_privacy_test'))
        # Each account accepts a synthetic policy through actual registration.
        u=register(service,mails,pid);v=register(service,mails,pid,'two','two@example.invalid')
        def principal(name):return service.principal(service.login(d.LoginIn(username=name,password='Sample!Pass9')).tokens.access_token)
        yield service,tx,principal('one'),principal('two')
    finally:
        for col,typ in old:col.type=typ

def test_all_new_default_gates():
    with TestClient(app) as cl:
        for method,path in [('POST','/users/me/export'),('GET','/users/me/export/'+str(uuid4())),('POST','/users/me/export/download'),('POST','/users/me/notifications'),('DELETE','/users/me/notifications'),('POST','/admin/app/versions')]:
            assert cl.request(method,'/api/v1'+path,json={}).status_code==403
        assert cl.get('/api/v1/app/version').status_code==404

def test_export_reauth_owner_single_use(private_db):
    svc_,tx,one,two=private_db;grant=svc_.reauth(one,d.ReauthIn(password='Sample!Pass9',action='export_data')).reauth_token
    with tx() as s:
        e=p.create(s,one,grant,'synthetic-key-123456789',uuid4());assert e.job.status=='succeeded' and e.download_token
        assert p.create(s,one,grant,'synthetic-key-123456789',uuid4())==e
        ciphertext=s.execute(select(X.c.ciphertext)).scalar_one();assert b'one@example.invalid' not in ciphertext
    with pytest.raises(ServiceError),tx() as s:p.status(s,two,e.job.id)
    with pytest.raises(ServiceError),tx() as s:p.download(s,two,e.download_token)
    with tx() as s:
        result=p.download(s,one,e.download_token);raw=base64.b64decode(result.archive_base64);assert hashlib.sha256(raw).hexdigest()==result.sha256
        data=json.loads(raw);assert data['account']['id']==str(one.user_id) and b'two@example.invalid' not in raw and b'password_hash' not in raw and b'token_digest' not in raw
    with pytest.raises(ServiceError),tx() as s:p.download(s,one,e.download_token)
    with tx() as s:assert s.execute(select(X.c.ciphertext)).scalar_one() is None

def test_notification_synthetic_consent_and_ownership(private_db):
    _,tx,one,two=private_db;token='test_'+('x'*32)
    with tx() as s:
        p.notification(s,one,token,True);p.notification(s,one,token,True)
        assert len(s.execute(select(p.N)).all())==1 and token.encode() not in s.execute(select(p.N.c.token_ciphertext)).scalar_one()
    with pytest.raises(ServiceError),tx() as s:p.notification(s,two,token,False)
    with pytest.raises(ServiceError),tx() as s:p.notification(s,one,'real-token',True)
    with tx() as s:p.notification(s,one,token,False);assert not s.execute(select(p.N)).first()

def test_expired_invalidation_is_retried(env,monkeypatch):
    from backend.app.agent import state
    with env[0].begin() as s:
        jid=svc(s,env,'admin').event('content_invalidate',uuid4());s.execute(update(T['jobs']).where(T['jobs'].c.id==jid).values(deadline=c.now()-timedelta(seconds=1),created_at=c.now()-timedelta(days=2)))
    monkeypatch.setattr(state,'invalidate_namespace',lambda: (_ for _ in ()).throw(RuntimeError('offline')))
    with env[0].begin() as s:
        assert aj.consume_one(s);assert s.execute(select(T['outbox_events'].c.published_at).where(T['outbox_events'].c.job_id==jid)).scalar_one() is None
    monkeypatch.setattr(state,'invalidate_namespace',lambda:None)
    with env[0].begin() as s:
        s.execute(update(T['outbox_events']).where(T['outbox_events'].c.job_id==jid).values(available_at=c.now()));assert aj.consume_one(s)
        assert s.execute(select(T['jobs'].c.status).where(T['jobs'].c.id==jid)).scalar_one()=='succeeded'

def test_signed_private_approval_tamper(tmp_path,monkeypatch):
    # Real ECDSA verification, synthetic bytes and stub inspector: NOT APK signature validation.
    from cryptography.hazmat.primitives import serialization,hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    key=ec.generate_private_key(ec.SECP256R1());pub=key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
    cfg=Settings(_env_file=None,enable_release_test=True,release_test_evidence_dir=str(tmp_path),release_test_approval_public_key=base64.b64encode(pub).decode(),release_test_origin='https://stage.example.invalid');monkeypatch.setattr(r,'get_settings',lambda:cfg)
    apk=tmp_path/'17.apk';apk.write_bytes(b'synthetic-not-apk');data=d.AppVersionIn(version_code=17,version_name='0.0.17-dev',min_supported_code=15,download_url='https://stage.example.invalid/private-debug/17.apk',sha256=hashlib.sha256(apk.read_bytes()).hexdigest());approver=uuid4();inspect={'package':'kr.skylibrary.app.dev','version_code':17,'version_name':'0.0.17-dev','certificate_sha256':'1'*64};record=data.model_dump()|inspect|{'approved_by':str(approver),'approved_at':(c.now()-timedelta(minutes=1)).isoformat(),'expires_at':(c.now()+timedelta(minutes=5)).isoformat(),'scope':'private_debug_only'};raw=json.dumps(record).encode();(tmp_path/'17.json').write_bytes(raw);(tmp_path/'17.sig').write_bytes(key.sign(raw,ec.ECDSA(hashes.SHA256())))
    assert r.proof(data,inspect=lambda _:inspect)==approver
    apk.write_bytes(b'tampered');with_error=lambda:r.proof(data,inspect=lambda _:inspect)
    with pytest.raises(ServiceError):with_error()

def test_admin_ingest_snapshot_and_hash(env,monkeypatch):
    # Existing uploaded version, no model or DB writes to index.
    from backend.tests.test_task14_admin import base,draft,scope_fixture
    from backend.app.services import admin_content as ac
    from backend.app.rag import admin_ingest as ingest
    from backend.app.content import pipeline
    monkeypatch.setattr(pipeline,'ROOT',env[3]);monkeypatch.setattr(ingest,'ROOT',env[3])
    data=b'<html><p>synthetic fixture</p></html>';sha=hashlib.sha256(data).hexdigest()
    upload=ac.upload(d.UploadIn(media_type='text/html',sha256=sha,payload_base64=base64.b64encode(data).decode()),env[1]['editor'].user_id)
    ver=draft(env,'rag_document',d.RagDraft(**base(env),upload_token=upload.upload_token));actor=env[1]['editor'];rid=uuid4()
    with env[0].begin() as s:
        doc=s.execute(select(T['rag_documents']).where(T['rag_documents'].c.id==ver.version_id)).mappings().one();sid=s.execute(select(T['content_version_sources'].c.source_id).where(T['content_version_sources'].c.version_id==ver.version_id)).scalar_one();path=doc['object_uri'].removeprefix('data/raw/');reviewer=env[1]['reviewer']
        scope=scope_fixture(env,sid,base(env)['sources'][0].source_url,sha)
        ac.verify_source(s,reviewer,rid,sid,dict(scope_record=scope,source_id=str(sid),source_url=base(env)['sources'][0].source_url,source_identity='PASS',freshness='PASS',usage_permission='PASS',original_path=path,original_sha256=sha,permission_ref='synthetic',review_ref='synthetic',fetched_at=c.now().isoformat(),expires_at=(c.now()+timedelta(days=1)).isoformat()))
    permission={**scope,'source_id':str(sid),'source_url':base(env)['sources'][0].source_url,'sha256':sha,'allow_private_extraction':True,'evidence':'synthetic','reviewed_by':str(reviewer.user_id),'category_ids_by_grade':{'H':[str(env[2])]}}
    with env[0].begin() as s:
        snap=ingest.snapshot(s,actor,rid,ver.version_id,permission);assert snap['sha']==sha and snap['source']['id']==str(sid)
        prepared=pipeline.extract(__import__('pathlib').Path(snap['path']),snap['source'],permission);assert prepared['publication']=='UNPUBLISHED'
        with pytest.raises(ServiceError):ingest.materialize(s,actor,rid,ver.version_id,permission,snap,prepared,snap['mapping'],[],None)
    with pytest.raises(ServiceError),env[0].begin() as s:ingest.snapshot(s,actor,rid,ver.version_id,permission|{'evidence':'wrong'})
    with env[0].begin() as s:assert s.execute(select(T['rag_documents'].c.extraction_status)).scalar_one()=='pending' and not s.execute(select(T['rag_index_versions'])).first()

def test_source_url_and_archive_hardening(tmp_path):
    from backend.app.content.pipeline import official_url,extract
    import zipfile
    for bad in ('https://www.schoolsafe24.or.kr/\npage','https://www.schoolsafe24.or.kr/#fragment','https://www.schoolsafe24.or.kr/\\evil','https://www.schoolsafe24.or.kr@evil.invalid/x'):
        with pytest.raises(ValueError):official_url(bad)
    z=tmp_path/'malformed.hwpx'
    with zipfile.ZipFile(z,'w') as f:f.writestr('../escape.xml','synthetic');f.writestr('Contents/section0.xml','<p><t>synthetic</t></p>')
    src={'id':'fixture','url':'https://www.schoolsafe24.or.kr/test-fixture'};perm={'source_id':'fixture','source_url':src['url'],'sha256':hashlib.sha256(z.read_bytes()).hexdigest(),'allow_private_extraction':True,'evidence':'synthetic','reviewed_by':'fixture'}
    with pytest.raises(ValueError):extract(z,src,perm)
