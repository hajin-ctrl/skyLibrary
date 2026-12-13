"""PostgreSQL engine, request sessions and explicit transaction ownership."""
from contextlib import contextmanager
from functools import lru_cache
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import get_settings

SCHEMA_REVISION = '0006_privacy_runtime'
class Base(DeclarativeBase):
    pass

@lru_cache
def engine():
    url = get_settings().database_url.get_secret_value()
    if not url.startswith('postgresql+psycopg://'):
        raise RuntimeError('Configure a PostgreSQL psycopg DSN.')
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5,
        pool_timeout=3, connect_args={'connect_timeout': 3, 'options': '-c statement_timeout=3000 -c timezone=UTC'}, hide_parameters=True)

@lru_cache
def session_factory():
    return sessionmaker(bind=engine(), expire_on_commit=False, autoflush=False)

@contextmanager
def transaction(factory=None):
    """Commit exactly once at service boundary; rollback on any exception; close always."""
    with (factory or session_factory())() as session:
        with session.begin():
            yield session

def get_session():
    """Request-scoped session; never commit implicitly. Services own writes."""
    from .errors import ServiceError
    try:
        factory = session_factory()
    except (RuntimeError, ImportError):
        raise ServiceError(503,"UPSTREAM_UNAVAILABLE","데이터베이스를 이용할 수 없습니다.",True) from None
    with factory() as session:
        yield session

def check_database():
    """DB readiness only, not overall business/public service readiness."""
    with engine().connect() as conn:
        revision = conn.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()
        count = conn.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='skylibrary' AND table_type='BASE TABLE'")).scalar_one()
        views = conn.execute(text("SELECT count(*) FROM information_schema.views WHERE table_schema='skylibrary' AND table_name IN ('published_content','public_rag_candidates','public_emergency_protocols')")).scalar_one()
        roles = conn.execute(text('SELECT count(*) FROM skylibrary.roles')).scalar_one()
        grades = conn.execute(text('SELECT count(*) FROM skylibrary.education_grades')).scalar_one()
        vector = conn.execute(text("SELECT '[1,0]'::vector <=> '[1,0]'::vector")).scalar_one()
        return revision == SCHEMA_REVISION and count == 88 and views == 3 and roles == 5 and grades == 5 and vector == 0
