"""Use pgvector in real deployments; offline DDL inspection only without it."""
try:
    from pgvector.sqlalchemy import Vector
    VECTOR_DRIVER_AVAILABLE = True
except ModuleNotFoundError as exc:
    if exc.name != 'pgvector':
        raise
    from sqlalchemy.types import UserDefinedType
    VECTOR_DRIVER_AVAILABLE = False
    class Vector(UserDefinedType):
        cache_ok = True
        def __init__(self, dim): self.dim = dim
        def get_col_spec(self, **kw): return f'VECTOR({self.dim})'
        def bind_processor(self, dialect):
            def reject(value): raise RuntimeError('Install pgvector before using vector data')
            return reject
        def result_processor(self, dialect, coltype):
            def reject(value): raise RuntimeError('Install pgvector before using vector data')
            return reject
