import json,copy
from datetime import datetime,timezone
from hashlib import sha256
from uuid import uuid4
import httpx,pytest
from sqlalchemy.dialects import postgresql
from backend.app.rag.embedding import OllamaEmbedding,RagUnavailable,vector,Embedded
from backend.app.rag.chunking import chunks
from backend.app.rag.ranking import rank,terms
from backend.app.rag.store import candidate_statement,RagStore,prepare
from backend.app.rag.service import EducationRetrieval,validate_citations
from backend.app.rag.evaluation import metrics
from backend.app.core.config import Settings
from backend.contracts.models import Evidence,EvidenceList,Citation,EducationSearch
from backend.app.content import pipeline

DIG='a'*64

def mock_model(mode='ok'):
    calls=[]
    def handle(req):
        calls.append(req.url.path)
        if req.url.path=='/api/tags': return httpx.Response(200,json={'models':[{'name':'bge-m3:latest','digest':('b'*64 if mode=='digest' or (mode=='changed' and len(calls)>2) else DIG)}]})
        payload=json.loads(req.content);assert payload['truncate'] is False and payload['model']=='bge-m3:latest'
        if mode=='timeout': raise httpx.ReadTimeout('test timeout',request=req)
        return httpx.Response(200,json={'model':'bge-m3:latest','embeddings':[[1.]+[0.]*(1022 if mode=='dimension' else 1023)],'prompt_eval_count':0 if mode=='count' else 8})
    return calls,httpx.MockTransport(handle)

def test_embedding_transport():
    calls,t=mock_model()
    with OllamaEmbedding('http://ollama:11434',DIG,transport=t) as m: assert m.embed('합성 자료').token_count==8
    assert calls==['/api/tags','/api/embed','/api/tags']

@pytest.mark.parametrize('mode',['digest','changed','dimension','count','timeout'])
def test_embedding_rejects(mode):
    _,t=mock_model(mode)
    with OllamaEmbedding('http://ollama:11434',DIG,transport=t) as m:
        with pytest.raises(RagUnavailable): m.embed('test')

@pytest.mark.parametrize('v',[[0.]*1024,[float('nan')]+[0.]*1023,[True]+[0.]*1023,[1.]])
def test_vector_invalid(v):
    with pytest.raises(RagUnavailable): vector(v)

def test_local_only():
    with pytest.raises(RagUnavailable): OllamaEmbedding('https://example.invalid',DIG)

def test_chunk_exact_locator_overlap():
    source='합성 문장입니다. '*70
    data=[{'locator':'page:1','text':source},{'locator':'page:2','text':'별도 페이지'}]
    cs=chunks(data,max_bytes=100,overlap_bytes=20);assert len(cs)>2 and cs[-1].locator.startswith('page:2;')
    for c in cs:
        page,span=c.locator.split(';chars:');a,b=map(int,span.split('-'));text=data[int(page[-1])-1]['text'];assert text[a:b]==c.body and len(c.body.encode())<=100 and c.body_sha256==sha256(c.body.encode()).hexdigest()
    assert any(int(c.locator.split(':')[-1].split('-')[0])<int(p.locator.split('-')[-1]) for p,c in zip(cs,cs[1:]) if p.locator.split(';')[0]==c.locator.split(';')[0])

def test_chunk_no_duplicate_locator():
    with pytest.raises(ValueError):chunks([{'locator':'p','text':'a'},{'locator':'p','text':'b'}])

def test_bm25_dense_rrf():
    rows=[{'chunk_id':'a','body':'학교 안전 교육','distance':.3},{'chunk_id':'b','body':'학교 안전 교육 교통안전','distance':.2},{'chunk_id':'c','body':'different','distance':1.5}]
    assert rank('교통안전',rows)[0]['chunk_id']=='b';assert 'c' not in {x['chunk_id'] for x in rank('교통안전',rows)}
    assert '~교통' in terms('교통안전') and rank('none',[])==[]

def test_query_separation():
    public=str(candidate_statement(True).compile(dialect=postgresql.dialect()));private=str(candidate_statement(False).compile(dialect=postgresql.dialect()))
    assert 'public_rag_candidates' in public and "extraction_status='passed'" in public
    assert 'public_rag_candidates' not in private and 'rag_index_members' in private
    assert 'grade_code' in public and 'WITH RECURSIVE' in public and 'CAST' in public

def test_no_public_gate(monkeypatch):
    from backend.app.rag import service
    monkeypatch.setattr(service,'get_settings',lambda:Settings(_env_file=None))
    with pytest.raises(RagUnavailable):EducationRetrieval(None,None).search(EducationSearch(query='test',grade_code='H'),mode='education',actor_authorized=True)

def test_no_evidence_citations():
    evidence=Evidence(chunk_id=uuid4(),document_version_id=uuid4(),source_id=uuid4(),agency='합성',title='합성',source_url='https://example.invalid',published_on=None,fetched_at=datetime.now(timezone.utc),locator='page:1',excerpt='test')
    c=Citation(**evidence.model_dump(exclude={'excerpt'}));lst=EvidenceList(items=[evidence]);assert validate_citations([c],lst)
    assert not validate_citations([c.model_copy(update={'locator':'page:2'})],lst) and not validate_citations([c,c],lst) and not validate_citations([],lst)

