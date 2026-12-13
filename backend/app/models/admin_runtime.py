from sqlalchemy import MetaData, Table, Column, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from .schema import TABLES as T
metadata=MetaData(schema='skylibrary')
requests=Table('admin_job_requests',metadata,Column('job_id',UUID(as_uuid=True),ForeignKey(T['jobs'].c.id,ondelete='CASCADE'),primary_key=True),Column('payload',JSONB,nullable=False))
from sqlalchemy import DateTime, LargeBinary, Text
source_evidence=Table('admin_source_evidence',metadata,
    Column('source_id',UUID(as_uuid=True),ForeignKey(T['content_sources'].c.id,ondelete='RESTRICT'),primary_key=True),
    Column('verified_by',UUID(as_uuid=True),ForeignKey(T['users'].c.id,ondelete='SET NULL')),
    Column('original_sha256',LargeBinary,nullable=False),Column('original_path',Text,nullable=False),
    Column('permission_ref',Text,nullable=False),Column('review_ref',Text,nullable=False),
    Column('expires_at',DateTime(timezone=True),nullable=False))
