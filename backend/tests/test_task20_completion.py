"""New isolated service tests. All accounts, tokens, data and transport responses are synthetic."""
from datetime import timedelta
from uuid import uuid4
import hashlib,json
import httpx,pytest
from sqlalchemy import select,insert,update,func
from backend.app.core import auth_crypto as c
from backend.app.core.errors import ServiceError
from backend.app.core.config import Settings
from backend.app.services import auth as a,admin_recovery as recovery,retention,privacy,release
from backend.app.models.schema import TABLES as T
from backend.app.rag.rebuild import combine
from backend.app.content.pipeline import digest
from backend.app.integrations import fcm_test
from backend.tests.test_task07_auth import db,settings,register
from backend.tests.test_task17_integration import private_db
from backend.tests.test_task19_release import versions
from backend.contracts import models as d

@pytest.fixture
def supervisors(db,settings,monkeypatch):
    service,tx,mails,pid=db;cfg=settings[0];cfg.enable_admin_test=True;cfg.enable_admin_recovery_test=True;cfg.enable_privacy_test=True;cfg.enable_synthetic_purge_test=True
    cfg.auth_test_email_allowlist+=',three@example.invalid,four@example.invalid'
    monkeypatch.setattr(recovery,'get_settings',lambda:cfg);monkeypatch.setattr(retention,'get_settings',lambda:cfg)
    users=[register(service,mails,pid,name,f'{name}@example.invalid') for name in ('one','two','three','four')]
    pairs=[]
    with tx() as s:
        for i,u in enumerate(users):
            uid=u.id;role='SUPER_ADMIN' if i<2 else 'ADMIN'
            s.execute(insert(a.UR).values(user_id=uid,role_code=role,granted_at=c.now()))
            s.execute(insert(a.A).values(id=uuid4(),user_id=uid,method='totp',credential_id=uuid4().bytes,encrypted_secret=c.seal(b'fixture-test-seed-000',str(uid)),created_at=c.now()))
            token=a.create_family(s,a.user_row(s,uid),True).access_token
            raw=c.opaque();a.challenge(s,'reauth:change_roles',uid,0,raw=raw)
            pairs.append((token,raw))
    approvals=[(service.principal(token),raw) for token,raw in pairs]
    return service,tx,users,approvals,pairs,cfg

def test_recovery_revoke_and_require_enrollment(supervisors):
    svc,tx,users,approvals,pairs,cfg=supervisors;uid=users[2].id
    with tx() as s:
        result=recovery.reset_mfa(s,approvals[:2],uid,0,uuid4());assert result['mfa_enrollment_required']
        assert not a.active_credential(s,uid) and a.user_row(s,uid)['auth_version']==1
    with pytest.raises(ServiceError):svc.principal(pairs[2][0])
    p=svc.principal(svc.login(d.LoginIn(username='three',password='Sample!Pass9')).tokens.access_token)
    assert p.roles==frozenset({'USER'}) and not p.mfa_verified
    with pytest.raises(ServiceError),tx() as s:recovery.reset_mfa(s,approvals[:2],users[3].id,0,uuid4())

def test_recovery_requires_independent_live_supervisors(supervisors):
    _,tx,users,approvals,_,cfg=supervisors
    for pair,uid,ver in (([approvals[0]]*2,users[2].id,0),(approvals[:2],users[0].id,0),(approvals[:2],users[2].id,9),(approvals[1:3],users[3].id,0)):
        with pytest.raises(ServiceError),tx() as s:recovery.reset_mfa(s,pair,uid,ver,uuid4())
    with tx() as s:
        assert a.active_credential(s,users[2].id) and a.user_row(s,users[2].id)['auth_version']==0
        assert s.execute(select(func.count()).select_from(a.C).where(a.C.c.used_at.is_not(None),a.C.c.kind=='reauth:change_roles')).scalar_one()==0
    cfg.enable_admin_recovery_test=False
    with pytest.raises(ServiceError),tx() as s:recovery.reset_mfa(s,approvals[:2],users[2].id,0,uuid4())

