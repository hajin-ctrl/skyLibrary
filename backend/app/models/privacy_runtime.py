"""Short-lived encrypted synthetic export artifacts. No raw tokens stored."""
from sqlalchemy import MetaData,Table,Column,ForeignKey,LargeBinary,DateTime,Integer,Index,CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from .schema import TABLES as T
metadata=MetaData(schema='skylibrary')
exports=Table('privacy_export_artifacts',metadata,
    Column('job_id',UUID(as_uuid=True),ForeignKey(T['jobs'].c.id,ondelete='CASCADE'),primary_key=True),
    Column('family_id',UUID(as_uuid=True),nullable=False),Column('auth_version',Integer,nullable=False),
    Column('ciphertext',LargeBinary),Column('expires_at',DateTime(timezone=True),nullable=False),
    Column('consumed_at',DateTime(timezone=True)),CheckConstraint('(consumed_at IS NULL) = (ciphertext IS NOT NULL)'))
Index('ix_privacy_export_expiry',exports.c.expires_at)
