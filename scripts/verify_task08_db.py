"""PostgreSQL integration probe, disposable development DB only; all writes roll back.
No real accounts, real content, external service or runtime publication. Never run on production.
"""
import json,secrets
from uuid import uuid4
from datetime import timedelta
from pydantic import SecretStr
from sqlalchemy import select,insert,update,text
from backend.app.core.db import check_database, transaction
from backend.app.core.config import get_settings
from backend.app.core.errors import ServiceError
from backend.app.core import auth_crypto as c
from backend.app.services import auth
from backend.app.models.auth_runtime import sessions
from backend.app.models.schema import TABLES as T
from backend.app.models.learning_runtime import receipts
from backend.app.services.learning import LearningService
from backend.contracts import models as d
from scripts.task08_fixture import seed

class RollbackProbe(Exception): pass

def reject(fn,code):
    try: fn()
    except ServiceError as e: assert e.code==code,(e.code,code)
    else: raise AssertionError('expected '+code)

def _probe(root):
    settings=get_settings(); settings.assert_development(); assert check_database(),'database not ready'
    settings.enable_auth_test=True; settings.enable_learning_test=True
    settings.auth_crypto_key=SecretStr(secrets.token_hex(32)); settings.jwt_secret_key=SecretStr(secrets.token_hex(32)); settings.auth_test_email_allowlist='fixture0@example.invalid,fixture1@example.invalid'
    try:
        with transaction() as s:
            for name in ('users','contents','content_sources','education_categories','idempotency_keys','learning_progress','quiz_results','simulation_sessions'):
                assert s.execute(text(f'SELECT count(*) FROM skylibrary.{name}')).scalar_one()==0,'fresh disposable DB required'
            f=seed(s,root); actors=[]
            from backend.app.core.access import Principal
            for uid in f['users']:
                family=uuid4(); s.execute(insert(T['user_roles']).values(user_id=uid,role_code='USER'))
                s.execute(insert(sessions).values(family_id=family,user_id=uid,auth_version=0,mfa_verified=False,expires_at=c.now()+timedelta(minutes=10)))
                actors.append(Principal(uid,frozenset({'USER'}),True,False,family,0))
            p,other=actors; svc=LearningService(s)
            assert len(svc.catalog('video',d.CatalogQuery(grade_code='H',category_id=f['roots'][0]))['items'])==2
            reject(lambda:svc.detail('video',f['draft'][0]),'NOT_PUBLISHED')
            v=d.ProgressIn(video_version_id=f['v'][1],position_seconds=0.,watched_delta_seconds=0.,revision=0,event_type='heartbeat')
            result=svc.progress(p,v,'pg-progress-key-001'); assert result.revision==1 and svc.progress(p,v,'pg-progress-key-001')==result
            assert not svc.progress_list(other,d.PageQuery())['items']
            start=svc.quiz_start(p,d.QuizStartIn(quiz_version_id=f['q'][1]),'pg-quiz-start-001')
            payload=d.QuizSubmitIn(result_id=start.result_id,revision=0,answers=[d.QuizAnswerIn(question_id=f['question'],choice_id=f['wrong'])])
            reject(lambda:svc.quiz_submit(other,payload,'pg-cross-owner-001'),'NOT_FOUND')
            result=svc.quiz_submit(p,payload,'pg-quiz-submit-001'); assert result.score==0 and len(svc.wrong_answers(p,d.PageQuery())['items'])==1
            assert svc.quiz_submit(p,payload,'pg-quiz-submit-001')==result
            s.execute(update(T['content_publications']).where(T['content_publications'].c.id==f['q'][2]).values(revoked_at=c.now()))
            reject(lambda:svc.quiz_submit(p,payload,'pg-quiz-submit-001'),'NOT_PUBLISHED'); assert not svc.quiz_history(p,d.PageQuery())['items'][0].feedback
            st=svc.simulation_start(p,d.SimulationStartIn(scenario_version_id=f['sim'][1]),'pg-sim-start-001')
            reject(lambda:svc.simulation_session(other,st.id),'NOT_FOUND')
            r=svc.simulation_answer(p,d.SimulationAnswerIn(session_id=st.id,step_id=f['a'],revision=0,choice_id=f['choice']),'pg-sim-answer-001')
            assert r.step.is_terminal
            final=svc.simulation_complete(p,d.SimulationCompleteIn(session_id=st.id,revision=1),'pg-sim-complete-001'); assert final.score==5
            assert len(svc.simulation_history(p,d.PageQuery())['items'])==1
            assert s.execute(select(receipts.c.key_id)).first()
            raise RollbackProbe()
    except RollbackProbe: pass
    with transaction() as s:
        for n in ('users','contents','idempotency_keys','learning_progress','quiz_results','simulation_sessions'):
            assert s.execute(text(f'SELECT count(*) FROM skylibrary.{n}')).scalar_one()==0
    print(json.dumps({'result':'PASS','checks':['real PostgreSQL schema and approved view','auth session recheck and owner isolation','progress and idempotency','quiz score and revocation','simulation branch and score','transaction rollback'], 'limitations':'sequential synthetic fixtures; no concurrent races, external calls or real content'}))
def main():
    from tempfile import TemporaryDirectory
    from pathlib import Path
    from backend.app.services import admin_content
    old=admin_content.ROOT
    try:
        with TemporaryDirectory() as root:
            admin_content.ROOT=Path(root)
            _probe(Path(root))
    finally:admin_content.ROOT=old
if __name__=='__main__': main()