def test_superadmin_handoff_keeps_second_supervisor(supervisors):
    svc,tx,users,approvals,pairs,_=supervisors
    with tx() as s:recovery.handoff(s,approvals[:2],users[0].id,users[2].id,0,approvals[2],uuid4())
    with tx() as s:
        assert 'SUPER_ADMIN' not in a.roles(s,users[0].id)
        assert all('SUPER_ADMIN' in a.roles(s,users[i].id) for i in (1,2))
        assert all(a.user_row(s,users[i].id)['auth_version']==1 for i in (0,2))
    for i in (0,2):
        with pytest.raises(ServiceError):svc.principal(pairs[i][0])
    assert svc.principal(pairs[1][0]).mfa_verified

def test_handoff_wrong_successor_rolls_back(supervisors):
    _,tx,users,approvals,_,_=supervisors
    with pytest.raises(ServiceError),tx() as s:recovery.handoff(s,approvals[:2],users[0].id,users[2].id,0,approvals[3],uuid4())
    with tx() as s:assert 'SUPER_ADMIN' in a.roles(s,users[0].id) and 'SUPER_ADMIN' not in a.roles(s,users[2].id)

def test_private_debug_withdraw(supervisors,monkeypatch):
    _,tx,users,approvals,_,_=supervisors;monkeypatch.setattr(release,'release_gate',lambda:None)
    with tx() as s:
        release.V.create(s.connection());
        for n in (19,20):s.execute(insert(release.V).values(id=uuid4(),version_code=n,version_name=f'0.0.{n}-dev',min_supported_code=15,download_url=f'https://example.invalid/private-debug/{n}.apk',sha256=b'a'*32,status='released',released_at=c.now()))
    with pytest.raises(ServiceError),tx() as s:recovery.withdraw_debug(s,approvals[:2],20,'b'*64,uuid4())
    with tx() as s:assert recovery.withdraw_debug(s,approvals[:2],20,(b'a'*32).hex(),uuid4())['status']=='withdrawn'
    with pytest.raises(ServiceError),tx() as s:release.latest(s)
    with tx() as s:assert s.execute(select(release.V.c.status).where(release.V.c.version_code==19)).scalar_one()=='released'

def test_synthetic_purge_retains_receipt_pending_external(db,settings,monkeypatch):
    svc,tx,mails,pid=db;cfg=settings[0];cfg.enable_privacy_test=True;cfg.enable_synthetic_purge_test=True;monkeypatch.setattr(retention,'get_settings',lambda:cfg)
    u=register(svc,mails,pid);v=register(svc,mails,pid,'two','two@example.invalid')
    p=svc.principal(svc.login(d.LoginIn(username='one',password='Sample!Pass9')).tokens.access_token)
    grant=svc.reauth(p,d.ReauthIn(action='delete_account',password='Sample!Pass9'));receipt=svc.deletion(p,grant.reauth_token,'synthetic-purge-123456')
    # This fixture lacks all provenance tables. Only the guard is doubled; actual FK cascades and receipt are tested.
    monkeypatch.setattr(retention,'admin_provenance',lambda s,uid:True)
    with pytest.raises(ServiceError),tx() as s:retention.purge_synthetic_account(s,receipt.id,u.id)
    monkeypatch.setattr(retention,'admin_provenance',lambda s,uid:False)
    with pytest.raises(ServiceError),tx() as s:retention.purge_synthetic_account(s,receipt.id,v.id)
    with tx() as s:assert retention.purge_synthetic_account(s,receipt.id,u.id)['backup_and_external_erasure_verified'] is False
    assert svc.deletion_status(receipt.receipt_token).status=='running'
    with tx() as s:
        assert a.row(s,a.U,a.U.c.id==u.id) is None and a.row(s,a.U,a.U.c.id==v.id)
        assert a.row(s,a.D,a.D.c.id==receipt.id)['user_id'] is None
        assert not s.execute(select(a.E).where(a.E.c.email_normalized=='one@example.invalid')).first()

