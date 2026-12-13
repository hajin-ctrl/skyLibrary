"""Synthetic regression checks; these are not official content or actual permissions."""
import json
from datetime import timedelta
import pytest
from sqlalchemy import update, delete, select
from backend.tests.test_task08_learning import db, run, actor, rejected
from backend.app.models.admin_runtime import source_evidence as SE
from backend.app.services import admin_content as ac
from backend.app.core import auth_crypto as c
from backend.contracts import models as d

@pytest.mark.parametrize('failure',['missing_original','changed_evidence','expired','legacy','missing_receipt','denied'])
def test_learning_reads_fail_closed(db,failure):
    fac,f=db
    assert run(db,'detail','video',f['v'][0]).version_id==f['v'][1]
    raw=ac.ROOT/'data/raw'
    with fac.begin() as s:
        if failure=='missing_original':(raw/'fixture.txt').unlink()
        elif failure=='changed_evidence':(raw/'fixture-rights.txt').write_text('changed')
        elif failure=='expired':s.execute(update(SE).values(expires_at=c.now()-timedelta(seconds=1)))
        elif failure=='legacy':s.execute(update(SE).values(permission_ref='legacy'))
        elif failure=='missing_receipt':s.execute(delete(SE))
        else:
            r=json.loads(s.execute(select(SE.c.permission_ref)).scalar_one());r['scope_permissions']['online_display']='DENIED';s.execute(update(SE).values(permission_ref=json.dumps(r)))
    for kind,key in [('video','v'),('quiz','q'),('simulation','sim')]:
        rejected(lambda:run(db,'detail',kind,f[key][0]),404,'NOT_PUBLISHED')
        assert not run(db,'catalog',kind,d.CatalogQuery(grade_code='H'))['items']
    page=run(db,'catalog','video',d.CatalogQuery(grade_code='H',limit=1))
    assert not page['items'] and page['next_cursor']
    page=run(db,'catalog','video',d.CatalogQuery(grade_code='H',limit=1,cursor=page['next_cursor']))
    assert not page['items'] and page['next_cursor'] is None

def test_quiz_replay_and_feedback_revalidate_rights(db):
    fac,f=db;p=actor(f)
    attempt=run(db,'quiz_start',p,d.QuizStartIn(quiz_version_id=f['q'][1]),'task24-start-key-1')
    body=d.QuizSubmitIn(result_id=attempt.result_id,revision=0,answers=[d.QuizAnswerIn(question_id=f['question'],choice_id=f['wrong'])])
    assert run(db,'quiz_submit',p,body,'task24-submit-key').feedback
    assert run(db,'wrong_answers',p,d.PageQuery())['items']
    (ac.ROOT/'data/raw/fixture-rights.txt').unlink()
    rejected(lambda:run(db,'quiz_submit',p,body,'task24-submit-key'),404,'NOT_PUBLISHED')
    assert not run(db,'wrong_answers',p,d.PageQuery())['items']
    assert not run(db,'quiz_history',p,d.PageQuery())['items'][0].feedback

from backend.tests.test_task14_admin import env, base, draft, attest_source, seal, reviewed, published

def test_card_projection_and_page_hide_changed_rights(env):
    from backend.app.api.admin_router import card_stmt, card_dto
    from backend.app.repositories.learning import LearningRepository
    from backend.app.services.learning import page
    from backend.app.models.schema import TABLES as T
    day=ac.kst_day()
    v=draft(env,'card_news',d.CardDraft(**base(env),publish_date=day,slot=1,body='synthetic card only'))
    sid=attest_source(env,v);v=seal(env,v);rv=reviewed(env,v,sid);published(env,v,rv)
    with env[0].begin() as s:
        repo=LearningRepository(s);r=repo.one(card_stmt(repo,day));assert card_dto(s,r).body=='synthetic card only'
    (env[3]/'data/raw'/f'{sid}-scope.txt').write_bytes(b'changed')
    with env[0].begin() as s:
        repo=LearningRepository(s);r=repo.one(card_stmt(repo,day))
        rejected(lambda:card_dto(s,r),404,'NOT_PUBLISHED')
        assert not page(repo,card_stmt(repo,day),[T['card_news'].c.slot],d.DateQuery(),['cards',str(day)],lambda x:card_dto(s,x),omit_unpublished=True)['items']
