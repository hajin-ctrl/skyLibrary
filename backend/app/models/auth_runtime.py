"""TASK-07 auxiliary auth state; original 79 business tables unchanged."""
from sqlalchemy import MetaData, Table, Column, Text, Integer, LargeBinary, DateTime, ForeignKey, Index, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from .schema import TABLES
metadata = MetaData(schema='skylibrary')
challenges = Table('auth_challenges', metadata,
    Column('id', UUID(as_uuid=True), primary_key=True),
    Column('kind', Text, nullable=False),
    Column('user_id', UUID(as_uuid=True), ForeignKey(TABLES['users'].c.id, ondelete='CASCADE')),
    Column('email_challenge_id', UUID(as_uuid=True), ForeignKey(TABLES['email_verifications'].c.id,ondelete='CASCADE')),
    Column('digest', LargeBinary, unique=True),
    Column('encrypted_payload', LargeBinary),
    Column('auth_version', Integer), Column('attempts', Integer, nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('used_at', DateTime(timezone=True)),
    CheckConstraint("kind IN ('email_binding','email_grant','mfa_login','mfa_setup','reauth:delete_account','reauth:export_data','reauth:mfa_setup','reauth:change_roles','reauth:create_invite')"),
    CheckConstraint('attempts BETWEEN 0 AND 5'))
Index('ix_auth_challenges_expiry',challenges.c.expires_at)
rate_limits = Table('auth_rate_limits', metadata,
    Column('key_digest', LargeBinary, primary_key=True), Column('bucket', Integer, primary_key=True),
    Column('count', Integer, nullable=False), Column('expires_at', DateTime(timezone=True), nullable=False), CheckConstraint('count > 0'))
Index('ix_auth_rate_limits_expiry',rate_limits.c.expires_at)
mfa_counters = Table('auth_mfa_counters', metadata,
    Column('credential_id',UUID(as_uuid=True), ForeignKey(TABLES['admin_mfa_credentials'].c.id,ondelete='CASCADE'),primary_key=True),
    Column('last_counter',Integer,nullable=False), CheckConstraint('last_counter >= 0'))
from sqlalchemy import Boolean
sessions = Table('auth_sessions',metadata,
    Column('family_id',UUID(as_uuid=True),primary_key=True),
    Column('user_id',UUID(as_uuid=True),ForeignKey(TABLES['users'].c.id,ondelete='CASCADE'),nullable=False),
    Column('auth_version',Integer,nullable=False),Column('mfa_verified',Boolean,nullable=False),
    Column('expires_at',DateTime(timezone=True),nullable=False))
Index('ix_auth_sessions_user',sessions.c.user_id)
Index('ix_auth_sessions_expiry',sessions.c.expires_at)