def test_retention_does_not_remove_unexpired_refresh_chain(db,settings,monkeypatch):
    svc,tx,mails,pid=db;cfg=settings[0];cfg.enable_privacy_test=True;cfg.enable_synthetic_purge_test=True;monkeypatch.setattr(retention,'get_settings',lambda:cfg)
    u=register(svc,mails,pid);t=svc.login(d.LoginIn(username='one',password='Sample!Pass9')).tokens;rotated=svc.refresh(t.refresh_token)
    with tx() as s:
        s.execute(update(a.F).where(a.F.c.token_digest==c.digest('refresh',t.refresh_token)).values(expires_at=c.now()-timedelta(seconds=1),created_at=c.now()-timedelta(days=1)))
        assert retention.expire_auth(s)['refresh_tokens']==0
    assert svc.principal(rotated.access_token).user_id==u.id

def test_export_includes_owned_child_sections(private_db):
    _,tx,one,two=private_db
    with tx() as s:
        data=json.loads(privacy.snapshot(s,a.user_row(s,one.user_id)))
        assert data['schema_version']==2 and 'quiz_answers' in data and 'simulation_results' in data and data['user_roles'][0]['role_code']=='USER'
        assert data['notification_tokens']==[] and 'authentication_secrets' in data['excluded_scopes']
        assert 'password_hash' not in json.dumps(data)

def candidate(doc,chunks):
    m={cid:{'document':doc,'embedding':str(uuid4()),'hash':'fixture'} for cid in chunks}
    return m,{cid:entry['embedding'] for cid,entry in m.items()}

def test_merge_multiple_documents_preserves_complete_manifest():
    a1,b1,b2=map(str,(uuid4(),uuid4(),uuid4()));a,b=map(str,(uuid4(),uuid4()))
    aa=candidate(a,[a1]);bb=candidate(b,[b1,b2]);config,mem=combine({a:{a1},b:{b1,b2}},[aa,bb])
    assert set(mem)=={a1,b1,b2} and config['manifest_sha256']==digest(config['manifest']).hex()
    assert 'approved_by' not in config and 'evaluation_run_id' not in config

def test_merge_never_uses_partial_or_revoked_or_conflicting():
    a,b=map(str,(uuid4(),uuid4()));a1,a2,b1=map(str,(uuid4(),uuid4(),uuid4()));aa=candidate(a,[a1,a2]);bb=candidate(b,[b1])
    with pytest.raises(ServiceError):combine({a:{a1,a2}},[candidate(a,[a1])])
    config,mem=combine({a:{a1,a2}},[aa,bb]);assert b1 not in mem
    with pytest.raises(ServiceError):combine({a:{a1,a2}},[aa,candidate(a,[a1,a2])])
    with pytest.raises(ServiceError):combine({a:{a1,a2},b:{b1}},[aa])

@pytest.fixture
def fcm(monkeypatch):
    token='synthetic_fixture_device_token_123456789';cfg=Settings(_env_file=None,enable_fcm_validation_test=True,fcm_test_project='fixture-test',fcm_test_token_sha256=hashlib.sha256(token.encode()).hexdigest());monkeypatch.setattr(fcm_test,'get_settings',lambda:cfg)
    return token,cfg

def test_fcm_only_validation_and_consent(fcm):
    token,cfg=fcm;bearer='synthetic_fixture_access_token';seen=[]
    def response(req):
        seen.append(req);assert req.url.host=='fcm.googleapis.com' and req.url.path=='/v1/projects/fixture-test/messages:send'
        assert req.headers['Authorization']=='Bearer '+bearer
        data=json.loads(req.content);assert data['validate_only'] is True and data['message']['token']==token and set(data['message']['data'])=={'kind'}
        return httpx.Response(200,json={'name':'projects/fixture-test/messages/fixture'})
    transport=httpx.MockTransport(response)
    assert fcm_test.validate_test_message(token,bearer,consent=True,transport=transport)=={'validated':True,'delivered':False}
    for t,consent in ((token,False),(token+'x',True)):
        with pytest.raises(ServiceError):fcm_test.validate_test_message(t,bearer,consent=consent,transport=transport)
    cfg.enable_fcm_validation_test=False
    with pytest.raises(ServiceError):fcm_test.validate_test_message(token,bearer,consent=True,transport=transport)
    assert len(seen)==1

