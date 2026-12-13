"""Static, unit and HTTP contract tests; no real PostgreSQL in this module."""
import json
from pathlib import Path
from uuid import uuid4
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import sessionmaker, configure_mappers
from sqlalchemy.schema import CreateTable, CreateIndex
from backend.app.models import TABLES
from backend.app.models.schema import QuizResults, Users
from backend.app.core.db import Base, transaction, get_session
from backend.app.core.access import Principal,current_principal,require_active,require_roles
from backend.app.core.errors import ServiceError
from backend.app.repositories.owned import OwnedRepository
from backend.app.main import app
from backend.app.api import router as router_module
from backend.contracts.models import ErrorResponse
ROOT=Path(__file__).resolve().parents[2]

def test_full_metadata_and_mappers():
    catalog=json.loads((ROOT/'database/design/schema_catalog.json').read_text())
    configure_mappers()
    assert set(catalog)==set(TABLES)
    assert len(Base.registry.mappers)==79
    assert sum(len(t.c) for t in TABLES.values())==576
    assert sum(len(t.foreign_key_constraints) for t in TABLES.values())==111
    assert sum(len(t.indexes) for t in TABLES.values())==134
    for name,table in TABLES.items():
        assert set(table.c.keys())==set(catalog[name]['cols'])
        assert table.schema=='skylibrary' and len(table.primary_key.columns)>0
        assert all(f.column.table.schema=='skylibrary' for f in table.foreign_keys)

def test_pg_ddl_compilation():
    d=postgresql.dialect()
    for t in Base.metadata.sorted_tables:
        assert 'CREATE TABLE skylibrary.' in str(CreateTable(t).compile(dialect=d))
        for index in t.indexes: assert 'INDEX' in str(CreateIndex(index).compile(dialect=d))
    assert 'VECTOR(1024)' in str(CreateTable(TABLES['rag_embeddings']).compile(dialect=d)).upper()
    assert 'WHERE revoked_at IS NULL' in str(CreateIndex(next(i for i in TABLES['content_publications'].indexes if i.name=='ix_content_publications_01')).compile(dialect=d))

def test_frozen_migration_matches_design():
    def statements(path):
        sql='\n'.join(x for x in path.read_text().splitlines() if not x.lstrip().startswith('--'))
        return [x.strip() for x in sql.split(';') if x.strip() and x.strip() not in ('BEGIN','COMMIT') and not x.strip().startswith('CREATE EXTENSION')]
    expected=statements(ROOT/'database/design/schema_draft.sql')+[s for s in statements(ROOT/'database/design/seed_reference_draft.sql') if not s.startswith('SET LOCAL')]
    frozen=json.loads((ROOT/'backend/alembic/sql/0002_business_schema.json').read_text())
    assert frozen==expected
    assert sum(s.startswith('CREATE TABLE ') for s in frozen)==79
    assert sum(s.startswith('CREATE VIEW ') for s in frozen)==3
    assert sum(s.startswith('INSERT INTO ') for s in frozen)==2

def test_transaction_commit_and_rollback_sqlite_only():
    engine=create_engine('sqlite://')
    with engine.begin() as conn: conn.execute(text('CREATE TABLE test (id int PRIMARY KEY)'))
    factory=sessionmaker(bind=engine)
    with transaction(factory) as s: s.execute(text('INSERT INTO test VALUES (1)'))
    with pytest.raises(ValueError):
        with transaction(factory) as s:
            s.execute(text('INSERT INTO test VALUES (2)'))
            raise ValueError('rollback test')
    with engine.connect() as c: assert c.execute(text('SELECT id FROM test')).scalars().all()==[1]
    engine.dispose()

def test_owner_scope_and_lock():
    p=Principal(uuid4(),frozenset({'USER'}),True)
    r=OwnedRepository(None,p); rid=uuid4()
    q=r.statement(QuizResults,rid,lock=True).compile(dialect=postgresql.dialect())
    assert 'quiz_results.user_id' in str(q) and 'FOR UPDATE' in str(q)
    assert p.user_id in q.params.values() and rid in q.params.values()
    with pytest.raises(ValueError): r.statement(Users,rid)
    with pytest.raises(ServiceError): OwnedRepository(None,Principal(p.user_id,p.roles,False))

def test_access_fail_closed_and_mfa():
    with pytest.raises(ServiceError) as err: current_principal()
    assert err.value.status==401
    p=Principal(uuid4(),frozenset({'USER'}),True)
    assert require_active(p)==p
    with pytest.raises(ServiceError): require_roles('ADMIN')(p)
    admin=Principal(uuid4(),frozenset({'ADMIN'}),True)
    with pytest.raises(ServiceError): require_roles('ADMIN')(admin)
    assert require_roles('ADMIN')(Principal(admin.user_id,admin.roles,True,True)).mfa_verified

def test_reference_http_with_dependency_double():
    class SessionDouble:
        def scalars(self, stmt):
            assert 'education_grades' in str(stmt)
            return self
        def all(self): return [SimpleNamespace(code='E12',label='초등 1~2',sort_order=1)]
    app.dependency_overrides[get_session]=lambda: SessionDouble()
    try:
        with TestClient(app) as c:
            r=c.get('/api/v1/education/grades'); assert r.status_code==200
            assert r.json()['data']==[{'code':'E12','label':'초등 1~2','sort_order':1}]
    finally: app.dependency_overrides.clear()

def test_ready_positive_and_negative_with_double(monkeypatch):
    with TestClient(app) as c:
        monkeypatch.setattr(router_module,'check_database',lambda:True)
        assert c.get('/api/v1/ready').status_code==200
        monkeypatch.setattr(router_module,'check_database',lambda:False)
        r=c.get('/api/v1/ready'); assert r.status_code==503
        assert ErrorResponse.model_validate_json(r.content).error.code=='UPSTREAM_UNAVAILABLE'

def test_errors_are_contract_shaped():
    with TestClient(app) as c:
        r=c.get('/secret-unknown-url?token=super-secret')
        assert r.status_code==404 and 'super-secret' not in r.text
        e=ErrorResponse.model_validate_json(r.content)
        assert str(e.meta.request_id)==r.headers['X-Request-ID']
        assert e.error.code=='NOT_FOUND'
        assert c.get('/api/v1/education/videos').status_code==403
        assert c.post('/api/v1/auth/login',json={}).status_code==403

def test_vector_repository_contract():
    from backend.app.repositories.vector import VectorRepository
    q=str(VectorRepository.statement().compile(dialect=postgresql.dialect()))
    assert 'skylibrary.public_rag_candidates' in q and 'index_id=' in q and '<=>' in q
    for vector in ([0.0]*1024,[1.0],[float('nan')]*1024):
        with pytest.raises(ValueError): VectorRepository(None).nearest(uuid4(),vector)
