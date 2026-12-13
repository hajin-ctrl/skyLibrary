"""TASK-06 generated ORM mapping of TASK-03 schema. No database reflection."""
from sqlalchemy import (Table, Column, Text, DateTime, Integer, LargeBinary, Boolean, SmallInteger, Date, Numeric, BigInteger, ForeignKey, ForeignKeyConstraint, PrimaryKeyConstraint, UniqueConstraint, CheckConstraint, Index, text)
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY, TSVECTOR, DOUBLE_PRECISION
from backend.app.core.db import Base
from .vector import Vector
SCHEMA = "skylibrary"
TABLES = {}

TABLES['users'] = Table('users', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('username', Text(), nullable=False),
    Column('email', Text(), nullable=False),
    Column('display_name', Text(), nullable=False),
    Column('password_hash', Text(), nullable=False),
    Column('status', Text(), nullable=False, server_default=text("'pending'")),
    Column('email_verified_at', DateTime(timezone=True)),
    Column('auth_version', Integer(), nullable=False, server_default=text('0')),
    Column('updated_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint('length(username) BETWEEN 3 AND 64'),
    CheckConstraint('length(email) <= 254'),
    CheckConstraint('length(display_name) BETWEEN 1 AND 100'),
    CheckConstraint("status IN ('pending', 'active', 'disabled', 'deleting')"),
    CheckConstraint('auth_version >= 0'),
    schema=SCHEMA)

TABLES['roles'] = Table('roles', Base.metadata,
    Column('code', Text(), primary_key=True),
    Column('description', Text(), nullable=False),
    CheckConstraint("code IN ('USER', 'CONTENT_EDITOR', 'CONTENT_REVIEWER', 'ADMIN', 'SUPER_ADMIN')"),
    schema=SCHEMA)

TABLES['user_roles'] = Table('user_roles', Base.metadata,
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('role_code', Text(), ForeignKey('skylibrary.roles.code', ondelete='RESTRICT'), nullable=False),
    Column('granted_by', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('granted_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    PrimaryKeyConstraint('user_id', 'role_code'),
    schema=SCHEMA)

TABLES['admin_invites'] = Table('admin_invites', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('code_digest', LargeBinary(), nullable=False, unique=True),
    Column('role_code', Text(), ForeignKey('skylibrary.roles.code'), nullable=False),
    Column('created_by', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('used_by', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('used_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint('expires_at > created_at'),
    CheckConstraint("role_code <> 'USER'"),
    schema=SCHEMA)

TABLES['email_verifications'] = Table('email_verifications', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('email_normalized', Text(), nullable=False),
    Column('purpose', Text(), nullable=False),
    Column('code_digest', LargeBinary(), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('consumed_at', DateTime(timezone=True)),
    Column('verified_at', DateTime(timezone=True)),
    Column('attempt_count', Integer(), nullable=False, server_default=text('0')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("purpose IN ('register', 'change_email')"),
    CheckConstraint('attempt_count BETWEEN 0 AND 5'),
    CheckConstraint('expires_at > created_at'),
    schema=SCHEMA)

TABLES['refresh_tokens'] = Table('refresh_tokens', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('family_id', UUID(as_uuid=True), nullable=False),
    Column('token_digest', LargeBinary(), nullable=False, unique=True),
    Column('parent_id', UUID(as_uuid=True)),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('used_at', DateTime(timezone=True)),
    Column('revoked_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('id', 'user_id', 'family_id'),
    ForeignKeyConstraint(['parent_id', 'user_id', 'family_id'], ['skylibrary.refresh_tokens.id', 'skylibrary.refresh_tokens.user_id', 'skylibrary.refresh_tokens.family_id'], ondelete='CASCADE'),
    CheckConstraint('expires_at > created_at'),
    CheckConstraint('parent_id IS NULL OR parent_id <> id'),
    schema=SCHEMA)

TABLES['password_reset_tokens'] = Table('password_reset_tokens', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('token_digest', LargeBinary(), nullable=False, unique=True),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('consumed_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint('expires_at > created_at'),
    schema=SCHEMA)

TABLES['policy_versions'] = Table('policy_versions', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('policy_type', Text(), nullable=False),
    Column('version', Text(), nullable=False),
    Column('body_hash', LargeBinary(), nullable=False),
    Column('document_uri', Text(), nullable=False),
    Column('effective_at', DateTime(timezone=True), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('policy_type', 'version'),
    schema=SCHEMA)

TABLES['user_consents'] = Table('user_consents', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('policy_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.policy_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('decision', Text(), nullable=False),
    Column('legal_basis_code', Text(), nullable=False),
    Column('evidence_ref', Text()),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("decision IN ('accepted', 'withdrawn')"),
    schema=SCHEMA)

TABLES['admin_mfa_credentials'] = Table('admin_mfa_credentials', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('method', Text(), nullable=False),
    Column('credential_id', LargeBinary(), nullable=False, unique=True),
    Column('public_key', LargeBinary()),
    Column('encrypted_secret', LargeBinary()),
    Column('revoked_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("method IN ('webauthn', 'totp')"),
    CheckConstraint("(method='webauthn' AND public_key IS NOT NULL AND encrypted_secret IS NULL) OR (method='totp' AND encrypted_secret IS NOT NULL AND public_key IS NULL)"),
    schema=SCHEMA)

TABLES['education_grades'] = Table('education_grades', Base.metadata,
    Column('code', Text(), primary_key=True),
    Column('label', Text(), nullable=False),
    Column('sort_order', SmallInteger(), nullable=False, unique=True),
    CheckConstraint("code IN ('E12', 'E34', 'E56', 'M', 'H')"),
    schema=SCHEMA)

TABLES['education_categories'] = Table('education_categories', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('grade_code', Text(), ForeignKey('skylibrary.education_grades.code'), nullable=False),
    Column('parent_id', UUID(as_uuid=True)),
    Column('depth', SmallInteger(), nullable=False),
    Column('code', Text(), nullable=False),
    Column('label', Text(), nullable=False),
    Column('sort_order', Integer(), nullable=False, server_default=text('0')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('id', 'grade_code'),
    ForeignKeyConstraint(['parent_id', 'grade_code'], ['skylibrary.education_categories.id', 'skylibrary.education_categories.grade_code'], ondelete='RESTRICT'),
    UniqueConstraint('grade_code', 'code'),
    CheckConstraint('depth BETWEEN 1 AND 3'),
    CheckConstraint('(depth = 1) = (parent_id IS NULL)'),
    CheckConstraint('parent_id IS NULL OR parent_id <> id'),
    schema=SCHEMA)

TABLES['user_settings'] = Table('user_settings', Base.metadata,
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), primary_key=True),
    Column('grade_code', Text(), ForeignKey('skylibrary.education_grades.code')),
    Column('notifications_enabled', Boolean(), nullable=False, server_default=text('false')),
    Column('save_ai_history', Boolean(), nullable=False, server_default=text('false')),
    Column('updated_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    schema=SCHEMA)

TABLES['content_sources'] = Table('content_sources', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('agency', Text(), nullable=False),
    Column('title', Text(), nullable=False),
    Column('canonical_url', Text(), nullable=False),
    Column('published_on', Date()),
    Column('license_note', Text()),
    Column('fetched_at', DateTime(timezone=True)),
    Column('source_status', Text(), nullable=False, server_default=text("'candidate'")),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('agency', 'canonical_url'),
    CheckConstraint("source_status IN ('candidate', 'verified', 'revoked')"),
    schema=SCHEMA)

TABLES['contents'] = Table('contents', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('kind', Text(), nullable=False),
    Column('created_by', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('archived_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("kind IN ('video', 'quiz', 'rag_document', 'emergency', 'simulation', 'card_news')"),
    UniqueConstraint('id', 'kind'),
    schema=SCHEMA)

TABLES['content_versions'] = Table('content_versions', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('content_id', UUID(as_uuid=True), nullable=False),
    Column('kind', Text(), nullable=False),
    Column('version_no', Integer(), nullable=False),
    Column('title', Text(), nullable=False),
    Column('body_hash', LargeBinary(), nullable=False),
    Column('created_by', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('sealed_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    ForeignKeyConstraint(['content_id', 'kind'], ['skylibrary.contents.id', 'skylibrary.contents.kind'], ondelete='RESTRICT'),
    UniqueConstraint('content_id', 'version_no'),
    UniqueConstraint('id', 'content_id'),
    UniqueConstraint('id', 'kind'),
    CheckConstraint('version_no > 0'),
    CheckConstraint('octet_length(body_hash)=32'),
    schema=SCHEMA)

TABLES['content_version_sources'] = Table('content_version_sources', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('version_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('source_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_sources.id', ondelete='RESTRICT'), nullable=False),
    Column('locator', Text(), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('version_id', 'source_id', 'locator'),
    schema=SCHEMA)

TABLES['content_grade_mappings'] = Table('content_grade_mappings', Base.metadata,
    Column('version_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('grade_code', Text(), ForeignKey('skylibrary.education_grades.code'), nullable=False),
    PrimaryKeyConstraint('version_id', 'grade_code'),
    schema=SCHEMA)

TABLES['content_category_mappings'] = Table('content_category_mappings', Base.metadata,
    Column('version_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('grade_code', Text(), nullable=False),
    Column('category_id', UUID(as_uuid=True), nullable=False),
    PrimaryKeyConstraint('version_id', 'category_id'),
    ForeignKeyConstraint(['version_id', 'grade_code'], ['skylibrary.content_grade_mappings.version_id', 'skylibrary.content_grade_mappings.grade_code'], ondelete='RESTRICT'),
    ForeignKeyConstraint(['category_id', 'grade_code'], ['skylibrary.education_categories.id', 'skylibrary.education_categories.grade_code'], ondelete='RESTRICT'),
    schema=SCHEMA)

TABLES['content_reviews'] = Table('content_reviews', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('version_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('reviewer_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('decision', Text(), nullable=False),
    Column('review_note', Text(), nullable=False),
    Column('reviewed_hash', LargeBinary(), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("decision IN ('approved', 'rejected')"),
    UniqueConstraint('id', 'version_id', 'decision'),
    CheckConstraint('octet_length(reviewed_hash)=32'),
    schema=SCHEMA)

TABLES['content_publications'] = Table('content_publications', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('content_id', UUID(as_uuid=True), nullable=False),
    Column('version_id', UUID(as_uuid=True), nullable=False),
    Column('review_id', UUID(as_uuid=True), nullable=False),
    Column('review_decision', Text(), nullable=False, server_default=text("'approved'")),
    Column('published_by', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('published_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    Column('expires_at', DateTime(timezone=True)),
    Column('revoked_at', DateTime(timezone=True)),
    Column('revoke_reason', Text()),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    ForeignKeyConstraint(['version_id', 'content_id'], ['skylibrary.content_versions.id', 'skylibrary.content_versions.content_id'], ondelete='RESTRICT'),
    ForeignKeyConstraint(['review_id', 'version_id', 'review_decision'], ['skylibrary.content_reviews.id', 'skylibrary.content_reviews.version_id', 'skylibrary.content_reviews.decision'], ondelete='RESTRICT'),
    CheckConstraint("review_decision='approved'"),
    CheckConstraint('expires_at IS NULL OR expires_at > published_at'),
    CheckConstraint('revoked_at IS NULL OR revoked_at >= published_at'),
    schema=SCHEMA)

TABLES['content_reports'] = Table('content_reports', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('version_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('reason_code', Text(), nullable=False),
    Column('redacted_note', Text()),
    Column('status', Text(), nullable=False, server_default=text("'open'")),
    Column('resolved_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("status IN ('open', 'resolved', 'dismissed')"),
    schema=SCHEMA)

TABLES['education_videos'] = Table('education_videos', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True),
    Column('kind', Text(), nullable=False, server_default=text("'video'")),
    Column('playback_type', Text(), nullable=False),
    Column('playback_url', Text(), nullable=False),
    Column('duration_seconds', Integer()),
    Column('tracking_supported', Boolean(), nullable=False, server_default=text('false')),
    Column('provider_video_id', Text()),
    CheckConstraint("kind='video'"),
    ForeignKeyConstraint(['id', 'kind'], ['skylibrary.content_versions.id', 'skylibrary.content_versions.kind'], ondelete='RESTRICT'),
    CheckConstraint("playback_type IN ('mp4', 'hls', 'embed', 'external')"),
    CheckConstraint('duration_seconds IS NULL OR duration_seconds > 0'),
    CheckConstraint("playback_type <> 'external' OR tracking_supported = false"),
    schema=SCHEMA)

TABLES['video_validation_logs'] = Table('video_validation_logs', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('video_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.education_videos.id', ondelete='RESTRICT'), nullable=False),
    Column('validator_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('result', Text(), nullable=False),
    Column('checks', JSONB(), nullable=False, server_default=text("'{}'::jsonb")),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("result IN ('pass', 'fail', 'unknown')"),
    schema=SCHEMA)

TABLES['learning_progress'] = Table('learning_progress', Base.metadata,
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('video_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.education_videos.id', ondelete='RESTRICT'), nullable=False),
    Column('position_seconds', Integer(), nullable=False, server_default=text('0')),
    Column('verified_watch_seconds', Integer(), nullable=False, server_default=text('0')),
    Column('progress_percent', Numeric(5,2)),
    Column('status', Text(), nullable=False, server_default=text("'not_started'")),
    Column('revision', Integer(), nullable=False, server_default=text('0')),
    Column('completed_at', DateTime(timezone=True)),
    Column('updated_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    PrimaryKeyConstraint('user_id', 'video_version_id'),
    CheckConstraint("status IN ('not_started', 'in_progress', 'completed', 'untrackable')"),
    CheckConstraint('position_seconds >= 0 AND verified_watch_seconds >= 0 AND revision >= 0'),
    CheckConstraint('progress_percent BETWEEN 0 AND 100'),
    CheckConstraint("(status='completed') = (completed_at IS NOT NULL)"),
    CheckConstraint("status <> 'untrackable' OR progress_percent IS NULL"),
    schema=SCHEMA)

TABLES['learning_history'] = Table('learning_history', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('video_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.education_videos.id', ondelete='RESTRICT'), nullable=False),
    Column('event_type', Text(), nullable=False),
    Column('position_seconds', Integer()),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("event_type IN ('start', 'resume', 'pause', 'complete')"),
    CheckConstraint('position_seconds IS NULL OR position_seconds >= 0'),
    schema=SCHEMA)

TABLES['quizzes'] = Table('quizzes', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True),
    Column('kind', Text(), nullable=False, server_default=text("'quiz'")),
    Column('video_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.education_videos.id', ondelete='RESTRICT')),
    Column('pass_percent', Numeric(5,2), nullable=False, server_default=text('70')),
    CheckConstraint("kind='quiz'"),
    ForeignKeyConstraint(['id', 'kind'], ['skylibrary.content_versions.id', 'skylibrary.content_versions.kind'], ondelete='RESTRICT'),
    CheckConstraint('pass_percent BETWEEN 0 AND 100'),
    schema=SCHEMA)

TABLES['quiz_questions'] = Table('quiz_questions', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('quiz_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.quizzes.id', ondelete='RESTRICT'), nullable=False),
    Column('ordinal', Integer(), nullable=False),
    Column('question_type', Text(), nullable=False),
    Column('prompt', Text(), nullable=False),
    Column('explanation', Text(), nullable=False),
    Column('points', Integer(), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('quiz_version_id', 'ordinal'),
    UniqueConstraint('id', 'quiz_version_id'),
    CheckConstraint("question_type IN ('single', 'ox', 'scenario')"),
    CheckConstraint('ordinal > 0 AND points > 0'),
    schema=SCHEMA)

TABLES['quiz_choices'] = Table('quiz_choices', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('question_id', UUID(as_uuid=True), ForeignKey('skylibrary.quiz_questions.id', ondelete='RESTRICT'), nullable=False),
    Column('ordinal', Integer(), nullable=False),
    Column('label', Text(), nullable=False),
    Column('is_correct', Boolean(), nullable=False, server_default=text('false')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('question_id', 'ordinal'),
    UniqueConstraint('id', 'question_id'),
    CheckConstraint('ordinal > 0'),
    schema=SCHEMA)

TABLES['quiz_results'] = Table('quiz_results', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('quiz_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.quizzes.id', ondelete='RESTRICT'), nullable=False),
    Column('status', Text(), nullable=False, server_default=text("'started'")),
    Column('score', Integer()),
    Column('max_score', Integer()),
    Column('submitted_at', DateTime(timezone=True)),
    Column('revision', Integer(), nullable=False, server_default=text('0')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('id', 'quiz_version_id'),
    CheckConstraint("status IN ('started', 'submitted', 'abandoned')"),
    CheckConstraint('score IS NULL OR (max_score IS NOT NULL AND score BETWEEN 0 AND max_score)'),
    CheckConstraint('max_score IS NULL OR max_score > 0'),
    CheckConstraint("status <> 'submitted' OR (submitted_at IS NOT NULL AND score IS NOT NULL)"),
    CheckConstraint('revision >= 0'),
    schema=SCHEMA)

TABLES['quiz_answers'] = Table('quiz_answers', Base.metadata,
    Column('result_id', UUID(as_uuid=True), nullable=False),
    Column('quiz_version_id', UUID(as_uuid=True), nullable=False),
    Column('question_id', UUID(as_uuid=True), nullable=False),
    Column('choice_id', UUID(as_uuid=True), nullable=False),
    Column('awarded_points', Integer(), nullable=False, server_default=text('0')),
    Column('answered_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    PrimaryKeyConstraint('result_id', 'question_id'),
    ForeignKeyConstraint(['result_id', 'quiz_version_id'], ['skylibrary.quiz_results.id', 'skylibrary.quiz_results.quiz_version_id'], ondelete='CASCADE'),
    ForeignKeyConstraint(['question_id', 'quiz_version_id'], ['skylibrary.quiz_questions.id', 'skylibrary.quiz_questions.quiz_version_id'], ondelete='RESTRICT'),
    ForeignKeyConstraint(['choice_id', 'question_id'], ['skylibrary.quiz_choices.id', 'skylibrary.quiz_choices.question_id'], ondelete='RESTRICT'),
    CheckConstraint('awarded_points >= 0'),
    schema=SCHEMA)

TABLES['rag_documents'] = Table('rag_documents', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True),
    Column('kind', Text(), nullable=False, server_default=text("'rag_document'")),
    Column('object_uri', Text(), nullable=False),
    Column('file_sha256', LargeBinary(), nullable=False),
    Column('media_type', Text(), nullable=False),
    Column('extractor_version', Text(), nullable=False),
    Column('extraction_status', Text(), nullable=False),
    Column('document_date', Date()),
    CheckConstraint("kind='rag_document'"),
    ForeignKeyConstraint(['id', 'kind'], ['skylibrary.content_versions.id', 'skylibrary.content_versions.kind'], ondelete='RESTRICT'),
    CheckConstraint('octet_length(file_sha256)=32'),
    CheckConstraint("extraction_status IN ('pending', 'passed', 'failed')"),
    schema=SCHEMA)

TABLES['rag_chunks'] = Table('rag_chunks', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('document_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.rag_documents.id', ondelete='RESTRICT'), nullable=False),
    Column('ordinal', Integer(), nullable=False),
    Column('body', Text(), nullable=False),
    Column('locator', Text(), nullable=False),
    Column('token_count', Integer(), nullable=False),
    Column('body_sha256', LargeBinary(), nullable=False),
    Column('search_terms', TSVECTOR()),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('document_version_id', 'ordinal'),
    UniqueConstraint('id', 'document_version_id'),
    CheckConstraint('ordinal >= 0 AND token_count > 0'),
    CheckConstraint('octet_length(body_sha256)=32'),
    schema=SCHEMA)

TABLES['embedding_models'] = Table('embedding_models', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('model_name', Text(), nullable=False),
    Column('model_digest', Text(), nullable=False),
    Column('dimension', Integer(), nullable=False),
    Column('config', JSONB(), nullable=False, server_default=text("'{}'::jsonb")),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('model_name', 'model_digest'),
    UniqueConstraint('id', 'dimension'),
    CheckConstraint('dimension=1024'),
    schema=SCHEMA)

TABLES['rag_embeddings'] = Table('rag_embeddings', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('chunk_id', UUID(as_uuid=True), ForeignKey('skylibrary.rag_chunks.id', ondelete='RESTRICT'), nullable=False),
    Column('model_id', UUID(as_uuid=True), nullable=False),
    Column('dimension', Integer(), nullable=False, server_default=text('1024')),
    Column('embedding', Vector(1024), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    ForeignKeyConstraint(['model_id', 'dimension'], ['skylibrary.embedding_models.id', 'skylibrary.embedding_models.dimension'], ondelete='RESTRICT'),
    UniqueConstraint('chunk_id', 'model_id'),
    UniqueConstraint('id', 'chunk_id', 'model_id'),
    CheckConstraint('dimension=1024'),
    schema=SCHEMA)

TABLES['rag_index_versions'] = Table('rag_index_versions', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('model_id', UUID(as_uuid=True), ForeignKey('skylibrary.embedding_models.id', ondelete='RESTRICT'), nullable=False),
    Column('release_no', Integer(), nullable=False, unique=True),
    Column('status', Text(), nullable=False, server_default=text("'staging'")),
    Column('approved_by', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('approved_at', DateTime(timezone=True)),
    Column('activated_at', DateTime(timezone=True)),
    Column('retired_at', DateTime(timezone=True)),
    Column('config', JSONB(), nullable=False, server_default=text("'{}'::jsonb")),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('id', 'model_id'),
    CheckConstraint("status IN ('staging', 'approved', 'active', 'retired', 'failed')"),
    CheckConstraint('release_no > 0'),
    CheckConstraint("status NOT IN ('approved','active') OR approved_at IS NOT NULL"),
    CheckConstraint("status <> 'active' OR activated_at IS NOT NULL"),
    schema=SCHEMA)

TABLES['rag_index_members'] = Table('rag_index_members', Base.metadata,
    Column('index_id', UUID(as_uuid=True), nullable=False),
    Column('model_id', UUID(as_uuid=True), nullable=False),
    Column('chunk_id', UUID(as_uuid=True), nullable=False),
    Column('embedding_id', UUID(as_uuid=True), nullable=False),
    PrimaryKeyConstraint('index_id', 'chunk_id'),
    ForeignKeyConstraint(['index_id', 'model_id'], ['skylibrary.rag_index_versions.id', 'skylibrary.rag_index_versions.model_id'], ondelete='CASCADE'),
    ForeignKeyConstraint(['embedding_id', 'chunk_id', 'model_id'], ['skylibrary.rag_embeddings.id', 'skylibrary.rag_embeddings.chunk_id', 'skylibrary.rag_embeddings.model_id'], ondelete='RESTRICT'),
    schema=SCHEMA)

TABLES['rag_evaluation_runs'] = Table('rag_evaluation_runs', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('index_id', UUID(as_uuid=True), ForeignKey('skylibrary.rag_index_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('dataset_digest', Text(), nullable=False),
    Column('metrics', JSONB(), nullable=False, server_default=text("'{}'::jsonb")),
    Column('case_count', Integer(), nullable=False),
    Column('result', Text(), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint('case_count > 0'),
    CheckConstraint("result IN ('pass', 'fail', 'invalid')"),
    schema=SCHEMA)

TABLES['emergency_protocol_versions'] = Table('emergency_protocol_versions', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True),
    Column('kind', Text(), nullable=False, server_default=text("'emergency'")),
    Column('scenario_code', Text(), nullable=False),
    Column('schema_version', Integer(), nullable=False, server_default=text('1')),
    Column('required_facts', JSONB(), nullable=False, server_default=text("'{}'::jsonb")),
    Column('max_questions', SmallInteger(), nullable=False, server_default=text('2')),
    CheckConstraint("kind='emergency'"),
    ForeignKeyConstraint(['id', 'kind'], ['skylibrary.content_versions.id', 'skylibrary.content_versions.kind'], ondelete='RESTRICT'),
    CheckConstraint('schema_version > 0 AND max_questions >= 0'),
    schema=SCHEMA)

TABLES['emergency_steps'] = Table('emergency_steps', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('protocol_id', UUID(as_uuid=True), ForeignKey('skylibrary.emergency_protocol_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('step_code', Text(), nullable=False),
    Column('approved_text', Text(), nullable=False),
    Column('action_ids', ARRAY(Text()), nullable=False, server_default=text("'{}'")),
    Column('is_entry', Boolean(), nullable=False, server_default=text('false')),
    Column('is_terminal', Boolean(), nullable=False, server_default=text('false')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('protocol_id', 'step_code'),
    UniqueConstraint('id', 'protocol_id'),
    CheckConstraint("action_ids <@ ARRAY['DIAL_119','DIAL_112','REQUEST_ADULT_HELP','SHOW_AED','SHOW_SHELTER','NEXT','STOP']::text[]"),
    schema=SCHEMA)

TABLES['emergency_questions'] = Table('emergency_questions', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('protocol_id', UUID(as_uuid=True), ForeignKey('skylibrary.emergency_protocol_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('step_id', UUID(as_uuid=True), nullable=False),
    Column('fact_code', Text(), nullable=False),
    Column('approved_text', Text(), nullable=False),
    Column('priority', Integer(), nullable=False, server_default=text('0')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    ForeignKeyConstraint(['step_id', 'protocol_id'], ['skylibrary.emergency_steps.id', 'skylibrary.emergency_steps.protocol_id'], ondelete='RESTRICT'),
    UniqueConstraint('id', 'protocol_id', 'step_id'),
    UniqueConstraint('protocol_id', 'step_id', 'fact_code'),
    schema=SCHEMA)

TABLES['emergency_question_options'] = Table('emergency_question_options', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('question_id', UUID(as_uuid=True), ForeignKey('skylibrary.emergency_questions.id', ondelete='RESTRICT'), nullable=False),
    Column('answer_code', Text(), nullable=False),
    Column('approved_label', Text(), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('question_id', 'answer_code'),
    UniqueConstraint('id', 'question_id'),
    schema=SCHEMA)

TABLES['emergency_branches'] = Table('emergency_branches', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('protocol_id', UUID(as_uuid=True), ForeignKey('skylibrary.emergency_protocol_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('from_step_id', UUID(as_uuid=True), nullable=False),
    Column('question_id', UUID(as_uuid=True), nullable=False),
    Column('option_id', UUID(as_uuid=True), nullable=False),
    Column('to_step_id', UUID(as_uuid=True), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    ForeignKeyConstraint(['question_id', 'protocol_id', 'from_step_id'], ['skylibrary.emergency_questions.id', 'skylibrary.emergency_questions.protocol_id', 'skylibrary.emergency_questions.step_id'], ondelete='RESTRICT'),
    ForeignKeyConstraint(['option_id', 'question_id'], ['skylibrary.emergency_question_options.id', 'skylibrary.emergency_question_options.question_id'], ondelete='RESTRICT'),
    ForeignKeyConstraint(['to_step_id', 'protocol_id'], ['skylibrary.emergency_steps.id', 'skylibrary.emergency_steps.protocol_id'], ondelete='RESTRICT'),
    UniqueConstraint('question_id', 'option_id'),
    schema=SCHEMA)

TABLES['emergency_prohibitions'] = Table('emergency_prohibitions', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('protocol_id', UUID(as_uuid=True), ForeignKey('skylibrary.emergency_protocol_versions.id', ondelete='RESTRICT'), nullable=False),
    Column('step_id', UUID(as_uuid=True), nullable=False),
    Column('approved_text', Text(), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    ForeignKeyConstraint(['step_id', 'protocol_id'], ['skylibrary.emergency_steps.id', 'skylibrary.emergency_steps.protocol_id'], ondelete='RESTRICT'),
    schema=SCHEMA)

TABLES['offline_bundles'] = Table('offline_bundles', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('bundle_no', BigInteger(), nullable=False, unique=True),
    Column('schema_version', Integer(), nullable=False),
    Column('min_app_version', Integer(), nullable=False),
    Column('object_uri', Text(), nullable=False),
    Column('content_hash', LargeBinary(), nullable=False),
    Column('signing_key_id', Text(), nullable=False),
    Column('signature', LargeBinary(), nullable=False),
    Column('issued_at', DateTime(timezone=True), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('revoked_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint('bundle_no > 0 AND schema_version > 0 AND min_app_version > 0'),
    CheckConstraint('octet_length(content_hash)=32 AND expires_at > issued_at'),
    schema=SCHEMA)

TABLES['offline_bundle_members'] = Table('offline_bundle_members', Base.metadata,
    Column('bundle_id', UUID(as_uuid=True), ForeignKey('skylibrary.offline_bundles.id', ondelete='RESTRICT'), nullable=False),
    Column('protocol_id', UUID(as_uuid=True), ForeignKey('skylibrary.emergency_protocol_versions.id', ondelete='RESTRICT'), nullable=False),
    PrimaryKeyConstraint('bundle_id', 'protocol_id'),
    schema=SCHEMA)

TABLES['simulation_scenarios'] = Table('simulation_scenarios', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True),
    Column('kind', Text(), nullable=False, server_default=text("'simulation'")),
    Column('mode', Text(), nullable=False),
    Column('difficulty', Text(), nullable=False),
    CheckConstraint("kind='simulation'"),
    ForeignKeyConstraint(['id', 'kind'], ['skylibrary.content_versions.id', 'skylibrary.content_versions.kind'], ondelete='RESTRICT'),
    CheckConstraint("mode IN ('choice', 'dialogue', 'mixed')"),
    schema=SCHEMA)

TABLES['simulation_steps'] = Table('simulation_steps', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('scenario_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.simulation_scenarios.id', ondelete='RESTRICT'), nullable=False),
    Column('ordinal', Integer(), nullable=False),
    Column('prompt', Text(), nullable=False),
    Column('is_entry', Boolean(), nullable=False, server_default=text('false')),
    Column('is_terminal', Boolean(), nullable=False, server_default=text('false')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('id', 'scenario_version_id'),
    UniqueConstraint('scenario_version_id', 'ordinal'),
    CheckConstraint('ordinal > 0'),
    schema=SCHEMA)

TABLES['simulation_choices'] = Table('simulation_choices', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('scenario_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.simulation_scenarios.id', ondelete='RESTRICT'), nullable=False),
    Column('step_id', UUID(as_uuid=True), nullable=False),
    Column('label', Text(), nullable=False),
    Column('feedback', Text(), nullable=False),
    Column('points', Integer(), nullable=False, server_default=text('0')),
    Column('next_step_id', UUID(as_uuid=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    ForeignKeyConstraint(['step_id', 'scenario_version_id'], ['skylibrary.simulation_steps.id', 'skylibrary.simulation_steps.scenario_version_id'], ondelete='RESTRICT'),
    ForeignKeyConstraint(['next_step_id', 'scenario_version_id'], ['skylibrary.simulation_steps.id', 'skylibrary.simulation_steps.scenario_version_id'], ondelete='RESTRICT'),
    UniqueConstraint('id', 'step_id', 'scenario_version_id'),
    CheckConstraint('points >= 0'),
    schema=SCHEMA)

TABLES['simulation_sessions'] = Table('simulation_sessions', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('scenario_version_id', UUID(as_uuid=True), ForeignKey('skylibrary.simulation_scenarios.id', ondelete='RESTRICT'), nullable=False),
    Column('current_step_id', UUID(as_uuid=True)),
    Column('revision', Integer(), nullable=False, server_default=text('0')),
    Column('status', Text(), nullable=False, server_default=text("'started'")),
    Column('updated_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('id', 'scenario_version_id'),
    ForeignKeyConstraint(['current_step_id', 'scenario_version_id'], ['skylibrary.simulation_steps.id', 'skylibrary.simulation_steps.scenario_version_id'], ondelete='RESTRICT'),
    CheckConstraint('revision >= 0'),
    CheckConstraint("status IN ('started', 'completed', 'abandoned')"),
    schema=SCHEMA)

TABLES['simulation_answers'] = Table('simulation_answers', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('session_id', UUID(as_uuid=True), nullable=False),
    Column('scenario_version_id', UUID(as_uuid=True), nullable=False),
    Column('step_id', UUID(as_uuid=True), nullable=False),
    Column('choice_id', UUID(as_uuid=True), nullable=False),
    Column('revision', Integer(), nullable=False),
    Column('awarded_points', Integer(), nullable=False, server_default=text('0')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    ForeignKeyConstraint(['session_id', 'scenario_version_id'], ['skylibrary.simulation_sessions.id', 'skylibrary.simulation_sessions.scenario_version_id'], ondelete='CASCADE'),
    ForeignKeyConstraint(['choice_id', 'step_id', 'scenario_version_id'], ['skylibrary.simulation_choices.id', 'skylibrary.simulation_choices.step_id', 'skylibrary.simulation_choices.scenario_version_id'], ondelete='RESTRICT'),
    UniqueConstraint('session_id', 'revision'),
    CheckConstraint('revision >= 0 AND awarded_points >= 0'),
    schema=SCHEMA)

TABLES['simulation_results'] = Table('simulation_results', Base.metadata,
    Column('session_id', UUID(as_uuid=True), ForeignKey('skylibrary.simulation_sessions.id', ondelete='CASCADE'), primary_key=True),
    Column('score', Integer(), nullable=False),
    Column('max_score', Integer(), nullable=False),
    Column('completed_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint('max_score >= 0 AND score BETWEEN 0 AND max_score'),
    schema=SCHEMA)

TABLES['ai_conversations'] = Table('ai_conversations', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('title', Text()),
    Column('mode', Text(), nullable=False, server_default=text("'education'")),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('updated_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("mode IN ('education', 'live')"),
    UniqueConstraint('id', 'user_id'),
    CheckConstraint('expires_at > created_at'),
    schema=SCHEMA)

TABLES['ai_messages'] = Table('ai_messages', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('conversation_id', UUID(as_uuid=True), ForeignKey('skylibrary.ai_conversations.id', ondelete='CASCADE'), nullable=False),
    Column('role', Text(), nullable=False),
    Column('body', Text(), nullable=False),
    Column('ordinal', Integer(), nullable=False),
    Column('model_version', Text()),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("role IN ('user', 'assistant')"),
    UniqueConstraint('conversation_id', 'ordinal'),
    CheckConstraint('ordinal >= 0'),
    schema=SCHEMA)

TABLES['ai_citations'] = Table('ai_citations', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('message_id', UUID(as_uuid=True), ForeignKey('skylibrary.ai_messages.id', ondelete='CASCADE'), nullable=False),
    Column('chunk_id', UUID(as_uuid=True), ForeignKey('skylibrary.rag_chunks.id', ondelete='RESTRICT'), nullable=False),
    Column('source_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_sources.id', ondelete='RESTRICT'), nullable=False),
    Column('locator', Text(), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('message_id', 'chunk_id', 'source_id', 'locator'),
    schema=SCHEMA)

TABLES['ai_tool_logs'] = Table('ai_tool_logs', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('conversation_id', UUID(as_uuid=True), ForeignKey('skylibrary.ai_conversations.id', ondelete='CASCADE')),
    Column('request_id', UUID(as_uuid=True), nullable=False),
    Column('tool_name', Text(), nullable=False),
    Column('status', Text(), nullable=False),
    Column('duration_ms', Integer(), nullable=False),
    Column('error_code', Text()),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint('duration_ms >= 0'),
    CheckConstraint("status IN ('ok', 'failed', 'denied', 'timeout')"),
    schema=SCHEMA)

TABLES['ai_checkpoints'] = Table('ai_checkpoints', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('conversation_id', UUID(as_uuid=True), ForeignKey('skylibrary.ai_conversations.id', ondelete='CASCADE'), nullable=False),
    Column('revision', Integer(), nullable=False),
    Column('state', JSONB(), nullable=False, server_default=text("'{}'::jsonb")),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('conversation_id', 'revision'),
    CheckConstraint('revision >= 0 AND expires_at > created_at'),
    schema=SCHEMA)

TABLES['regions'] = Table('regions', Base.metadata,
    Column('code', Text(), primary_key=True),
    Column('name', Text(), nullable=False),
    Column('parent_code', Text(), ForeignKey('skylibrary.regions.code')),
    Column('active', Boolean(), nullable=False, server_default=text('true')),
    CheckConstraint('parent_code IS NULL OR parent_code <> code'),
    schema=SCHEMA)

TABLES['aed_locations'] = Table('aed_locations', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('provider', Text(), nullable=False),
    Column('external_id', Text(), nullable=False),
    Column('source_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_sources.id', ondelete='RESTRICT'), nullable=False),
    Column('observed_at', DateTime(timezone=True)),
    Column('fetched_at', DateTime(timezone=True), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('name', Text(), nullable=False),
    Column('address', Text()),
    Column('region_code', Text(), ForeignKey('skylibrary.regions.code')),
    Column('latitude', DOUBLE_PRECISION(), nullable=False),
    Column('longitude', DOUBLE_PRECISION(), nullable=False),
    Column('availability', Text(), nullable=False, server_default=text("'unknown'")),
    Column('opening_hours', JSONB()),
    Column('manager_name', Text()),
    Column('access_note', Text()),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('provider', 'external_id'),
    CheckConstraint('latitude BETWEEN -90 AND 90'),
    CheckConstraint('longitude BETWEEN -180 AND 180'),
    CheckConstraint("availability IN ('available', 'unavailable', 'unknown')"),
    CheckConstraint('expires_at > fetched_at'),
    schema=SCHEMA)

TABLES['shelter_locations'] = Table('shelter_locations', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('provider', Text(), nullable=False),
    Column('external_id', Text(), nullable=False),
    Column('source_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_sources.id', ondelete='RESTRICT'), nullable=False),
    Column('observed_at', DateTime(timezone=True)),
    Column('fetched_at', DateTime(timezone=True), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('name', Text(), nullable=False),
    Column('address', Text()),
    Column('region_code', Text(), ForeignKey('skylibrary.regions.code')),
    Column('latitude', DOUBLE_PRECISION(), nullable=False),
    Column('longitude', DOUBLE_PRECISION(), nullable=False),
    Column('availability', Text(), nullable=False, server_default=text("'unknown'")),
    Column('shelter_type', Text(), nullable=False),
    Column('disaster_types', ARRAY(Text()), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('provider', 'external_id'),
    CheckConstraint('latitude BETWEEN -90 AND 90'),
    CheckConstraint('longitude BETWEEN -180 AND 180'),
    CheckConstraint("availability IN ('available', 'unavailable', 'unknown')"),
    CheckConstraint('expires_at > fetched_at'),
    schema=SCHEMA)

TABLES['disaster_alerts'] = Table('disaster_alerts', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('provider', Text(), nullable=False),
    Column('external_id', Text(), nullable=False),
    Column('source_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_sources.id', ondelete='RESTRICT'), nullable=False),
    Column('observed_at', DateTime(timezone=True)),
    Column('fetched_at', DateTime(timezone=True), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('region_code', Text(), ForeignKey('skylibrary.regions.code')),
    Column('disaster_type', Text(), nullable=False),
    Column('body', Text(), nullable=False),
    Column('issued_at', DateTime(timezone=True), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('provider', 'external_id'),
    CheckConstraint('expires_at > fetched_at'),
    schema=SCHEMA)

TABLES['air_quality_stations'] = Table('air_quality_stations', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('provider', Text(), nullable=False),
    Column('external_id', Text(), nullable=False),
    Column('source_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_sources.id', ondelete='RESTRICT'), nullable=False),
    Column('observed_at', DateTime(timezone=True)),
    Column('fetched_at', DateTime(timezone=True), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('name', Text(), nullable=False),
    Column('region_code', Text(), ForeignKey('skylibrary.regions.code')),
    Column('latitude', DOUBLE_PRECISION(), nullable=False),
    Column('longitude', DOUBLE_PRECISION(), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('provider', 'external_id'),
    CheckConstraint('latitude BETWEEN -90 AND 90'),
    CheckConstraint('longitude BETWEEN -180 AND 180'),
    CheckConstraint('expires_at > fetched_at'),
    schema=SCHEMA)

TABLES['air_quality_records'] = Table('air_quality_records', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('station_id', UUID(as_uuid=True), ForeignKey('skylibrary.air_quality_stations.id', ondelete='RESTRICT'), nullable=False),
    Column('measured_at', DateTime(timezone=True), nullable=False),
    Column('fetched_at', DateTime(timezone=True), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('pm10', Numeric(8,2)),
    Column('pm25', Numeric(8,2)),
    Column('pm10_grade', SmallInteger()),
    Column('pm25_grade', SmallInteger()),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('station_id', 'measured_at'),
    CheckConstraint('pm10 >= 0 AND pm25 >= 0'),
    CheckConstraint('pm10_grade BETWEEN 1 AND 4 AND pm25_grade BETWEEN 1 AND 4'),
    CheckConstraint('expires_at > fetched_at'),
    schema=SCHEMA)

TABLES['air_quality_alerts'] = Table('air_quality_alerts', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('provider', Text(), nullable=False),
    Column('external_id', Text(), nullable=False),
    Column('source_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_sources.id', ondelete='RESTRICT'), nullable=False),
    Column('observed_at', DateTime(timezone=True)),
    Column('fetched_at', DateTime(timezone=True), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('region_code', Text(), ForeignKey('skylibrary.regions.code'), nullable=False),
    Column('pollutant', Text(), nullable=False),
    Column('alert_level', Text(), nullable=False),
    Column('issued_at', DateTime(timezone=True), nullable=False),
    Column('ended_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('provider', 'external_id'),
    CheckConstraint("pollutant IN ('PM10', 'PM25')"),
    CheckConstraint("alert_level IN ('advisory', 'warning')"),
    CheckConstraint('ended_at IS NULL OR ended_at >= issued_at'),
    CheckConstraint('expires_at > fetched_at'),
    schema=SCHEMA)

TABLES['infection_news'] = Table('infection_news', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('provider', Text(), nullable=False),
    Column('external_id', Text(), nullable=False),
    Column('source_id', UUID(as_uuid=True), ForeignKey('skylibrary.content_sources.id', ondelete='RESTRICT'), nullable=False),
    Column('observed_at', DateTime(timezone=True)),
    Column('fetched_at', DateTime(timezone=True), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('title', Text(), nullable=False),
    Column('canonical_url', Text(), nullable=False, unique=True),
    Column('summary', Text()),
    Column('published_at', DateTime(timezone=True)),
    Column('is_official', Boolean(), nullable=False, server_default=text('false')),
    Column('body_hash', LargeBinary()),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('provider', 'external_id'),
    CheckConstraint('expires_at > fetched_at'),
    schema=SCHEMA)

TABLES['api_cache'] = Table('api_cache', Base.metadata,
    Column('cache_key', Text(), primary_key=True),
    Column('provider', Text(), nullable=False),
    Column('payload', JSONB(), nullable=False, server_default=text("'{}'::jsonb")),
    Column('fetched_at', DateTime(timezone=True), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    CheckConstraint('expires_at > fetched_at'),
    schema=SCHEMA)

TABLES['card_news'] = Table('card_news', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True),
    Column('kind', Text(), nullable=False, server_default=text("'card_news'")),
    Column('publish_date', Date(), nullable=False),
    Column('slot', SmallInteger(), nullable=False),
    Column('body', Text(), nullable=False),
    Column('generation_model', Text()),
    CheckConstraint("kind='card_news'"),
    ForeignKeyConstraint(['id', 'kind'], ['skylibrary.content_versions.id', 'skylibrary.content_versions.kind'], ondelete='RESTRICT'),
    CheckConstraint('slot BETWEEN 1 AND 3'),
    schema=SCHEMA)

TABLES['daily_card_slots'] = Table('daily_card_slots', Base.metadata,
    Column('publish_date', Date(), nullable=False),
    Column('slot', SmallInteger(), nullable=False),
    Column('content_id', UUID(as_uuid=True), ForeignKey('skylibrary.contents.id', ondelete='RESTRICT'), nullable=False),
    PrimaryKeyConstraint('publish_date', 'slot'),
    UniqueConstraint('content_id'),
    CheckConstraint('slot BETWEEN 1 AND 3'),
    schema=SCHEMA)

TABLES['idempotency_keys'] = Table('idempotency_keys', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('operation', Text(), nullable=False),
    Column('key_digest', LargeBinary(), nullable=False),
    Column('request_digest', LargeBinary(), nullable=False),
    Column('resource_id', UUID(as_uuid=True)),
    Column('status', Text(), nullable=False),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('user_id', 'operation', 'key_digest'),
    CheckConstraint("status IN ('pending', 'completed', 'failed')"),
    CheckConstraint('expires_at > created_at'),
    schema=SCHEMA)

TABLES['jobs'] = Table('jobs', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE')),
    Column('kind', Text(), nullable=False),
    Column('request_id', UUID(as_uuid=True), nullable=False),
    Column('resource_id', UUID(as_uuid=True)),
    Column('status', Text(), nullable=False, server_default=text("'queued'")),
    Column('deadline', DateTime(timezone=True), nullable=False),
    Column('result_ref', UUID(as_uuid=True)),
    Column('error_code', Text()),
    Column('finished_at', DateTime(timezone=True)),
    Column('updated_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled', 'expired')"),
    CheckConstraint('deadline > created_at'),
    schema=SCHEMA)

TABLES['outbox_events'] = Table('outbox_events', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('job_id', UUID(as_uuid=True), ForeignKey('skylibrary.jobs.id', ondelete='CASCADE'), nullable=False),
    Column('event_type', Text(), nullable=False),
    Column('dedupe_key', Text(), nullable=False, unique=True),
    Column('available_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    Column('published_at', DateTime(timezone=True)),
    Column('attempts', Integer(), nullable=False, server_default=text('0')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint('attempts >= 0'),
    schema=SCHEMA)

TABLES['scheduled_jobs'] = Table('scheduled_jobs', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('job_name', Text(), nullable=False),
    Column('scheduled_for', DateTime(timezone=True), nullable=False),
    Column('status', Text(), nullable=False),
    Column('finished_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    UniqueConstraint('job_name', 'scheduled_for'),
    CheckConstraint("status IN ('running', 'succeeded', 'failed')"),
    schema=SCHEMA)

TABLES['integration_status'] = Table('integration_status', Base.metadata,
    Column('provider', Text(), primary_key=True),
    Column('status', Text(), nullable=False),
    Column('last_success_at', DateTime(timezone=True)),
    Column('last_attempt_at', DateTime(timezone=True)),
    Column('error_code', Text()),
    Column('updated_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("status IN ('unknown', 'ok', 'degraded', 'unavailable')"),
    schema=SCHEMA)

TABLES['system_events'] = Table('system_events', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('request_id', UUID(as_uuid=True)),
    Column('severity', Text(), nullable=False),
    Column('event_code', Text(), nullable=False),
    Column('duration_ms', Integer()),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("severity IN ('info', 'warning', 'error')"),
    CheckConstraint('duration_ms IS NULL OR duration_ms >= 0'),
    schema=SCHEMA)

TABLES['audit_logs'] = Table('audit_logs', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('actor_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('action', Text(), nullable=False),
    Column('target_type', Text(), nullable=False),
    Column('target_id', UUID(as_uuid=True)),
    Column('outcome', Text(), nullable=False),
    Column('request_id', UUID(as_uuid=True), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("outcome IN ('success', 'denied', 'failure')"),
    schema=SCHEMA)

TABLES['app_versions'] = Table('app_versions', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('version_code', Integer(), nullable=False, unique=True),
    Column('version_name', Text(), nullable=False),
    Column('min_supported_code', Integer(), nullable=False),
    Column('download_url', Text(), nullable=False),
    Column('sha256', LargeBinary(), nullable=False),
    Column('status', Text(), nullable=False, server_default=text("'draft'")),
    Column('released_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint('version_code >= min_supported_code AND min_supported_code > 0'),
    CheckConstraint('octet_length(sha256)=32'),
    CheckConstraint("status IN ('draft', 'released', 'withdrawn')"),
    schema=SCHEMA)

TABLES['notification_tokens'] = Table('notification_tokens', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='CASCADE'), nullable=False),
    Column('token_ciphertext', LargeBinary(), nullable=False),
    Column('token_digest', LargeBinary(), nullable=False, unique=True),
    Column('revoked_at', DateTime(timezone=True)),
    Column('last_seen_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    schema=SCHEMA)

TABLES['notification_history'] = Table('notification_history', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('token_id', UUID(as_uuid=True), ForeignKey('skylibrary.notification_tokens.id', ondelete='CASCADE'), nullable=False),
    Column('event_code', Text(), nullable=False),
    Column('status', Text(), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("status IN ('sent', 'failed', 'skipped')"),
    schema=SCHEMA)

TABLES['deletion_requests'] = Table('deletion_requests', Base.metadata,
    Column('id', UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()')),
    Column('user_id', UUID(as_uuid=True), ForeignKey('skylibrary.users.id', ondelete='SET NULL')),
    Column('subject_digest', LargeBinary(), nullable=False),
    Column('status', Text(), nullable=False),
    Column('completed_at', DateTime(timezone=True)),
    Column('expires_at', DateTime(timezone=True), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=text('now()')),
    CheckConstraint("status IN ('pending', 'running', 'completed', 'failed')"),
    CheckConstraint('expires_at > created_at'),
    schema=SCHEMA)

Index('ix_users_01', text('lower(username)'), unique=True, _table=TABLES['users'])
Index('ix_users_02', text('lower(email)'), unique=True, _table=TABLES['users'])
Index('ix_user_roles_01', TABLES['user_roles'].c['role_code'], _table=TABLES['user_roles'])
Index('ix_admin_invites_01', TABLES['admin_invites'].c['expires_at'], _table=TABLES['admin_invites'])
Index('ix_email_verifications_01', TABLES['email_verifications'].c['email_normalized'], TABLES['email_verifications'].c['purpose'], text('created_at DESC'), _table=TABLES['email_verifications'])
Index('ix_email_verifications_02', TABLES['email_verifications'].c['expires_at'], _table=TABLES['email_verifications'])
Index('ix_refresh_tokens_01', TABLES['refresh_tokens'].c['user_id'], TABLES['refresh_tokens'].c['family_id'], _table=TABLES['refresh_tokens'])
Index('ix_refresh_tokens_02', TABLES['refresh_tokens'].c['expires_at'], _table=TABLES['refresh_tokens'])
Index('ix_refresh_tokens_03', TABLES['refresh_tokens'].c['parent_id'], unique=True, postgresql_where=text('parent_id IS NOT NULL'), _table=TABLES['refresh_tokens'])
Index('ix_password_reset_tokens_01', TABLES['password_reset_tokens'].c['user_id'], _table=TABLES['password_reset_tokens'])
Index('ix_password_reset_tokens_02', TABLES['password_reset_tokens'].c['expires_at'], _table=TABLES['password_reset_tokens'])
Index('ix_user_consents_01', TABLES['user_consents'].c['user_id'], TABLES['user_consents'].c['policy_version_id'], text('created_at DESC'), _table=TABLES['user_consents'])
Index('ix_admin_mfa_credentials_01', TABLES['admin_mfa_credentials'].c['user_id'], _table=TABLES['admin_mfa_credentials'])
Index('ix_education_categories_01', TABLES['education_categories'].c['grade_code'], TABLES['education_categories'].c['parent_id'], TABLES['education_categories'].c['sort_order'], _table=TABLES['education_categories'])
Index('ix_content_versions_01', TABLES['content_versions'].c['content_id'], text('version_no DESC'), _table=TABLES['content_versions'])
Index('ix_content_version_sources_01', TABLES['content_version_sources'].c['source_id'], _table=TABLES['content_version_sources'])
Index('ix_content_grade_mappings_01', TABLES['content_grade_mappings'].c['grade_code'], TABLES['content_grade_mappings'].c['version_id'], _table=TABLES['content_grade_mappings'])
Index('ix_content_category_mappings_01', TABLES['content_category_mappings'].c['category_id'], TABLES['content_category_mappings'].c['version_id'], _table=TABLES['content_category_mappings'])
Index('ix_content_reviews_01', TABLES['content_reviews'].c['version_id'], text('created_at DESC'), _table=TABLES['content_reviews'])
Index('ix_content_publications_01', TABLES['content_publications'].c['content_id'], unique=True, postgresql_where=text('revoked_at IS NULL'), _table=TABLES['content_publications'])
Index('ix_content_publications_02', TABLES['content_publications'].c['version_id'], _table=TABLES['content_publications'])
Index('ix_content_publications_03', TABLES['content_publications'].c['expires_at'], _table=TABLES['content_publications'])
Index('ix_content_reports_01', TABLES['content_reports'].c['status'], TABLES['content_reports'].c['created_at'], _table=TABLES['content_reports'])
Index('ix_content_reports_02', TABLES['content_reports'].c['user_id'], _table=TABLES['content_reports'])
Index('ix_video_validation_logs_01', TABLES['video_validation_logs'].c['video_version_id'], text('created_at DESC'), _table=TABLES['video_validation_logs'])
Index('ix_learning_progress_01', TABLES['learning_progress'].c['user_id'], text('updated_at DESC'), _table=TABLES['learning_progress'])
Index('ix_learning_history_01', TABLES['learning_history'].c['user_id'], text('created_at DESC'), _table=TABLES['learning_history'])
Index('ix_quiz_choices_01', TABLES['quiz_choices'].c['question_id'], unique=True, postgresql_where=text('is_correct'), _table=TABLES['quiz_choices'])
Index('ix_quiz_results_01', TABLES['quiz_results'].c['user_id'], text('created_at DESC'), _table=TABLES['quiz_results'])
Index('ix_quiz_answers_01', TABLES['quiz_answers'].c['question_id'], _table=TABLES['quiz_answers'])
Index('ix_rag_chunks_01', TABLES['rag_chunks'].c['search_terms'], postgresql_using='gin', _table=TABLES['rag_chunks'])
Index('ix_rag_embeddings_01', TABLES['rag_embeddings'].c['model_id'], _table=TABLES['rag_embeddings'])
Index('ix_rag_index_versions_01', text('(1)'), unique=True, postgresql_where=text("status='active'"), _table=TABLES['rag_index_versions'])
Index('ix_rag_index_members_01', TABLES['rag_index_members'].c['embedding_id'], _table=TABLES['rag_index_members'])
Index('ix_rag_evaluation_runs_01', TABLES['rag_evaluation_runs'].c['index_id'], text('created_at DESC'), _table=TABLES['rag_evaluation_runs'])
Index('ix_emergency_steps_01', TABLES['emergency_steps'].c['protocol_id'], unique=True, postgresql_where=text('is_entry'), _table=TABLES['emergency_steps'])
Index('ix_emergency_branches_01', TABLES['emergency_branches'].c['protocol_id'], TABLES['emergency_branches'].c['from_step_id'], _table=TABLES['emergency_branches'])
Index('ix_emergency_prohibitions_01', TABLES['emergency_prohibitions'].c['protocol_id'], TABLES['emergency_prohibitions'].c['step_id'], _table=TABLES['emergency_prohibitions'])
Index('ix_offline_bundles_01', TABLES['offline_bundles'].c['expires_at'], _table=TABLES['offline_bundles'])
Index('ix_offline_bundle_members_01', TABLES['offline_bundle_members'].c['protocol_id'], _table=TABLES['offline_bundle_members'])
Index('ix_simulation_steps_01', TABLES['simulation_steps'].c['scenario_version_id'], unique=True, postgresql_where=text('is_entry'), _table=TABLES['simulation_steps'])
Index('ix_simulation_choices_01', TABLES['simulation_choices'].c['step_id'], _table=TABLES['simulation_choices'])
Index('ix_simulation_sessions_01', TABLES['simulation_sessions'].c['user_id'], text('updated_at DESC'), _table=TABLES['simulation_sessions'])
Index('ix_ai_conversations_01', TABLES['ai_conversations'].c['user_id'], text('updated_at DESC'), _table=TABLES['ai_conversations'])
Index('ix_ai_conversations_02', TABLES['ai_conversations'].c['expires_at'], _table=TABLES['ai_conversations'])
Index('ix_ai_tool_logs_01', TABLES['ai_tool_logs'].c['request_id'], _table=TABLES['ai_tool_logs'])
Index('ix_ai_tool_logs_02', TABLES['ai_tool_logs'].c['created_at'], _table=TABLES['ai_tool_logs'])
Index('ix_ai_checkpoints_01', TABLES['ai_checkpoints'].c['expires_at'], _table=TABLES['ai_checkpoints'])
Index('ix_aed_locations_01', TABLES['aed_locations'].c['region_code'], _table=TABLES['aed_locations'])
Index('ix_aed_locations_02', TABLES['aed_locations'].c['latitude'], TABLES['aed_locations'].c['longitude'], _table=TABLES['aed_locations'])
Index('ix_shelter_locations_01', TABLES['shelter_locations'].c['region_code'], _table=TABLES['shelter_locations'])
Index('ix_shelter_locations_02', TABLES['shelter_locations'].c['latitude'], TABLES['shelter_locations'].c['longitude'], _table=TABLES['shelter_locations'])
Index('ix_disaster_alerts_01', TABLES['disaster_alerts'].c['region_code'], text('issued_at DESC'), _table=TABLES['disaster_alerts'])
Index('ix_air_quality_stations_01', TABLES['air_quality_stations'].c['region_code'], _table=TABLES['air_quality_stations'])
Index('ix_air_quality_records_01', TABLES['air_quality_records'].c['station_id'], text('measured_at DESC'), _table=TABLES['air_quality_records'])
Index('ix_air_quality_alerts_01', TABLES['air_quality_alerts'].c['region_code'], text('issued_at DESC'), _table=TABLES['air_quality_alerts'])
Index('ix_infection_news_01', text('published_at DESC'), _table=TABLES['infection_news'])
Index('ix_api_cache_01', TABLES['api_cache'].c['expires_at'], _table=TABLES['api_cache'])
Index('ix_card_news_01', TABLES['card_news'].c['publish_date'], TABLES['card_news'].c['slot'], _table=TABLES['card_news'])
Index('ix_idempotency_keys_01', TABLES['idempotency_keys'].c['expires_at'], _table=TABLES['idempotency_keys'])
Index('ix_jobs_01', TABLES['jobs'].c['user_id'], text('created_at DESC'), _table=TABLES['jobs'])
Index('ix_jobs_02', TABLES['jobs'].c['status'], TABLES['jobs'].c['deadline'], _table=TABLES['jobs'])
Index('ix_outbox_events_01', TABLES['outbox_events'].c['available_at'], postgresql_where=text('published_at IS NULL'), _table=TABLES['outbox_events'])
Index('ix_scheduled_jobs_01', TABLES['scheduled_jobs'].c['created_at'], _table=TABLES['scheduled_jobs'])
Index('ix_system_events_01', TABLES['system_events'].c['created_at'], _table=TABLES['system_events'])
Index('ix_system_events_02', TABLES['system_events'].c['request_id'], _table=TABLES['system_events'])
Index('ix_audit_logs_01', TABLES['audit_logs'].c['created_at'], _table=TABLES['audit_logs'])
Index('ix_audit_logs_02', TABLES['audit_logs'].c['actor_id'], text('created_at DESC'), _table=TABLES['audit_logs'])
Index('ix_notification_tokens_01', TABLES['notification_tokens'].c['user_id'], _table=TABLES['notification_tokens'])
Index('ix_notification_history_01', TABLES['notification_history'].c['created_at'], _table=TABLES['notification_history'])
Index('ix_deletion_requests_01', TABLES['deletion_requests'].c['status'], TABLES['deletion_requests'].c['created_at'], _table=TABLES['deletion_requests'])
Index('ix_deletion_requests_02', TABLES['deletion_requests'].c['expires_at'], _table=TABLES['deletion_requests'])
Index('ix_fk_user_roles_286', TABLES['user_roles'].c['granted_by'], _table=TABLES['user_roles'])
Index('ix_fk_admin_invites_287', TABLES['admin_invites'].c['role_code'], _table=TABLES['admin_invites'])
Index('ix_fk_admin_invites_288', TABLES['admin_invites'].c['created_by'], _table=TABLES['admin_invites'])
Index('ix_fk_admin_invites_289', TABLES['admin_invites'].c['used_by'], _table=TABLES['admin_invites'])
Index('ix_fk_refresh_tokens_290', TABLES['refresh_tokens'].c['parent_id'], TABLES['refresh_tokens'].c['user_id'], TABLES['refresh_tokens'].c['family_id'], _table=TABLES['refresh_tokens'])
Index('ix_fk_user_consents_291', TABLES['user_consents'].c['policy_version_id'], _table=TABLES['user_consents'])
Index('ix_fk_education_categories_292', TABLES['education_categories'].c['parent_id'], TABLES['education_categories'].c['grade_code'], _table=TABLES['education_categories'])
Index('ix_fk_user_settings_293', TABLES['user_settings'].c['grade_code'], _table=TABLES['user_settings'])
Index('ix_fk_contents_294', TABLES['contents'].c['created_by'], _table=TABLES['contents'])
Index('ix_fk_content_versions_295', TABLES['content_versions'].c['created_by'], _table=TABLES['content_versions'])
Index('ix_fk_content_versions_296', TABLES['content_versions'].c['content_id'], TABLES['content_versions'].c['kind'], _table=TABLES['content_versions'])
Index('ix_fk_content_category_mappings_297', TABLES['content_category_mappings'].c['version_id'], TABLES['content_category_mappings'].c['grade_code'], _table=TABLES['content_category_mappings'])
Index('ix_fk_content_category_mappings_298', TABLES['content_category_mappings'].c['category_id'], TABLES['content_category_mappings'].c['grade_code'], _table=TABLES['content_category_mappings'])
Index('ix_fk_content_reviews_299', TABLES['content_reviews'].c['reviewer_id'], _table=TABLES['content_reviews'])
Index('ix_fk_content_publications_300', TABLES['content_publications'].c['published_by'], _table=TABLES['content_publications'])
Index('ix_fk_content_publications_301', TABLES['content_publications'].c['version_id'], TABLES['content_publications'].c['content_id'], _table=TABLES['content_publications'])
Index('ix_fk_content_publications_302', TABLES['content_publications'].c['review_id'], TABLES['content_publications'].c['version_id'], TABLES['content_publications'].c['review_decision'], _table=TABLES['content_publications'])
Index('ix_fk_content_reports_303', TABLES['content_reports'].c['version_id'], _table=TABLES['content_reports'])
Index('ix_fk_education_videos_304', TABLES['education_videos'].c['id'], TABLES['education_videos'].c['kind'], _table=TABLES['education_videos'])
Index('ix_fk_video_validation_logs_305', TABLES['video_validation_logs'].c['validator_id'], _table=TABLES['video_validation_logs'])
Index('ix_fk_learning_progress_306', TABLES['learning_progress'].c['video_version_id'], _table=TABLES['learning_progress'])
Index('ix_fk_learning_history_307', TABLES['learning_history'].c['video_version_id'], _table=TABLES['learning_history'])
Index('ix_fk_quizzes_308', TABLES['quizzes'].c['video_version_id'], _table=TABLES['quizzes'])
Index('ix_fk_quizzes_309', TABLES['quizzes'].c['id'], TABLES['quizzes'].c['kind'], _table=TABLES['quizzes'])
Index('ix_fk_quiz_results_310', TABLES['quiz_results'].c['quiz_version_id'], _table=TABLES['quiz_results'])
Index('ix_fk_quiz_answers_311', TABLES['quiz_answers'].c['result_id'], TABLES['quiz_answers'].c['quiz_version_id'], _table=TABLES['quiz_answers'])
Index('ix_fk_quiz_answers_312', TABLES['quiz_answers'].c['question_id'], TABLES['quiz_answers'].c['quiz_version_id'], _table=TABLES['quiz_answers'])
Index('ix_fk_quiz_answers_313', TABLES['quiz_answers'].c['choice_id'], TABLES['quiz_answers'].c['question_id'], _table=TABLES['quiz_answers'])
Index('ix_fk_rag_documents_314', TABLES['rag_documents'].c['id'], TABLES['rag_documents'].c['kind'], _table=TABLES['rag_documents'])
Index('ix_fk_rag_embeddings_315', TABLES['rag_embeddings'].c['model_id'], TABLES['rag_embeddings'].c['dimension'], _table=TABLES['rag_embeddings'])
Index('ix_fk_rag_index_versions_316', TABLES['rag_index_versions'].c['model_id'], _table=TABLES['rag_index_versions'])
Index('ix_fk_rag_index_versions_317', TABLES['rag_index_versions'].c['approved_by'], _table=TABLES['rag_index_versions'])
Index('ix_fk_rag_index_members_318', TABLES['rag_index_members'].c['index_id'], TABLES['rag_index_members'].c['model_id'], _table=TABLES['rag_index_members'])
Index('ix_fk_rag_index_members_319', TABLES['rag_index_members'].c['embedding_id'], TABLES['rag_index_members'].c['chunk_id'], TABLES['rag_index_members'].c['model_id'], _table=TABLES['rag_index_members'])
Index('ix_fk_emergency_protocol_versions_320', TABLES['emergency_protocol_versions'].c['id'], TABLES['emergency_protocol_versions'].c['kind'], _table=TABLES['emergency_protocol_versions'])
Index('ix_fk_emergency_questions_321', TABLES['emergency_questions'].c['step_id'], TABLES['emergency_questions'].c['protocol_id'], _table=TABLES['emergency_questions'])
Index('ix_fk_emergency_branches_322', TABLES['emergency_branches'].c['question_id'], TABLES['emergency_branches'].c['protocol_id'], TABLES['emergency_branches'].c['from_step_id'], _table=TABLES['emergency_branches'])
Index('ix_fk_emergency_branches_323', TABLES['emergency_branches'].c['option_id'], TABLES['emergency_branches'].c['question_id'], _table=TABLES['emergency_branches'])
Index('ix_fk_emergency_branches_324', TABLES['emergency_branches'].c['to_step_id'], TABLES['emergency_branches'].c['protocol_id'], _table=TABLES['emergency_branches'])
Index('ix_fk_emergency_prohibitions_325', TABLES['emergency_prohibitions'].c['step_id'], TABLES['emergency_prohibitions'].c['protocol_id'], _table=TABLES['emergency_prohibitions'])
Index('ix_fk_simulation_scenarios_326', TABLES['simulation_scenarios'].c['id'], TABLES['simulation_scenarios'].c['kind'], _table=TABLES['simulation_scenarios'])
Index('ix_fk_simulation_choices_327', TABLES['simulation_choices'].c['scenario_version_id'], _table=TABLES['simulation_choices'])
Index('ix_fk_simulation_choices_328', TABLES['simulation_choices'].c['step_id'], TABLES['simulation_choices'].c['scenario_version_id'], _table=TABLES['simulation_choices'])
Index('ix_fk_simulation_choices_329', TABLES['simulation_choices'].c['next_step_id'], TABLES['simulation_choices'].c['scenario_version_id'], _table=TABLES['simulation_choices'])
Index('ix_fk_simulation_sessions_330', TABLES['simulation_sessions'].c['scenario_version_id'], _table=TABLES['simulation_sessions'])
Index('ix_fk_simulation_sessions_331', TABLES['simulation_sessions'].c['current_step_id'], TABLES['simulation_sessions'].c['scenario_version_id'], _table=TABLES['simulation_sessions'])
Index('ix_fk_simulation_answers_332', TABLES['simulation_answers'].c['session_id'], TABLES['simulation_answers'].c['scenario_version_id'], _table=TABLES['simulation_answers'])
Index('ix_fk_simulation_answers_333', TABLES['simulation_answers'].c['choice_id'], TABLES['simulation_answers'].c['step_id'], TABLES['simulation_answers'].c['scenario_version_id'], _table=TABLES['simulation_answers'])
Index('ix_fk_ai_citations_334', TABLES['ai_citations'].c['chunk_id'], _table=TABLES['ai_citations'])
Index('ix_fk_ai_citations_335', TABLES['ai_citations'].c['source_id'], _table=TABLES['ai_citations'])
Index('ix_fk_ai_tool_logs_336', TABLES['ai_tool_logs'].c['conversation_id'], _table=TABLES['ai_tool_logs'])
Index('ix_fk_regions_337', TABLES['regions'].c['parent_code'], _table=TABLES['regions'])
Index('ix_fk_aed_locations_338', TABLES['aed_locations'].c['source_id'], _table=TABLES['aed_locations'])
Index('ix_fk_shelter_locations_339', TABLES['shelter_locations'].c['source_id'], _table=TABLES['shelter_locations'])
Index('ix_fk_disaster_alerts_340', TABLES['disaster_alerts'].c['source_id'], _table=TABLES['disaster_alerts'])
Index('ix_fk_air_quality_stations_341', TABLES['air_quality_stations'].c['source_id'], _table=TABLES['air_quality_stations'])
Index('ix_fk_air_quality_alerts_342', TABLES['air_quality_alerts'].c['source_id'], _table=TABLES['air_quality_alerts'])
Index('ix_fk_infection_news_343', TABLES['infection_news'].c['source_id'], _table=TABLES['infection_news'])
Index('ix_fk_card_news_344', TABLES['card_news'].c['id'], TABLES['card_news'].c['kind'], _table=TABLES['card_news'])
Index('ix_fk_outbox_events_345', TABLES['outbox_events'].c['job_id'], _table=TABLES['outbox_events'])
Index('ix_fk_notification_history_346', TABLES['notification_history'].c['token_id'], _table=TABLES['notification_history'])
Index('ix_fk_deletion_requests_347', TABLES['deletion_requests'].c['user_id'], _table=TABLES['deletion_requests'])

class Users(Base):
    __table__ = TABLES['users']

class Roles(Base):
    __table__ = TABLES['roles']

class UserRoles(Base):
    __table__ = TABLES['user_roles']

class AdminInvites(Base):
    __table__ = TABLES['admin_invites']

class EmailVerifications(Base):
    __table__ = TABLES['email_verifications']

class RefreshTokens(Base):
    __table__ = TABLES['refresh_tokens']

class PasswordResetTokens(Base):
    __table__ = TABLES['password_reset_tokens']

class PolicyVersions(Base):
    __table__ = TABLES['policy_versions']

class UserConsents(Base):
    __table__ = TABLES['user_consents']

class AdminMfaCredentials(Base):
    __table__ = TABLES['admin_mfa_credentials']

class EducationGrades(Base):
    __table__ = TABLES['education_grades']

class EducationCategories(Base):
    __table__ = TABLES['education_categories']

class UserSettings(Base):
    __table__ = TABLES['user_settings']

class ContentSources(Base):
    __table__ = TABLES['content_sources']

class Contents(Base):
    __table__ = TABLES['contents']

class ContentVersions(Base):
    __table__ = TABLES['content_versions']

class ContentVersionSources(Base):
    __table__ = TABLES['content_version_sources']

class ContentGradeMappings(Base):
    __table__ = TABLES['content_grade_mappings']

class ContentCategoryMappings(Base):
    __table__ = TABLES['content_category_mappings']

class ContentReviews(Base):
    __table__ = TABLES['content_reviews']

class ContentPublications(Base):
    __table__ = TABLES['content_publications']

class ContentReports(Base):
    __table__ = TABLES['content_reports']

class EducationVideos(Base):
    __table__ = TABLES['education_videos']

class VideoValidationLogs(Base):
    __table__ = TABLES['video_validation_logs']

class LearningProgress(Base):
    __table__ = TABLES['learning_progress']

class LearningHistory(Base):
    __table__ = TABLES['learning_history']

class Quizzes(Base):
    __table__ = TABLES['quizzes']

class QuizQuestions(Base):
    __table__ = TABLES['quiz_questions']

class QuizChoices(Base):
    __table__ = TABLES['quiz_choices']

class QuizResults(Base):
    __table__ = TABLES['quiz_results']

class QuizAnswers(Base):
    __table__ = TABLES['quiz_answers']

class RagDocuments(Base):
    __table__ = TABLES['rag_documents']

class RagChunks(Base):
    __table__ = TABLES['rag_chunks']

class EmbeddingModels(Base):
    __table__ = TABLES['embedding_models']

class RagEmbeddings(Base):
    __table__ = TABLES['rag_embeddings']

class RagIndexVersions(Base):
    __table__ = TABLES['rag_index_versions']

class RagIndexMembers(Base):
    __table__ = TABLES['rag_index_members']

class RagEvaluationRuns(Base):
    __table__ = TABLES['rag_evaluation_runs']

class EmergencyProtocolVersions(Base):
    __table__ = TABLES['emergency_protocol_versions']

class EmergencySteps(Base):
    __table__ = TABLES['emergency_steps']

class EmergencyQuestions(Base):
    __table__ = TABLES['emergency_questions']

class EmergencyQuestionOptions(Base):
    __table__ = TABLES['emergency_question_options']

class EmergencyBranches(Base):
    __table__ = TABLES['emergency_branches']

class EmergencyProhibitions(Base):
    __table__ = TABLES['emergency_prohibitions']

class OfflineBundles(Base):
    __table__ = TABLES['offline_bundles']

class OfflineBundleMembers(Base):
    __table__ = TABLES['offline_bundle_members']

class SimulationScenarios(Base):
    __table__ = TABLES['simulation_scenarios']

class SimulationSteps(Base):
    __table__ = TABLES['simulation_steps']

class SimulationChoices(Base):
    __table__ = TABLES['simulation_choices']

class SimulationSessions(Base):
    __table__ = TABLES['simulation_sessions']

class SimulationAnswers(Base):
    __table__ = TABLES['simulation_answers']

class SimulationResults(Base):
    __table__ = TABLES['simulation_results']

class AiConversations(Base):
    __table__ = TABLES['ai_conversations']

class AiMessages(Base):
    __table__ = TABLES['ai_messages']

class AiCitations(Base):
    __table__ = TABLES['ai_citations']

class AiToolLogs(Base):
    __table__ = TABLES['ai_tool_logs']

class AiCheckpoints(Base):
    __table__ = TABLES['ai_checkpoints']

class Regions(Base):
    __table__ = TABLES['regions']

class AedLocations(Base):
    __table__ = TABLES['aed_locations']

class ShelterLocations(Base):
    __table__ = TABLES['shelter_locations']

class DisasterAlerts(Base):
    __table__ = TABLES['disaster_alerts']

class AirQualityStations(Base):
    __table__ = TABLES['air_quality_stations']

class AirQualityRecords(Base):
    __table__ = TABLES['air_quality_records']

class AirQualityAlerts(Base):
    __table__ = TABLES['air_quality_alerts']

class InfectionNews(Base):
    __table__ = TABLES['infection_news']

class ApiCache(Base):
    __table__ = TABLES['api_cache']

class CardNews(Base):
    __table__ = TABLES['card_news']

class DailyCardSlots(Base):
    __table__ = TABLES['daily_card_slots']

class IdempotencyKeys(Base):
    __table__ = TABLES['idempotency_keys']

class Jobs(Base):
    __table__ = TABLES['jobs']

class OutboxEvents(Base):
    __table__ = TABLES['outbox_events']

class ScheduledJobs(Base):
    __table__ = TABLES['scheduled_jobs']

class IntegrationStatus(Base):
    __table__ = TABLES['integration_status']

class SystemEvents(Base):
    __table__ = TABLES['system_events']

class AuditLogs(Base):
    __table__ = TABLES['audit_logs']

class AppVersions(Base):
    __table__ = TABLES['app_versions']

class NotificationTokens(Base):
    __table__ = TABLES['notification_tokens']

class NotificationHistory(Base):
    __table__ = TABLES['notification_history']

class DeletionRequests(Base):
    __table__ = TABLES['deletion_requests']