@pytest.mark.parametrize('status',[302,401,429,500])
def test_fcm_refuses_redirects_and_failures(fcm,status):
    token,cfg=fcm
    with pytest.raises(ServiceError) as ex:fcm_test.validate_test_message(token,'synthetic_fixture_access_token',consent=True,transport=httpx.MockTransport(lambda _:httpx.Response(status,headers={'Location':'https://example.invalid/leak'},json={'error':'fixture'})))
    assert ex.value.code=='UPSTREAM_UNAVAILABLE'

from backend.tests.test_task14_admin import env,base,draft,attest_source,seal,proof,published,svc
from backend.app.repositories.learning import LearningRepository
from backend.app.services.learning import LearningService

def test_embed_approval_and_revocation(env):
    p=d.VideoDraft(**base(env),playback_type='embed',playback_url='https://www.youtube.com/embed/abcdefghijk')
    v=draft(env,'video',p);sid=attest_source(env,v);v=seal(env,v)
    with env[0].begin() as s:
        with pytest.raises(ServiceError):svc(s,env,'reviewer').review(proof(v,sid))
        assert not LearningRepository(s).is_approved('video',v.version_id)
        request=proof(v,sid);x=json.loads(request.review_note);x['source_rights'][str(sid)].update(embedded_playback=True,embed_evidence_ref='synthetic fixture only')
        r=svc(s,env,'reviewer').review(request.model_copy(update={'review_note':json.dumps(x)}))
        svc(s,env,'reviewer').video_validation(d.ValidateVideoIn(version_id=v.version_id,result='pass',source_ok=True,playback_ok=True,mapping_ok=True,license_ok=True,note='synthetic'))
    pub=published(env,v,r)
    with env[0].begin() as s:
        row=LearningRepository(s).resolve('video',version_id=v.version_id)
        assert LearningService(s).video(row).playback_url==p.playback_url
        assert not LearningService(s).video(row).tracking_supported
        svc(s,env,'admin').revoke(d.RevokeIn(publication_id=pub.id,reason='synthetic'))
        assert not LearningRepository(s).is_approved('video',v.version_id)

@pytest.mark.parametrize('url',['http://www.youtube.com/embed/abcdefghijk','https://www.youtube.com/embed/abcdefghijk?x=1','https://www.youtube.com.evil.invalid/embed/abcdefghijk','https://www.youtube.com@evil.invalid/embed/abcdefghijk','https://www.youtube.com/embed/../abcdefghijk'])
def test_embed_url_rejects_unapproved_navigation(url):
    from backend.app.content.video_embed import validate_url
    with pytest.raises(ServiceError):validate_url(url)

