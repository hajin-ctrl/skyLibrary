"""All fixtures synthetic; verifies structural evidence only, not genuine rights."""
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4
import pytest
from sqlalchemy import select, update
from backend.app.core.errors import ServiceError
from backend.app.core import auth_crypto as crypto
from backend.app.content import task22 as t, pipeline as p
from backend.app.services import admin_content as ac
from backend.app.models.admin_runtime import source_evidence as SE
from backend.app.rag import store
from backend.app.rag.embedding import Embedded
from backend.tests.test_task14_admin import env, draft, get_sid, base, scope_fixture, seal, svc, attest_source, reviewed, published
from backend.tests.test_task22_content import local


def record(e,sid):
    path=e[3]/'data/raw/original.txt';path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'synthetic only')
    sha=sha256(path.read_bytes()).hexdigest();url=base(e)['sources'][0].source_url
    return dict(source_id=str(sid),source_url=url,source_identity='PASS',freshness='PASS',usage_permission='PASS',original_path='original.txt',original_sha256=sha,permission_ref='synthetic',review_ref='synthetic',fetched_at=crypto.now().isoformat(),expires_at=(crypto.now()+timedelta(days=2)).isoformat(),scope_record=scope_fixture(e,sid,url,sha))

@pytest.mark.parametrize('bad',['missing','reviewer','same_actor','future','expired','tampered','outside','expiry'])
def test_source_registration_rejects_missing_or_invalid_scope(env,bad):
    v=draft(env)
    with env[0].begin() as s:
        sid=get_sid(s,v);r=record(env,sid);scope=r['scope_record']
        if bad=='missing':del r['scope_record']
        elif bad=='reviewer':scope['reviewed_by']=str(env[1]['admin'].user_id)
        elif bad=='same_actor':scope['prepared_by']=scope['reviewed_by']
        elif bad=='future':scope['reviewed_on']='2098-01-01'
        elif bad=='expired':scope['expires_on']='2020-01-02'
        elif bad=='tampered':scope['evidence_sha256']='0'*64
        elif bad=='outside':scope['evidence_file']=str(env[3]/'outside.txt')
        elif bad=='expiry':scope['expires_on']=(crypto.now()+timedelta(days=1)).date().isoformat()
        with pytest.raises(ServiceError):ac.verify_source(s,env[1]['reviewer'],uuid4(),sid,r)
        assert s.execute(select(SE)).first() is None


def test_declared_online_denial_blocks_seal(env):
    v=draft(env)
    with env[0].begin() as s:
        sid=get_sid(s,v);r=record(env,sid);r['scope_record']['scope_permissions']['online_display']='DENIED'
        ac.verify_source(s,env[1]['reviewer'],uuid4(),sid,r)
    with pytest.raises(ServiceError):seal(env,v)


def test_evidence_changed_after_verification_blocks_publication(env):
    v=draft(env);sid=attest_source(env,v);v=seal(env,v);rv=reviewed(env,v,sid)
    (env[3]/'data/raw'/f'{sid}-scope.txt').write_bytes(b'tampered')
    with pytest.raises(ServiceError):published(env,v,rv)


def test_legacy_reference_cannot_seal(env):
    v=draft(env);sid=attest_source(env,v)
    with env[0].begin() as s:s.execute(update(SE).where(SE.c.source_id==sid).values(permission_ref='legacy free text'))
    with pytest.raises(ServiceError):seal(env,v)


def rag_args(local,monkeypatch):
    root,source,path,ev,rec=local
    rec.update(reviewed_on='2020-01-01',expires_on='2099-01-01',allow_private_embedding=True,scope='education_only',contains_emergency_procedures=False,embedding_evidence='synthetic',mapping_evidence='synthetic',category_ids_by_grade={g:[str(uuid4())] for g in source['grades']})
    rec['scope_permissions']['rag_use']='ALLOWED'
    rec['prepared_sha256']=p.digest(t.intake(source,path,rec,root=root)).hex()
    monkeypatch.setattr(store,'ROOT',root)
    return root,source,path,ev,rec


