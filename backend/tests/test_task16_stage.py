import os, tarfile, io, re
from pathlib import Path
import pytest,yaml
from scripts.task16_stage import init, nginx_config, ROOT
from scripts.task16_restore_files import unpack
from backend.app.agent.state import RedisState,invalidate_namespace
from backend.app.core.config import Settings
from backend.app.models.schema import TABLES
from backend.app.models.auth_runtime import metadata as auth_meta
from backend.app.models.learning_runtime import metadata as learning_meta
from backend.app.models.admin_runtime import metadata as admin_meta

def test_private_init(tmp_path):
    p=tmp_path/'stage';init(p,'test16',18000)
    assert p.stat().st_mode&0o777==0o700
    for f in p.glob('*.env'):assert f.stat().st_mode&0o777==0o600
    assert 'sky_owner:' not in (p/'api.env').read_text()
    assert 'SKY_OWNER_PASSWORD' not in (p/'content.env').read_text()
    for f in ('api','ai','content','live','scheduler'):
        assert 'DATABASE_URL=postgresql+psycopg://sky_'+f+':' in (p/(f+'.env')).read_text()
        assert 'ENABLE_PUBLIC_CONTENT=false' in (p/(f+'.env')).read_text()
    with pytest.raises(FileExistsError):init(p,'test16',18000)
    with pytest.raises(ValueError):init(ROOT/'forbidden','test16',18000)

def test_compose_bound_and_roles():
    c=yaml.safe_load((ROOT/'infrastructure/staging/compose.yml').read_text());s=c['services']
    assert [k for k,v in s.items() if 'ports' in v]==['api']
    assert s['api']['ports'][0].startswith('127.0.0.1:')
    assert c['networks']['internal']['internal'] is True
    for k in ('api','ai-worker','content-worker','live-worker','scheduler'):
        assert s[k]['read_only'] is True and s[k]['restart']=='unless-stopped'
    grants=(ROOT/'infrastructure/staging/grants.sql').read_text()
    names=set(re.findall(r'skylibrary\.([a-z_]+)',grants));known=set(TABLES)|{t.name for m in (auth_meta,learning_meta,admin_meta) for t in m.tables.values()}|{'published_content','public_rag_candidates','public_emergency_protocols'}
    assert names<=known
    assert 'GRANT INSERT ON skylibrary.audit_logs TO sky_api' in grants

def test_private_nginx_validation(tmp_path):
    cert=tmp_path/'cert.pem';key=tmp_path/'key.pem';cert.touch();key.touch()
    a=('stage.example.org','127.0.0.1',cert,key)
    cfg=nginx_config(*a,['127.0.0.1/32'],['127.0.0.2/32'],18000)
    assert 'ssl_reject_handshake on' in cfg and 'deny all;' in cfg and 'access_log off' in cfg
    for v in ('0.0.0.0/0','::/0','1.2.3.4;'):
        with pytest.raises(ValueError):nginx_config(*a,[v],['127.0.0.2/32'],18000)
    with pytest.raises(ValueError):nginx_config('a;evil','127.0.0.1',cert,key,['127.0.0.1/32'],['127.0.0.2/32'],18000)

def test_restore_rejects_links_and_traversal(tmp_path):
    for name,kind in [('raw/../evil',tarfile.REGTYPE),('raw/link',tarfile.SYMTYPE),('/raw/a',tarfile.REGTYPE)]:
        path=tmp_path/'x.tar'
        with tarfile.open(path,'w') as f:
            ti=tarfile.TarInfo(name);ti.type=kind;ti.linkname='/etc/passwd';f.addfile(ti)
        with pytest.raises(ValueError):unpack(path,tmp_path/'out',{'raw'})

def test_epoch_invalidates_and_replay_never_restores():
    class Fake:
        def __init__(self):self.d={}
        def get(self,k):return self.d.get(k)
        def set(self,k,v):self.d[k]=v;return True
    f=Fake();s=RedisState(client=f,key=b'x'*32,managed=True);old=s.name('actor:test');invalidate_namespace(f);new=s.name('actor:test');invalidate_namespace(f)
    assert len({old,new,s.name('actor:test')})==3

def test_production_flags_blocked():
    with pytest.raises(RuntimeError):Settings(app_env='production').assert_development()
    for flag in ('enable_account_registration','enable_public_content','enable_ai_chat','enable_content_schedule'):
        with pytest.raises(RuntimeError):Settings(**{flag:True}).assert_development()

# Reuse only TASK-14 synthetic test fixture; never add content to shipped data.
from backend.tests.test_task14_admin import env, draft, attest_source, seal, reviewed, published, svc
from backend.app.services import admin_jobs as aj
from backend.app.models.schema import TABLES as T
from backend.contracts import models as d
from sqlalchemy import select,update
from uuid import uuid4

def test_quiz_inference_outside_tx_rechecks(env,monkeypatch):
    v=draft(env);sid=attest_source(env,v);v=seal(env,v);r=reviewed(env,v,sid);published(env,v,r)
    with env[0].begin() as s:
        j=svc(s,env,'editor').queue('quiz_generate',d.GenerateQuizIn(video_version_id=v.version_id,grade_code='H',count=1),'fixture-quiz-job-'+str(uuid4()))
    monkeypatch.setattr(aj,'user_row',lambda s,uid:dict(auth_version=0))
    snapshot={'revision':1};monkeypatch.setattr(aj,'prepare_quiz',lambda s,svc,p:dict(snapshot))
    def infer(p,evidence):
        # Separate session can observe committed running status and alter evidence during inference.
        with env[0].begin() as s:assert s.execute(select(T['jobs'].c.status).where(T['jobs'].c.id==j.id)).scalar_one()=='running'
        snapshot['revision']=2
        return []
    assert aj.consume_quiz(tx=env[0].begin,infer=infer)
    with env[0].begin() as s:
        row=s.execute(select(T['jobs']).where(T['jobs'].c.id==j.id)).mappings().one()
        assert row['status']=='failed' and row['error_code']=='REVISION_CONFLICT'
        assert not s.execute(select(T['quizzes'].c.id)).first()
    assert not aj.consume_quiz(tx=env[0].begin,infer=infer)

def test_invalidation_retry_not_acknowledged(env,monkeypatch):
    from backend.app.agent import state
    with env[0].begin() as s:jid=svc(s,env,'admin').event('content_invalidate',uuid4())
    def unavailable():raise RuntimeError('synthetic Redis outage')
    monkeypatch.setattr(state,'invalidate_namespace',unavailable)
    with env[0].begin() as s:
        assert aj.consume_one(s)
        row=s.execute(select(T['outbox_events']).where(T['outbox_events'].c.job_id==jid)).mappings().one();assert row['published_at'] is None and row['attempts']==1
        assert not aj.consume_one(s)
    monkeypatch.setattr(state,'invalidate_namespace',lambda:None)
    with env[0].begin() as s:
        from backend.app.core.auth_crypto import now
        s.execute(update(T['outbox_events']).where(T['outbox_events'].c.job_id==jid).values(available_at=now()))
        assert aj.consume_one(s)
        row=s.execute(select(T['outbox_events']).where(T['outbox_events'].c.job_id==jid)).mappings().one();assert row['published_at'] is not None and row['attempts']==2
