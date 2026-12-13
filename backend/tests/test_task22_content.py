"""TASK22 tests: synthetic only; never claim official content or rights."""
import csv, json, shutil
from datetime import date
from hashlib import sha256
from uuid import uuid4
import pytest
from sqlalchemy import insert, select
from backend.app.content import task22 as t, pipeline as p
from backend.app.models.schema import TABLES as T
from backend.app.repositories.learning import LearningRepository
from backend.tests.test_task08_learning import db


def test_metadata_audit():
    x=t.validate_audit()
    assert x['source_audit_rows']==43 and x['new_video_candidates']==6 and x['video_candidates']==18
    assert x['embed_reference_count']==8 and x['grade_area_listing_count']==35 and x['approved']==0


@pytest.mark.parametrize('file,field,value',[
    ('SOURCE_AUDIT_TASK22.csv','raw_sha256','a'*64),
    ('RIGHTS_REVIEW_TASK22.csv','rag_use','ALLOWED'),
    ('GRADE_TAXONOMY_TASK22.csv','leaf','unverified'),
    ('COVERAGE_TASK22.csv','video','99'),
    ('VIDEO_VERIFICATION_TASK22.csv','playback_verified','YES'),
])
def test_audit_rejects_promotions(tmp_path,file,field,value):
    dest=tmp_path/'audit';shutil.copytree(t.AUDIT,dest)
    path=dest/file;rows=t.csv_rows(path);rows[0][field]=value
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    with pytest.raises(ValueError):t.validate_audit(dest)


def test_emergency_and_empty_evaluation_not_promoted(tmp_path):
    dest=tmp_path/'audit';shutil.copytree(t.AUDIT,dest)
    path=dest/'EMERGENCY_REVIEW_QUEUE.json';rows=json.loads(path.read_text());rows[0]['runtime_eligible']=True;path.write_text(json.dumps(rows))
    with pytest.raises(ValueError):t.validate_audit(dest)
    shutil.copy(t.AUDIT/path.name,path)
    path=dest/'EXPERT_EVALUATION_STATUS_TASK22.json';r=json.loads(path.read_text());r['emergency']['dangerous_action_count']=0;path.write_text(json.dumps(r))
    with pytest.raises(ValueError):t.validate_audit(dest)


@pytest.fixture
def local(tmp_path):
    raw=tmp_path/'data/raw';raw.mkdir(parents=True);original=raw/'fixture.html';original.write_text('<p>Synthetic test only.</p>');ev=raw/'rights.txt';ev.write_text('Synthetic evidence fixture, not actual rights.')
    source=p.load_catalog()[0][0]
    record=dict(source_id=source['id'],source_url=source['url'],sha256=sha256(original.read_bytes()).hexdigest(),allow_private_extraction=True,evidence='synthetic fixture',reviewed_by='fixture-reviewer',prepared_by='fixture-author',evidence_file=str(ev),evidence_sha256=sha256(ev.read_bytes()).hexdigest(),reviewed_on='2026-01-01',expires_on='2027-01-01',scope_permissions={k:'UNKNOWN' for k in t.SCOPES})
    record['scope_permissions']['private_extraction']='ALLOWED'
    return tmp_path,source,original,ev,record


def run_intake(local):
    root,s,f,ev,r=local
    return t.intake(s,f,r,root=root,today=date(2026,12,13))


def test_intake_and_stage_requires_separate_scope(local):
    root,s,f,ev,r=local;prepared=run_intake(local)
    assert prepared['publication']=='UNPUBLISHED'
    assert prepared['sections'][0]['text']=='Synthetic test only.'
    with pytest.raises(ValueError):t.stage_preflight(s,prepared,r)
    r.update(allow_private_embedding=True,scope='education_only',contains_emergency_procedures=False,embedding_evidence='synthetic',mapping_evidence='synthetic',prepared_sha256=p.digest(prepared).hex(),category_ids_by_grade={g:[str(uuid4())] for g in s['grades']})
    r['scope_permissions']['rag_use']='ALLOWED'
    result=t.stage_preflight(s,prepared,r);assert not result['model_called'] and not result['database_written']
    r['prepared_sha256']='0'*64
    with pytest.raises(ValueError):t.stage_preflight(s,prepared,r)


@pytest.mark.parametrize('bad',['raw','rights','expired','same_reviewer','denied','outside'])
def test_intake_fails_closed(local,bad):
    root,s,f,ev,r=local
    if bad=='raw':f.write_text('tampered')
    elif bad=='rights':ev.write_text('tampered')
    elif bad=='expired':r['expires_on']='2026-12-13'
    elif bad=='same_reviewer':r['reviewed_by']=r['prepared_by']
    elif bad=='denied':r['scope_permissions']['private_extraction']='DENIED'
    else:
        other=root/'outside.html';other.write_text(f.read_text());local=(root,s,other,ev,r)
    with pytest.raises(ValueError):run_intake(local)


def test_new_candidates_db_draft_only(db):
    fac,_=db;src,items,em=t.new_catalog()
    with fac.begin() as s:
        for i,g in enumerate(('E12','E34','E56','M'),1):s.execute(insert(T['education_grades']).values(code=g,label=g,sort_order=i))
        result=p.register_drafts(s,src,items,em)
        assert result['new_draft_versions']==6 and result['published']==0
        assert p.register_drafts(s,src,items,em)['new_draft_versions']==0
        for x in items:
            vid=p.uid('version',x['id'],1)
            assert not LearningRepository(s).is_approved('video',vid)
            v=s.execute(select(T['content_versions']).where(T['content_versions'].c.id==vid)).mappings().one()
            assert v['sealed_at'] is None


def test_stage_private_dry_run_and_duplicate(local,monkeypatch):
    from scripts.task22_content import stage_private
    root,s,f,ev,r=local
    prepared=run_intake(local)
    r.update(allow_private_embedding=True,scope='education_only',contains_emergency_procedures=False,embedding_evidence='synthetic',mapping_evidence='synthetic',prepared_sha256=p.digest(prepared).hex(),category_ids_by_grade={g:[str(uuid4())] for g in s['grades']})
    r['scope_permissions']['rag_use']='ALLOWED'
    # Use date-independent boundaries for fixture; no real evidence.
    r['reviewed_on']='2020-01-01';r['expires_on']='2099-01-01'
    permission=f.parent/'permit.json';permission.write_text(json.dumps(r))
    row={'source_id':s['id'],'original':str(f),'permission':str(permission)}
    manifest=f.parent/'manifest.json';manifest.write_text(json.dumps([row]));monkeypatch.setattr(p,'ROOT',root)
    assert stage_private(manifest,1,False,None)=={'documents':1,'status':'LOCAL_PRECHECK_ONLY','model_called':False,'database_written':False,'publication':'UNPUBLISHED'}
    manifest.write_text(json.dumps([row,row]))
    with pytest.raises(ValueError,match='duplicate'):stage_private(manifest,1,False,None)
