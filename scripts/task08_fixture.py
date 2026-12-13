"""Synthetic test-only fixtures. Import only from tests and rollback-only probes."""
from datetime import timedelta
import json, hashlib
from pathlib import Path
from uuid import uuid4
from sqlalchemy import insert, select
from backend.app.core import auth_crypto as crypto
from backend.app.models.schema import TABLES as T

def seed(s, root):
    """Synthetic, isolated fixture; no real safety claims or published production material."""
    t=crypto.now()-timedelta(days=1)
    def add(name,**values):
        if 'id' in T[name].c and 'id' not in values: values['id']=uuid4()
        s.execute(insert(T[name]).values(**values)); return values.get('id')
    users=[add('users',username=f'fixture_{i}',email=f'fixture{i}@example.invalid',display_name='synthetic',password_hash='fixture',status='active',email_verified_at=t,created_at=t,updated_at=t) for i in range(2)]
    if s.execute(select(T['education_grades'].c.code).where(T['education_grades'].c.code=='H')).scalar_one_or_none() is None:
        add('education_grades',code='H',label='고등',sort_order=5)
    # PostgreSQL head 0005+ has mandatory independent author/reviewer/publisher and evidence.
    postgres=s.bind.dialect.name=='postgresql'
    people={}
    for who in ('author','reviewer','publisher'):
        people[who]=add('users',username='fixture_'+who,email=who+'@example.invalid',display_name='synthetic rollback only',password_hash='fixture',status='active',email_verified_at=t,created_at=t,updated_at=t)
    roots=[]
    for i in range(3): roots.append(add('education_categories',grade_code='H',parent_id=roots[-1] if roots else None,depth=i+1,code=f'fixture{i}',label=f'분류 {i}',sort_order=i,created_at=t))
    # Isolated synthetic evidence files: never written to the project data tree.
    from backend.app.models.admin_runtime import source_evidence
    from backend.app.content.task22 import SCOPES
    raw=Path(root)/'data/raw';raw.mkdir(parents=True,exist_ok=True)
    original=raw/'fixture.txt';original.write_bytes(b'synthetic test fixture only')
    evidence=raw/'fixture-rights.txt';evidence.write_bytes(b'synthetic test receipt only')
    digest=hashlib.sha256(original.read_bytes()).hexdigest()
    url='https://www.schoolsafe24.or.kr/fixture-test-only'
    source=add('content_sources',agency='Synthetic test only',title='fixture',canonical_url=url,source_status='verified',license_note='synthetic only',fetched_at=t,created_at=t)
    proof=dict(schema='task23-source-rights-v1',source_id=str(source),source_url=url,sha256=digest,evidence='synthetic only',reviewed_by=str(people['reviewer']),prepared_by=str(people['author']),evidence_file=evidence.name,evidence_sha256=hashlib.sha256(evidence.read_bytes()).hexdigest(),reviewed_on=t.date().isoformat(),expires_on=(t+timedelta(days=30)).date().isoformat(),scope_permissions={k:'ALLOWED' for k in SCOPES})
    s.execute(insert(source_evidence).values(source_id=source,verified_by=people['reviewer'],original_sha256=bytes.fromhex(digest),original_path=original.name,permission_ref=json.dumps(proof),review_ref='synthetic only',expires_at=crypto.now()+timedelta(days=2)))
    def publish(kind,approval=True):
        owner={'created_by':people['author']} if postgres else {}
        cid=add('contents',kind=kind,created_at=t,**owner); vid=add('content_versions',content_id=cid,kind=kind,version_no=1,title=f'{kind} fixture',body_hash=b'x'*32,sealed_at=t,created_at=t,**owner)
        add('content_version_sources',version_id=vid,source_id=source,locator='fixture',created_at=t)
        add('content_grade_mappings',version_id=vid,grade_code='H'); add('content_category_mappings',version_id=vid,grade_code='H',category_id=roots[-1])
        pub=None
        if approval:
            rid=add('content_reviews',version_id=vid,decision='approved',review_note='fixture only',reviewed_hash=b'x'*32,created_at=t,**({'reviewer_id':people['reviewer']} if postgres else {}))
            pub=add('content_publications',content_id=cid,version_id=vid,review_id=rid,review_decision='approved',published_at=t,created_at=t,**({'published_by':people['publisher'],'expires_at':crypto.now()+timedelta(days=1)} if postgres else {}))
        return cid,vid,pub
    v=publish('video'); draft=publish('video',False); ext=publish('video')
    for item,ptype,track in [(v,'mp4',True),(draft,'mp4',True),(ext,'external',False)]:
        add('education_videos',id=item[1],kind='video',playback_type=ptype,playback_url='https://example.invalid/video',duration_seconds=10,tracking_supported=track)
        add('video_validation_logs',video_version_id=item[1],result='pass',checks={},created_at=t)
    q=publish('quiz'); add('quizzes',id=q[1],kind='quiz'); question=add('quiz_questions',quiz_version_id=q[1],ordinal=1,question_type='single',prompt='fixture question',explanation='fixture explanation',points=3,created_at=t)
    good=add('quiz_choices',question_id=question,ordinal=1,label='fixture A',is_correct=True,created_at=t); wrong=add('quiz_choices',question_id=question,ordinal=2,label='fixture B',is_correct=False,created_at=t)
    sim=publish('simulation'); add('simulation_scenarios',id=sim[1],kind='simulation',mode='mixed',difficulty='fixture')
    a=add('simulation_steps',scenario_version_id=sim[1],ordinal=1,prompt='fixture start',is_entry=True,is_terminal=False,created_at=t)
    b=add('simulation_steps',scenario_version_id=sim[1],ordinal=2,prompt='fixture end',is_entry=False,is_terminal=True,created_at=t)
    choice=add('simulation_choices',scenario_version_id=sim[1],step_id=a,next_step_id=b,label='fixture choice',feedback='fixture feedback',points=5,created_at=t)
    return dict(users=users,roots=roots,v=v,draft=draft,ext=ext,q=q,question=question,good=good,wrong=wrong,sim=sim,a=a,b=b,choice=choice,source=source)