def test_metrics():
    a,b,c=map(str,[uuid4(),uuid4(),uuid4()]);cases=[dict(query='a',grade='H',expected_document_versions=[a,b]),dict(query='b',grade='H',expected_document_versions=[c])]
    m=metrics(cases,lambda q:[b,a] if q['query']=='a' else [b]);assert m['hit_at_5']==.5 and m['recall_at_5']==.5 and m['precision_at_5']==.2 and m['mrr_at_5']==.5
    with pytest.raises(ValueError):metrics([cases[0],cases[0]],lambda _:[])

def test_permission_gate(tmp_path):
    with pytest.raises(ValueError,match='education-only'):prepare({},tmp_path/'x',{},None)

def test_prepared_exact_hash_and_scope(monkeypatch,tmp_path):
    from backend.app.rag import store
    (tmp_path/'data/raw').mkdir(parents=True);p=tmp_path/'data/raw/synth.html';p.write_text('<p>합성 문서</p>',encoding='utf8');monkeypatch.setattr(store,'ROOT',tmp_path)
    s=next(x for x in pipeline.load_catalog()[0] if x['grades']);rec={'source_id':s['id'],'source_url':s['url'],'sha256':sha256(p.read_bytes()).hexdigest(),'allow_private_extraction':True,'evidence':'synthetic fixture only','reviewed_by':'test','allow_private_embedding':True,'scope':'education_only','embedding_evidence':'synthetic only','contains_emergency_procedures':False,'mapping_evidence':'synthetic','category_ids_by_grade':{g:[str(uuid4())] for g in s['grades']}}
    from backend.app.content.task22 import SCOPES
    ev=p.parent/'rights.txt';ev.write_text('synthetic evidence only')
    rec.update(prepared_by='fixture-author',evidence_file=str(ev),evidence_sha256=sha256(ev.read_bytes()).hexdigest(),reviewed_on='2020-01-01',expires_on='2099-01-01',scope_permissions={k:'ALLOWED' for k in SCOPES})
    rec['prepared_sha256']=pipeline.digest(pipeline.extract(p,s,rec)).hex()
    class E:
        def embed(self,text):return Embedded([1.]+[0.]*1023,8)
    _,m,r=prepare(s,p,rec,E());assert len(r)==1 and set(m)==set(s['grades'])
    rec['prepared_sha256']='0'*64
    with pytest.raises(ValueError,match='extraction'):prepare(s,p,rec,E())

def test_manifest_binds_body_vector_and_mapping():
    from backend.app.rag.embedding import vector_digest
    cid,vid,eid,cat=map(str,[uuid4(),uuid4(),uuid4(),uuid4()]);v=[1.]+[0.]*1023
    row=dict(chunk_id=cid,document_version_id=vid,embedding_id=eid,body='fixture',locator='page:1',file_sha256=b'x'*32,body_hash=b'y'*32,embedding_text=json.dumps(v))
    rel={'config':{'manifest':{cid:{'document':vid,'embedding':eid,'hash':sha256(b'fixture').hexdigest(),'locator':'page:1','file_sha256':(b'x'*32).hex(),'prepared_sha256':(b'y'*32).hex(),'mapping':{'H':[cat]},'vector_sha256':vector_digest(v)}}}}
    repo=RagStore(None);maps={('H',cat)}
    assert repo.valid_row(rel,row,'H',maps)
    assert not repo.valid_row(rel,row,'M',maps)
    assert not repo.valid_row(rel,row,'H',set())
    assert not repo.valid_row(rel,{**row,'body':'changed'},'H',maps)
    assert not repo.valid_row(rel,{**row,'embedding_text':json.dumps([0.,1.]+[0.]*1022)},'H',maps)
    assert not repo.valid_row(rel,{**row,'body_hash':b'z'*32},'H',maps)

def test_service_does_not_fallback_to_staging(monkeypatch):
    from backend.app.rag import service
    # Hypothetical future authorization only; default config still fails closed in prior test.
    monkeypatch.setattr(service,'get_settings',lambda:Settings(_env_file=None,enable_ai_chat=True,enable_public_content=True))
    class NoRelease:
        def release(self):return None
    svc=EducationRetrieval(None,None);svc.store=NoRelease()
    assert svc.search(EducationSearch(query='test',grade_code='H'),mode='education',actor_authorized=True).items==[]
    with pytest.raises(RagUnavailable):svc.search(EducationSearch(query='test',grade_code='H'),mode='emergency',actor_authorized=True)
    with pytest.raises(RagUnavailable):svc.search(EducationSearch(query='test',grade_code='H'),mode='education',actor_authorized=False)

def test_source_revocation_recheck(monkeypatch):
    from backend.app.rag import service
    monkeypatch.setattr(service,'get_settings',lambda:Settings(_env_file=None,enable_ai_chat=True,enable_public_content=True))
    row={'chunk_id':uuid4(),'body':'fixture','distance':0.1};release={'id':uuid4(),'config':{},'model_digest':DIG}
    class Store:
        count=0
        def release(self):return release
        def rows(self,*args):
            self.count+=1
            return [row] if self.count==1 else []
        def evidence(self,*args): raise AssertionError('revoked evidence leaked')
    class Embed:
        digest=DIG
        def embed(self,text):return Embedded([1.]+[0.]*1023,8)
    svc=EducationRetrieval(None,Embed());svc.store=Store()
    assert not svc.search(EducationSearch(query='fixture',grade_code='H'),mode='education',actor_authorized=True).items