def test_rebuild_two_published_documents_and_revoke(env,monkeypatch):
    # Real repository/manifest checks against SQLite; vectors and source proofs are synthetic.
    import base64
    from backend.app.services import admin_content as ac
    from backend.app.rag.rebuild import rebuild
    from backend.app.rag.store import MODEL,POLICY,RANK_VERSION
    from backend.app.rag.embedding import vector_digest
    model=uuid4();vec=[1.0]+[0.0]*1023;pubs=[];docids=[]
    with env[0].begin() as s:
        ac.put(s,'embedding_models',id=model,model_name=MODEL,model_digest='sha256:'+'1'*64,dimension=1024,config={})
    for n in (1,2):
        raw=f'<html>synthetic fixture {n}</html>'.encode();sha=hashlib.sha256(raw).hexdigest();body=f'synthetic chunk {n}';bh=hashlib.sha256(body.encode()).digest();prepared=digest({'fixture':n});cid,eid,idx=uuid4(),uuid4(),uuid4()
        u=ac.upload(d.UploadIn(media_type='text/html',sha256=sha,payload_base64=base64.b64encode(raw).decode()),env[1]['editor'].user_id)
        b=base(env);b['sources']=[b['sources'][0].model_copy(update={'source_url':f'https://www.schoolsafe24.or.kr/fixture-test-only-{n}'})]
        v=draft(env,'rag_document',d.RagDraft(**b,upload_token=u.upload_token));vid=v.version_id;docids.append(vid)
        with env[0].begin() as s:
            doc=s.execute(select(T['rag_documents']).where(T['rag_documents'].c.id==vid)).mappings().one();sid=s.execute(select(T['content_version_sources'].c.source_id).where(T['content_version_sources'].c.version_id==vid)).scalar_one();src=b['sources'][0]
            from backend.tests.test_task14_admin import scope_fixture
            from backend.app.content.task22 import receipt_digest
            scope=scope_fixture(env,sid,src.source_url,sha)
            ac.verify_source(s,env[1]['reviewer'],uuid4(),sid,dict(scope_record=scope,source_id=str(sid),source_url=src.source_url,source_identity='PASS',freshness='PASS',usage_permission='PASS',original_path=doc['object_uri'].removeprefix('data/raw/'),original_sha256=sha,permission_ref='synthetic',review_ref='synthetic',fetched_at=c.now().isoformat(),expires_at=(c.now()+timedelta(days=3)).isoformat()))
            s.execute(update(T['rag_documents']).where(T['rag_documents'].c.id==vid).values(extraction_status='passed'))
            s.execute(update(T['content_versions']).where(T['content_versions'].c.id==vid).values(body_hash=prepared))
            ac.put(s,'rag_chunks',id=cid,document_version_id=vid,ordinal=0,body=body,locator='fixture:1',token_count=3,body_sha256=bh)
            ac.put(s,'rag_embeddings',id=eid,chunk_id=cid,model_id=model,dimension=1024,embedding=vec)
            m={str(cid):dict(document=str(vid),hash=bh.hex(),locator='fixture:1',embedding=str(eid),source=str(sid),mapping={'H':[str(env[2])]},file_sha256=sha,rights_sha256='0'*64,rights_receipt_sha256=receipt_digest(scope),prepared_sha256=prepared.hex(),source_url=src.source_url,source_agency=src.agency,vector_sha256=vector_digest(vec))}
            ac.put(s,'rag_index_versions',id=idx,model_id=model,release_no=n,status='staging',config={'policy':POLICY,'rank':RANK_VERSION,'manifest':m,'manifest_sha256':digest(m).hex()})
            ac.put(s,'rag_index_members',index_id=idx,model_id=model,chunk_id=cid,embedding_id=eid)
        v=seal(env,v)
        with env[0].begin() as s:
            p=proof(v,sid);x=json.loads(p.review_note);x['source_rights'][str(sid)]['public_rag']=True
            r=svc(s,env,'reviewer').review(p.model_copy(update={'review_note':json.dumps(x)}))
        pubs.append(published(env,v,r))
    I=T['rag_index_versions']
    with env[0].begin() as s:
        service=svc(s,env,'admin');ident=rebuild(s,service,model);row=service.row(I,I.c.id==ident)
        assert row['status']=='staging' and service.check_index(row)==set(docids)
        assert 'evaluation_run_id' not in row['config']
        # TASK23: public citation resolution rechecks the exact persisted scope receipt.
        from backend.app.rag import store
        from backend.app.rag.embedding import RagUnavailable
        monkeypatch.setattr(store,'ROOT',env[3])
        key=next(iter(row['config']['manifest']));meta=row['config']['manifest'][key]
        chunk=service.row(T['rag_chunks'],T['rag_chunks'].c.id==__import__('uuid').UUID(key))
        args={'chunk_id':chunk['id'],'document_version_id':chunk['document_version_id'],'locator':chunk['locator'],'body':chunk['body']}
        assert store.RagStore(s).evidence(row,args).excerpt==chunk['body']
        import copy
        bad=copy.deepcopy(dict(row));bad['config']['manifest'][key]['rights_receipt_sha256']='f'*64
        bad['config']['manifest_sha256']=digest(bad['config']['manifest']).hex()
        with pytest.raises(ServiceError):service.check_index(bad)
        with pytest.raises(RagUnavailable):store.RagStore(s).evidence(bad,args)
        service.revoke(d.RevokeIn(publication_id=pubs[0].id,reason='synthetic'))
        next_id=rebuild(s,service,model);assert service.check_index(service.row(I,I.c.id==next_id))=={docids[1]}
