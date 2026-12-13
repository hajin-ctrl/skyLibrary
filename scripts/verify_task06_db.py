"""REAL PostgreSQL integration probe; run only on a fresh disposable dev DB.
All fixture writes rolled back. Refuses nonempty users or public content.
"""
import json
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from backend.app.core.db import engine,check_database,transaction
from backend.app.core.access import Principal
from backend.app.models.schema import Users, AiConversations
from backend.app.repositories.owned import OwnedRepository
from backend.app.core.errors import ServiceError
from backend.app.services.reference import ReferenceService
from backend.app.models.vector import VECTOR_DRIVER_AVAILABLE
from datetime import datetime,timezone,timedelta
from uuid import uuid4

def verify():
    assert VECTOR_DRIVER_AVAILABLE,'pgvector driver unavailable'
    assert check_database(),'database revision/schema/seeds not ready'
    checks=['revision/schema/views/seeds/vector operator']
    class RollbackProbe(Exception): pass
    try:
        with transaction() as s:
            assert s.execute(text('SELECT count(*) FROM skylibrary.users')).scalar_one()==0,'use empty disposable DB'
            for view in ('published_content','public_rag_candidates','public_emergency_protocols'):
                assert s.execute(text('SELECT count(*) FROM skylibrary.'+view)).scalar_one()==0
            assert [g.code for g in ReferenceService(s).grades()]==['E12','E34','E56','M','H']
            checks.append('public views empty and ORM reference seed')
            a,b=uuid4(),uuid4(); conv=uuid4()
            s.add_all([Users(id=a,username='probe_a',email='probe_a@example.invalid',display_name='fixture',password_hash='fixture-only'),Users(id=b,username='probe_b',email='probe_b@example.invalid',display_name='fixture',password_hash='fixture-only')]);s.flush()
            try:
                with s.begin_nested():
                    s.add(Users(username='PROBE_A',email='probe_c@example.invalid',display_name='fixture',password_hash='fixture-only'));s.flush()
            except IntegrityError: pass
            else: raise AssertionError('case-insensitive unique constraint failed')
            s.add(AiConversations(id=conv,user_id=a,expires_at=datetime.now(timezone.utc)+timedelta(minutes=5)));s.flush()
            assert OwnedRepository(s,Principal(a,frozenset({'USER'}),True)).get(AiConversations,conv).id==conv
            try: OwnedRepository(s,Principal(b,frozenset({'USER'}),True)).get(AiConversations,conv)
            except ServiceError as exc: assert exc.status==404
            else: raise AssertionError('cross-owner read succeeded')
            checks.append('case-insensitive uniqueness and real owner-scoped read')
            # Native vector binding and retrieval (temporary table, 1024 dims).
            from backend.app.models.vector import Vector
            from sqlalchemy import bindparam
            s.execute(text('CREATE TEMP TABLE task06_vector_probe (v vector(1024)) ON COMMIT DROP'))
            v=[1.0]+[0.0]*1023
            s.execute(text('INSERT INTO task06_vector_probe(v) VALUES (:v)').bindparams(bindparam('v',type_=Vector(1024))),{'v':v})
            distance=s.execute(text('SELECT v <=> CAST(:v AS vector) FROM task06_vector_probe').bindparams(bindparam('v',type_=Vector(1024))),{'v':v}).scalar_one()
            assert abs(distance)<1e-6
            checks.append('native 1024-dimensional vector insert and cosine distance')
            raise RollbackProbe()
    except RollbackProbe: pass
    with engine().connect() as c: assert c.execute(text('SELECT count(*) FROM skylibrary.users')).scalar_one()==0
    checks.append('transaction rollback verified')
    print(json.dumps({'result':'PASS','checks':checks},ensure_ascii=False))
if __name__=='__main__': verify()
