"""No actual medical content, no external systems. Crypto and safety contracts."""
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4
import json
import pytest
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from backend.app.emergency import bundles as b
from backend.app.emergency.approval import validate_attestation,CHECKS
from backend.app.core.config import Settings
from backend.app.main import app
from backend.contracts import models as d
from backend.tests.test_task11_agent import synthetic_protocol,response

@pytest.fixture
def signed():
    key=ec.generate_private_key(ec.SECP256R1());cfg=Settings(_env_file=None,emergency_signing_key_id='fixture',emergency_public_key_b64=b.b64(key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)))
    payload=b'{"synthetic":true}';at=datetime(2026,1,1,tzinfo=timezone.utc)
    m=d.OfflineManifest(bundle_id=uuid4(),bundle_no=2,schema_version=1,min_app_version=13,content_hash=sha256(payload).hexdigest(),signing_key_id='fixture',signature='pending',issued_at=at,expires_at=at+timedelta(hours=1))
    m=m.model_copy(update={'signature':b.b64(key.sign(b.signing_bytes(m),ec.ECDSA(hashes.SHA256())))})
    return key,cfg,payload,at,m

def test_signature_real(signed):
    _,c,p,t,m=signed;assert b.verify(m,p,c,at=t)

@pytest.mark.parametrize('change',['body','number','expiry','signature','pin','keyid','clock','rollback','app','schema','future','too_long','fraction'])
def test_invalid_bundle(signed,change):
    k,c,p,t,m=signed;kwargs={'at':t}
    if change=='body':p+=b'x'
    if change=='number':m=m.model_copy(update={'bundle_no':3})
    if change=='expiry':kwargs['at']=m.expires_at
    if change=='signature':m=m.model_copy(update={'signature':b.b64(b'bad')})
    if change=='pin':c=c.model_copy(update={'emergency_public_key_b64':''})
    if change=='keyid':c=c.model_copy(update={'emergency_signing_key_id':'other'})
    if change=='clock':kwargs['at']=t-timedelta(seconds=1)
    if change=='rollback':kwargs['min_no']=3
    if change=='app':kwargs['app_version']=12
    if change=='schema':m=m.model_copy(update={'schema_version':2})
    if change=='future':m=m.model_copy(update={'issued_at':t+timedelta(seconds=1)})
    if change=='too_long':m=m.model_copy(update={'expires_at':t+timedelta(days=2)})
    if change=='fraction':m=m.model_copy(update={'expires_at':m.expires_at+timedelta(microseconds=1)})
    with pytest.raises(Exception):b.verify(m,p,c,**kwargs)

def attestation():
    return {'schema':'emergency-review-v1','protocol_sha256':'a'*64,'expert_credential_ref':'test-only','review_evidence_ref':'test-only','checks':{k:'PASS' for k in CHECKS},'source_rights':{'source':{'online_guidance':True,'offline_distribution':True,'evidence_ref':'test-only'}}}

def test_review_record_shape():validate_attestation(json.dumps(attestation()),'a'*64,['source'])
@pytest.mark.parametrize('change',['expert','review','check','hash','rights','evidence','source'])
def test_review_fail_closed(change):
    a=attestation()
    if change=='expert':a['expert_credential_ref']=''
    if change=='review':a['review_evidence_ref']=''
    if change=='check':a['checks']['expert_protocol']='UNKNOWN'
    if change=='hash':a['protocol_sha256']='b'*64
    if change=='rights':a['source_rights']['source']['offline_distribution']=False
    if change=='evidence':a['source_rights']['source']['evidence_ref']=''
    if change=='source':a['source_rights']={}
    with pytest.raises(ValueError):validate_attestation(json.dumps(a),'a'*64,['source'])

def test_graph_cycles_and_extra_branches():
    p,q1,q2,opts=synthetic_protocol();p.branches[(q2,opts[2])]=p.entry
    with pytest.raises(ValueError):p.validate()
    p,q1,q2,opts=synthetic_protocol();p.branches[(str(uuid4()),opts[2])]=p.entry
    with pytest.raises(ValueError):p.validate()

def test_prohibition_and_stale_revision():
    p,q1,q2,opts=synthetic_protocol();p.prohibitions={p.entry:['합성 금지 문구']};p.validate();state=p.new();r=p.render(state,'fixture')
    assert '합성 금지 문구' in r.approved_text and 'dial_119' in r.actions
    p.respond(state,response(q1,0,opts[0]),'fixture');assert p.respond(state,response(q1,0,opts[0]),'fixture').mode=='fallback'

def test_no_members_no_bundle():
    with pytest.raises(ValueError):b.materialize(None,[])

def test_guest_routes_disabled(monkeypatch):
    from backend.app.api import agent_router as r
    monkeypatch.setattr(r,'emergency_enabled',lambda:False)
    def forbidden():raise AssertionError('DB must not be touched')
    monkeypatch.setattr(r,'transaction',forbidden)
    with TestClient(app) as c:
        assert c.get('/api/v1/emergency/scenarios').json()['data']=={'items':[],'next_cursor':None}
        assert c.get('/api/v1/emergency/scenarios/'+str(uuid4())).status_code==404
        assert c.get('/api/v1/emergency/offline-version').json()['data']=={'manifest':None,'revoked_bundle_nos':[]}
        assert c.get('/api/v1/emergency/offline-bundle').status_code==404
        assert c.post('/api/v1/emergency/analyze',json={'message':'synthetic'}).json()['data']['actions']==['dial_119','dial_112','seek_adult']