def test_shared_rag_precheck_no_model_on_denied(local,monkeypatch):
    root,source,path,ev,rec=rag_args(local,monkeypatch);rec['scope_permissions']['rag_use']='DENIED'
    class E:
        def embed(self,text):pytest.fail('must not call model')
    with pytest.raises(ValueError):store.prepare(source,path,rec,E())


def test_evidence_change_during_embedding_rejects_result(local,monkeypatch):
    root,source,path,ev,rec=rag_args(local,monkeypatch)
    class E:
        def embed(self,text):ev.write_text('changed during model');return Embedded([1.]+[0.]*1023,8)
    with pytest.raises(ValueError):store.prepare(source,path,rec,E())


def test_receipt_digest_binds_scope_and_evidence(local):
    rec=local[-1];h=t.receipt_digest(rec)
    assert h==t.receipt_digest(rec|{'source_id':'different catalog id','evidence_file':'different local path'})
    assert h!=t.receipt_digest(rec|{'scope_permissions':rec['scope_permissions']|{'rag_use':'ALLOWED'}})
    assert h!=t.receipt_digest(rec|{'evidence_sha256':'f'*64})


def test_symlink_parent_is_rejected(local):
    root,source,path,ev,rec=local
    link=path.parent/'alias';link.symlink_to(path.parent,target_is_directory=True)
    with pytest.raises(ValueError):t.verify_receipt(source,link/path.name,rec,root=root)


def test_scheduled_reindex_default_off(env):
    from backend.app.services import admin_jobs as aj
    assert aj.schedule_reindex(tx=lambda:pytest.fail('no transaction on disabled schedule')) is None


def setup_schedule(env,monkeypatch):
    from backend.app.services import admin_jobs as aj
    from backend.app.rag.embedding import MODEL,DIM
    cfg=env[4];cfg.enable_rag_reindex_schedule_test=True;cfg.admin_schedule_actor_id=str(env[1]['editor'].user_id);cfg.rag_embedding_digest='1'*64
    ident=uuid4();cfg.rag_reindex_model_id=str(ident)
    with env[0].begin() as s:ac.put(s,'embedding_models',id=ident,model_name=MODEL,dimension=DIM,model_digest='sha256:'+'1'*64,config={})
    monkeypatch.setattr(aj,'gate',lambda:None)
    monkeypatch.setattr(aj,'user_row',lambda s,uid:dict(email='synthetic@example.invalid',auth_version=0))
    return aj,cfg,ident


def test_scheduled_reindex_dedup_and_shortage(env,monkeypatch):
    aj,cfg,ident=setup_schedule(env,monkeypatch)
    jid=aj.schedule_reindex(tx=env[0].begin);assert jid and aj.schedule_reindex(tx=env[0].begin) is None
    with env[0].begin() as s:
        assert aj.consume_one(s)
        job=s.execute(select(aj.J).where(aj.J.c.id==jid)).mappings().one()
        assert job['status']=='failed' and job['error_code']=='CONTENT_SHORTAGE'
        assert not s.execute(select(aj.IDX)).first()


def test_scheduled_reindex_rechecks_disabled_flag_and_model(env,monkeypatch):
    aj,cfg,ident=setup_schedule(env,monkeypatch)
    jid=aj.schedule_reindex(tx=env[0].begin);cfg.enable_rag_reindex_schedule_test=False
    with env[0].begin() as s:
        assert aj.consume_one(s)
        job=s.execute(select(aj.J).where(aj.J.c.id==jid)).mappings().one()
        assert job['status']=='failed' and job['error_code']=='FORBIDDEN'
    cfg.enable_rag_reindex_schedule_test=True;cfg.rag_embedding_digest='2'*64
    with pytest.raises(ServiceError):aj.schedule_reindex(tx=env[0].begin)
