import copy,json,zipfile
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
import pytest
from sqlalchemy import select,func,insert
from backend.app.content import pipeline as p
from backend.app.models.schema import TABLES as T
from backend.app.repositories.learning import LearningRepository
from backend.tests.test_task08_learning import db

@pytest.fixture
def catalog(): return p.load_catalog()

def test_catalog_and_no_publication(catalog):
    s,c,e=catalog
    assert len(s)==26 and len(c)==22 and len(e)==15
    assert {g for i in c if i['kind']=='quiz' for g in i['grades']}==p.GRADES
    assert all(i['publication']=='UNPUBLISHED' for i in s+c+e)
    assert all(not i['runtime_eligible'] for i in e)

@pytest.mark.parametrize('change',['publish','source','cycle','answer','emergency','url'])
def test_reject_invalid(catalog,change):
    s,c,e=copy.deepcopy(catalog)
    if change=='publish': c[0]['publication']='PUBLISHED'
    elif change=='source': c[0]['source_ids']=['missing']
    elif change=='cycle': next(x for x in c if x['kind']=='simulation')['steps'][0]['choices'][0]['next']='start'
    elif change=='answer': next(x for x in c if x['kind']=='quiz')['questions'][0]['correct']=99
    elif change=='emergency': e[0]['runtime_eligible']=True
    else: s[0]['url']='https://www.schoolsafe24.or.kr.evil.invalid/'
    with pytest.raises(ValueError): p.validate(s,c,e)

def permit(path,source): return {'source_id':source['id'],'source_url':source['url'],'sha256':sha256(path.read_bytes()).hexdigest(),'allow_private_extraction':True,'evidence':'synthetic test authorization','reviewed_by':'fixture'}

def test_html_extraction_and_rights(catalog,tmp_path):
    source=catalog[0][0]; f=tmp_path/'test.html'; f.write_text('<html><h1>합성 제목</h1><p>합성 문장</p><script>unsafe</script></html>')
    with pytest.raises(ValueError): p.extract(f,source,{})
    r=p.extract(f,source,permit(f,source)); assert r['sections'][0]['text']=='합성 제목\n합성 문장' and r['publication']=='UNPUBLISHED'
    rec=permit(f,source); f.write_text('changed');
    with pytest.raises(ValueError): p.extract(f,source,rec)

def test_hwpx_extraction(catalog,tmp_path):
    f=tmp_path/'test.hwpx'
    with zipfile.ZipFile(f,'w') as z:z.writestr('Contents/section0.xml','<section><p><t>합성 문장</t></p></section>')
    s=catalog[0][0]; r=p.extract(f,s,permit(f,s)); assert r['sections']==[{'locator':'Contents/section0.xml','text':'합성 문장'}]

def test_pdf_no_text_fails_closed(catalog,tmp_path):
    from pypdf import PdfWriter
    f=tmp_path/'blank.pdf'; w=PdfWriter();w.add_blank_page(100,100);w.write(f)
    with pytest.raises(ValueError,match='no text'): p.extract(f,catalog[0][0],permit(f,catalog[0][0]))

def test_review_does_not_approve(catalog):
    item=catalog[1][0]; r=dict(candidate_id=item['id'],candidate_sha256=p.digest(item).hex(),reviewer='fixture',evidence='synthetic',reviewed_on='2026-12-12',checks={x:'PASS' for x in (*p.REVIEW_FIELDS,'full_playback','media_permission')})
    result=p.review_packet(item,r); assert result['decision']=='READY_FOR_INDEPENDENT_REVIEW' and not result['authoritative_approval']
    r['checks']['freshness']='UNKNOWN'; assert p.review_packet(item,r)['decision']=='HOLD'
    r['candidate_sha256']='0'*64
    with pytest.raises(ValueError): p.review_packet(item,r)

def test_db_draft_import_and_visibility(db,catalog):
    fac,_=db
    with fac.begin() as s:
        for i,g in enumerate(('E12','E34','E56','M'),1): s.execute(insert(T['education_grades']).values(code=g,label=g,sort_order=i))
        r=p.register_drafts(s,*catalog); assert r['new_draft_versions']==22 and r['source_records']==22
        assert p.register_drafts(s,*catalog)['new_draft_versions']==0
        for item in catalog[1]:
            vid=p.uid('version',item['id'],1)
            assert not LearningRepository(s).is_approved(item['kind'],vid)
            v=s.execute(select(T['content_versions']).where(T['content_versions'].c.id==vid)).mappings().one(); assert v['sealed_at'] is None
        assert not s.execute(select(T['content_publications']).where(T['content_publications'].c.version_id.in_([p.uid('version',i['id'],1) for i in catalog[1]]))).first()
        bad=copy.deepcopy(catalog);bad[1][0]['title']+=' changed'
        with pytest.raises(ValueError):p.register_drafts(s,*bad)

def test_pdf_text_and_page_locator(catalog,tmp_path):
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
    f=tmp_path/'synthetic.pdf'; w=PdfWriter()
    page=w.add_blank_page(300,200)
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
    page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):w._add_object(font)})})
    stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 10 100 Td (Synthetic fixture) Tj ET');page[NameObject('/Contents')]=w._add_object(stream);w.write(f)
    r=p.extract(f,catalog[0][0],permit(f,catalog[0][0]));assert r['sections']==[{'locator':'page:1','text':'Synthetic fixture'}]

def test_private_document_registration(db,catalog,tmp_path,monkeypatch):
    fac,_=db; root=tmp_path; (root/'data/raw').mkdir(parents=True); monkeypatch.setattr(p,'ROOT',root)
    raw=root/'data/raw/fixture.html'; raw.write_text('<p>Synthetic test only</p>')
    source=catalog[0][0]; prepared=p.extract(raw,source,permit(raw,source))
    with fac.begin() as s:
        for i,g in enumerate(('E12','E34','E56','M'),1): s.execute(insert(T['education_grades']).values(code=g,label=g,sort_order=i))
        T['rag_documents'].create(s.connection());p.register_drafts(s,*catalog)
        vid=p.register_document(s,source,prepared,raw); assert p.register_document(s,source,prepared,raw)==vid
        row=s.execute(select(T['rag_documents'])).mappings().one();assert row['extraction_status']=='pending'
        assert not LearningRepository(s).is_approved('rag_document',row['id'])
        raw.write_text('changed')
        with pytest.raises(ValueError,match='changed'):p.register_document(s,source,prepared,raw)