def test_enabled_db_failure_keeps_fallback(monkeypatch):
    from backend.app.api import agent_router as r
    monkeypatch.setattr(r,'emergency_enabled',lambda:True)
    def unavailable():raise RuntimeError('test database failure')
    monkeypatch.setattr(r,'transaction',unavailable)
    with TestClient(app) as c:
        assert c.get('/api/v1/emergency/offline-version').status_code==503
        assert c.get('/api/v1/emergency/offline-bundle').status_code==503
        assert c.get('/api/v1/emergency/scenarios').status_code==503
        assert c.post('/api/v1/emergency/analyze',json={'message':'synthetic'}).json()['data']['mode']=='fallback'
        assert c.post('/api/v1/emergency/respond',json={'session_token':'test','question_id':str(uuid4()),'revision':0,'message':'unknown'}).json()['data']['mode']=='fallback'

def test_latest_never_downgrades(monkeypatch):
    class Repo:
        def __init__(self,s):pass
        def one(self,q):return {'bundle_no':3,'revoked_at':datetime.now(timezone.utc),'object_uri':'db-reconstruct:v1'}
        def rows(self,q):return [{'bundle_no':3}]
    monkeypatch.setattr(b,'LearningRepository',Repo)
    bundle,rev=b.latest(None,Settings(_env_file=None));assert bundle is None and rev==[3]

def test_reconstructed_bundle_and_recall(monkeypatch,signed):
    _,cfg,payload,at,m=signed
    class Repo:
        def __init__(self,s):pass
        def one(self,q):return {'id':m.bundle_id,'bundle_no':m.bundle_no,'schema_version':m.schema_version,'min_app_version':m.min_app_version,'content_hash':bytes.fromhex(m.content_hash),'signing_key_id':m.signing_key_id,'signature':b.unb64(m.signature),'issued_at':m.issued_at,'expires_at':m.expires_at,'revoked_at':None,'object_uri':'db-reconstruct:v1'}
        def rows(self,q):return [{'protocol_id':uuid4()}] if 'protocol_id' in str(q) else []
    monkeypatch.setattr(b,'LearningRepository',Repo);monkeypatch.setattr(b,'now',lambda:at)
    monkeypatch.setattr(b,'materialize',lambda s,ids:(payload,m.expires_at));r,rev=b.latest(None,cfg);assert r.manifest==m and not rev
    monkeypatch.setattr(b,'materialize',lambda s,ids:(payload+b'changed',m.expires_at));r,rev=b.latest(None,cfg);assert r is None and rev==[m.bundle_no]

def test_issue_uses_signed_payload_and_member_rows(monkeypatch,signed):
    k,c,p,t,_=signed;c=c.model_copy(update={'enable_emergency_test':True});vid=uuid4();writes=[]
    class Repo:
        def __init__(self,s):pass
        def resolve(self,kind,**kwargs):assert kind=='emergency' and kwargs['version_id']==vid and kwargs['lock'] is True
        def one(self,q):return {'bundle_no':7}
    class Session:
        def execute(self,stmt,*args):writes.append((stmt,args))
    monkeypatch.setattr(b,'LearningRepository',Repo);monkeypatch.setattr(b,'materialize',lambda s,ids:(p,t+timedelta(minutes=30)));monkeypatch.setattr(b,'now',lambda:t)
    m=b.issue(Session(),[vid],k,c,hours=6)
    assert m.bundle_no==8 and m.expires_at==t+timedelta(minutes=30) and b.verify(m,p,c,at=t)
    assert len(writes)==3 and 'LOCK TABLE' in str(writes[0][0]) and writes[2][1][0]==[{'bundle_id':m.bundle_id,'protocol_id':vid}]

def test_issue_disabled_and_wrong_signer(signed):
    k,c,_,_,_=signed
    with pytest.raises(ValueError):b.issue(None,[uuid4()],k,c)
    with pytest.raises(ValueError):b.issue(None,[uuid4()],ec.generate_private_key(ec.SECP256R1()),c.model_copy(update={'enable_emergency_test':True}))

def test_materialize_uses_only_explicit_approved_version(monkeypatch):
    p,*_=synthetic_protocol();p.prohibitions={p.entry:['synthetic forbidden']};deadline=datetime.now(timezone.utc)+timedelta(hours=1)
    class Repo:
        def __init__(self,s):pass
        def resolve(self,kind,**kwargs):assert kwargs['version_id']==p.version_id;return {'title':'synthetic title'}
    monkeypatch.setattr(b,'LearningRepository',Repo);monkeypatch.setattr(b,'load_protocol',lambda s,version_id:p if version_id==p.version_id else (_ for _ in ()).throw(ValueError('not approved')));monkeypatch.setattr(b,'approval_expiry',lambda s,vid:deadline)
    raw,end=b.materialize(None,[p.version_id]);assert end==deadline
    data=json.loads(raw)['protocols'][0];assert data['version_id']==str(p.version_id) and data['prohibitions'][p.entry]==['synthetic forbidden']
    with pytest.raises(ValueError):b.materialize(None,[uuid4()])
