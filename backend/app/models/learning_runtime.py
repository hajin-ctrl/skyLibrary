"""TASK-08 auxiliary state, outside the frozen 79-table design."""
from sqlalchemy import MetaData, Table, Column, Integer, LargeBinary, ForeignKey, ForeignKeyConstraint, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from .schema import TABLES as T
metadata=MetaData(schema='skylibrary')
receipts=Table('learning_write_receipts',metadata,
    Column('key_id',UUID(as_uuid=True),ForeignKey(T['idempotency_keys'].c.id,ondelete='CASCADE'),primary_key=True),
    Column('version_id',UUID(as_uuid=True),ForeignKey(T['content_versions'].c.id,ondelete='RESTRICT'),nullable=False),
    Column('ciphertext',LargeBinary,nullable=False))
segments=Table('learning_watch_segments',metadata,
    Column('user_id',UUID(as_uuid=True),primary_key=True),Column('video_version_id',UUID(as_uuid=True),primary_key=True),
    Column('start_second',Integer,primary_key=True),Column('end_second',Integer,nullable=False),
    ForeignKeyConstraint(['user_id','video_version_id'],[T['learning_progress'].c.user_id,T['learning_progress'].c.video_version_id],ondelete='CASCADE'),
    CheckConstraint('start_second >= 0 AND end_second > start_second AND end_second <= 86400'))
