"""SQLite-only test schema compatibility; never imported by application runtime.

SQLite's declared UUID has NUMERIC affinity. Hex strings such as 6698...e... can
be silently converted to REAL, losing the original UUID. Store UUID as text in
synthetic test schemas, matching SQLAlchemy's non-native UUID bind processor.
PostgreSQL DDL is unchanged.
"""
from sqlalchemy import UUID
from sqlalchemy.ext.compiler import compiles


@compiles(UUID, 'sqlite')
def _sqlite_uuid_text(type_, compiler, **kwargs):
    return 'CHAR(32)'
