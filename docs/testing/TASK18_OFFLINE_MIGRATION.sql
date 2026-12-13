BEGIN;

CREATE TABLE public.alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001_dev_vector

CREATE EXTENSION IF NOT EXISTS vector;

INSERT INTO public.alembic_version (version_num) VALUES ('0001_dev_vector') RETURNING public.alembic_version.version_num;

-- Running upgrade 0001_dev_vector -> 0002_business_schema

CREATE SCHEMA skylibrary;

SET LOCAL search_path = skylibrary, public;

CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    username text NOT NULL,
    email text NOT NULL,
    display_name text NOT NULL,
    password_hash text NOT NULL,
    status text NOT NULL DEFAULT 'pending',
    email_verified_at timestamptz,
    auth_version integer NOT NULL DEFAULT 0,
    updated_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (length(username) BETWEEN 3 AND 64),
    CHECK (length(email) <= 254),
    CHECK (length(display_name) BETWEEN 1 AND 100),
    CHECK (status IN ('pending', 'active', 'disabled', 'deleting')),
    CHECK (auth_version >= 0)
);

CREATE UNIQUE INDEX ix_users_01 ON users (lower(username));

CREATE UNIQUE INDEX ix_users_02 ON users (lower(email));

CREATE TABLE roles (
    code text PRIMARY KEY,
    description text NOT NULL,
    CHECK (code IN ('USER', 'CONTENT_EDITOR', 'CONTENT_REVIEWER', 'ADMIN', 'SUPER_ADMIN'))
);

CREATE TABLE user_roles (
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_code text NOT NULL REFERENCES roles(code) ON DELETE RESTRICT,
    granted_by uuid REFERENCES users(id) ON DELETE SET NULL,
    granted_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, role_code)
);

CREATE INDEX ix_user_roles_01 ON user_roles (role_code);

CREATE TABLE admin_invites (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code_digest bytea NOT NULL UNIQUE,
    role_code text NOT NULL REFERENCES roles(code),
    created_by uuid REFERENCES users(id) ON DELETE SET NULL,
    used_by uuid REFERENCES users(id) ON DELETE SET NULL,
    expires_at timestamptz NOT NULL,
    used_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (expires_at > created_at),
    CHECK (role_code <> 'USER')
);

CREATE INDEX ix_admin_invites_01 ON admin_invites (expires_at);

CREATE TABLE email_verifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email_normalized text NOT NULL,
    purpose text NOT NULL,
    code_digest bytea NOT NULL,
    expires_at timestamptz NOT NULL,
    consumed_at timestamptz,
    verified_at timestamptz,
    attempt_count integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (purpose IN ('register', 'change_email')),
    CHECK (attempt_count BETWEEN 0 AND 5),
    CHECK (expires_at > created_at)
);

CREATE INDEX ix_email_verifications_01 ON email_verifications (email_normalized, purpose, created_at DESC);

CREATE INDEX ix_email_verifications_02 ON email_verifications (expires_at);

CREATE TABLE refresh_tokens (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    family_id uuid NOT NULL,
    token_digest bytea NOT NULL UNIQUE,
    parent_id uuid,
    expires_at timestamptz NOT NULL,
    used_at timestamptz,
    revoked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, user_id, family_id),
    FOREIGN KEY (parent_id, user_id, family_id) REFERENCES refresh_tokens (id, user_id, family_id) ON DELETE CASCADE,
    CHECK (expires_at > created_at),
    CHECK (parent_id IS NULL OR parent_id <> id)
);

CREATE INDEX ix_refresh_tokens_01 ON refresh_tokens (user_id, family_id);

CREATE INDEX ix_refresh_tokens_02 ON refresh_tokens (expires_at);

CREATE UNIQUE INDEX ix_refresh_tokens_03 ON refresh_tokens (parent_id) WHERE parent_id IS NOT NULL;

CREATE TABLE password_reset_tokens (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_digest bytea NOT NULL UNIQUE,
    expires_at timestamptz NOT NULL,
    consumed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (expires_at > created_at)
);

CREATE INDEX ix_password_reset_tokens_01 ON password_reset_tokens (user_id);

CREATE INDEX ix_password_reset_tokens_02 ON password_reset_tokens (expires_at);

CREATE TABLE policy_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    policy_type text NOT NULL,
    version text NOT NULL,
    body_hash bytea NOT NULL,
    document_uri text NOT NULL,
    effective_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (policy_type, version)
);

CREATE TABLE user_consents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    policy_version_id uuid NOT NULL REFERENCES policy_versions(id) ON DELETE RESTRICT,
    decision text NOT NULL,
    legal_basis_code text NOT NULL,
    evidence_ref text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (decision IN ('accepted', 'withdrawn'))
);

CREATE INDEX ix_user_consents_01 ON user_consents (user_id, policy_version_id, created_at DESC);

CREATE TABLE admin_mfa_credentials (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    method text NOT NULL,
    credential_id bytea NOT NULL UNIQUE,
    public_key bytea,
    encrypted_secret bytea,
    revoked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (method IN ('webauthn', 'totp')),
    CHECK ((method='webauthn' AND public_key IS NOT NULL AND encrypted_secret IS NULL) OR (method='totp' AND encrypted_secret IS NOT NULL AND public_key IS NULL))
);

CREATE INDEX ix_admin_mfa_credentials_01 ON admin_mfa_credentials (user_id);

CREATE TABLE education_grades (
    code text PRIMARY KEY,
    label text NOT NULL,
    sort_order smallint NOT NULL UNIQUE,
    CHECK (code IN ('E12', 'E34', 'E56', 'M', 'H'))
);

CREATE TABLE education_categories (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    grade_code text NOT NULL REFERENCES education_grades(code),
    parent_id uuid,
    depth smallint NOT NULL,
    code text NOT NULL,
    label text NOT NULL,
    sort_order integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, grade_code),
    FOREIGN KEY (parent_id, grade_code) REFERENCES education_categories (id, grade_code) ON DELETE RESTRICT,
    UNIQUE (grade_code, code),
    CHECK (depth BETWEEN 1 AND 3),
    CHECK ((depth = 1) = (parent_id IS NULL)),
    CHECK (parent_id IS NULL OR parent_id <> id)
);

CREATE INDEX ix_education_categories_01 ON education_categories (grade_code, parent_id, sort_order);

CREATE TABLE user_settings (
    user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    grade_code text REFERENCES education_grades(code),
    notifications_enabled boolean NOT NULL DEFAULT false,
    save_ai_history boolean NOT NULL DEFAULT false,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE content_sources (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    agency text NOT NULL,
    title text NOT NULL,
    canonical_url text NOT NULL,
    published_on date,
    license_note text,
    fetched_at timestamptz,
    source_status text NOT NULL DEFAULT 'candidate',
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (agency, canonical_url),
    CHECK (source_status IN ('candidate', 'verified', 'revoked'))
);

CREATE TABLE contents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind text NOT NULL,
    created_by uuid REFERENCES users(id) ON DELETE SET NULL,
    archived_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (kind IN ('video', 'quiz', 'rag_document', 'emergency', 'simulation', 'card_news')),
    UNIQUE (id, kind)
);

CREATE TABLE content_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    content_id uuid NOT NULL,
    kind text NOT NULL,
    version_no integer NOT NULL,
    title text NOT NULL,
    body_hash bytea NOT NULL,
    created_by uuid REFERENCES users(id) ON DELETE SET NULL,
    sealed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (content_id, kind) REFERENCES contents (id, kind) ON DELETE RESTRICT,
    UNIQUE (content_id, version_no),
    UNIQUE (id, content_id),
    UNIQUE (id, kind),
    CHECK (version_no > 0),
    CHECK (octet_length(body_hash)=32)
);

CREATE INDEX ix_content_versions_01 ON content_versions (content_id, version_no DESC);

CREATE TABLE content_version_sources (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    version_id uuid NOT NULL REFERENCES content_versions(id) ON DELETE RESTRICT,
    source_id uuid NOT NULL REFERENCES content_sources(id) ON DELETE RESTRICT,
    locator text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (version_id, source_id, locator)
);

CREATE INDEX ix_content_version_sources_01 ON content_version_sources (source_id);

CREATE TABLE content_grade_mappings (
    version_id uuid NOT NULL REFERENCES content_versions(id) ON DELETE RESTRICT,
    grade_code text NOT NULL REFERENCES education_grades(code),
    PRIMARY KEY (version_id, grade_code)
);

CREATE INDEX ix_content_grade_mappings_01 ON content_grade_mappings (grade_code, version_id);

CREATE TABLE content_category_mappings (
    version_id uuid NOT NULL REFERENCES content_versions(id) ON DELETE RESTRICT,
    grade_code text NOT NULL,
    category_id uuid NOT NULL,
    PRIMARY KEY (version_id, category_id),
    FOREIGN KEY (version_id, grade_code) REFERENCES content_grade_mappings (version_id, grade_code) ON DELETE RESTRICT,
    FOREIGN KEY (category_id, grade_code) REFERENCES education_categories (id, grade_code) ON DELETE RESTRICT
);

CREATE INDEX ix_content_category_mappings_01 ON content_category_mappings (category_id, version_id);

CREATE TABLE content_reviews (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    version_id uuid NOT NULL REFERENCES content_versions(id) ON DELETE RESTRICT,
    reviewer_id uuid REFERENCES users(id) ON DELETE SET NULL,
    decision text NOT NULL,
    review_note text NOT NULL,
    reviewed_hash bytea NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (decision IN ('approved', 'rejected')),
    UNIQUE (id, version_id, decision),
    CHECK (octet_length(reviewed_hash)=32)
);

CREATE INDEX ix_content_reviews_01 ON content_reviews (version_id, created_at DESC);

CREATE TABLE content_publications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    content_id uuid NOT NULL,
    version_id uuid NOT NULL,
    review_id uuid NOT NULL,
    review_decision text NOT NULL DEFAULT 'approved',
    published_by uuid REFERENCES users(id) ON DELETE SET NULL,
    published_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz,
    revoked_at timestamptz,
    revoke_reason text,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (version_id, content_id) REFERENCES content_versions (id, content_id) ON DELETE RESTRICT,
    FOREIGN KEY (review_id, version_id, review_decision) REFERENCES content_reviews (id, version_id, decision) ON DELETE RESTRICT,
    CHECK (review_decision='approved'),
    CHECK (expires_at IS NULL OR expires_at > published_at),
    CHECK (revoked_at IS NULL OR revoked_at >= published_at)
);

CREATE UNIQUE INDEX ix_content_publications_01 ON content_publications (content_id) WHERE revoked_at IS NULL;

CREATE INDEX ix_content_publications_02 ON content_publications (version_id);

CREATE INDEX ix_content_publications_03 ON content_publications (expires_at);

CREATE TABLE content_reports (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    version_id uuid NOT NULL REFERENCES content_versions(id) ON DELETE RESTRICT,
    user_id uuid REFERENCES users(id) ON DELETE SET NULL,
    reason_code text NOT NULL,
    redacted_note text,
    status text NOT NULL DEFAULT 'open',
    resolved_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN ('open', 'resolved', 'dismissed'))
);

CREATE INDEX ix_content_reports_01 ON content_reports (status, created_at);

CREATE INDEX ix_content_reports_02 ON content_reports (user_id);

CREATE TABLE education_videos (
    id uuid PRIMARY KEY,
    kind text NOT NULL DEFAULT 'video',
    playback_type text NOT NULL,
    playback_url text NOT NULL,
    duration_seconds integer,
    tracking_supported boolean NOT NULL DEFAULT false,
    provider_video_id text,
    CHECK (kind='video'),
    FOREIGN KEY (id, kind) REFERENCES content_versions (id, kind) ON DELETE RESTRICT,
    CHECK (playback_type IN ('mp4', 'hls', 'embed', 'external')),
    CHECK (duration_seconds IS NULL OR duration_seconds > 0),
    CHECK (playback_type <> 'external' OR tracking_supported = false)
);

CREATE TABLE video_validation_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    video_version_id uuid NOT NULL REFERENCES education_videos(id) ON DELETE RESTRICT,
    validator_id uuid REFERENCES users(id) ON DELETE SET NULL,
    result text NOT NULL,
    checks jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (result IN ('pass', 'fail', 'unknown'))
);

CREATE INDEX ix_video_validation_logs_01 ON video_validation_logs (video_version_id, created_at DESC);

CREATE TABLE learning_progress (
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    video_version_id uuid NOT NULL REFERENCES education_videos(id) ON DELETE RESTRICT,
    position_seconds integer NOT NULL DEFAULT 0,
    verified_watch_seconds integer NOT NULL DEFAULT 0,
    progress_percent numeric(5,2),
    status text NOT NULL DEFAULT 'not_started',
    revision integer NOT NULL DEFAULT 0,
    completed_at timestamptz,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, video_version_id),
    CHECK (status IN ('not_started', 'in_progress', 'completed', 'untrackable')),
    CHECK (position_seconds >= 0 AND verified_watch_seconds >= 0 AND revision >= 0),
    CHECK (progress_percent BETWEEN 0 AND 100),
    CHECK ((status='completed') = (completed_at IS NOT NULL)),
    CHECK (status <> 'untrackable' OR progress_percent IS NULL)
);

CREATE INDEX ix_learning_progress_01 ON learning_progress (user_id, updated_at DESC);

CREATE TABLE learning_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    video_version_id uuid NOT NULL REFERENCES education_videos(id) ON DELETE RESTRICT,
    event_type text NOT NULL,
    position_seconds integer,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (event_type IN ('start', 'resume', 'pause', 'complete')),
    CHECK (position_seconds IS NULL OR position_seconds >= 0)
);

CREATE INDEX ix_learning_history_01 ON learning_history (user_id, created_at DESC);

CREATE TABLE quizzes (
    id uuid PRIMARY KEY,
    kind text NOT NULL DEFAULT 'quiz',
    video_version_id uuid REFERENCES education_videos(id) ON DELETE RESTRICT,
    pass_percent numeric(5,2) NOT NULL DEFAULT 70,
    CHECK (kind='quiz'),
    FOREIGN KEY (id, kind) REFERENCES content_versions (id, kind) ON DELETE RESTRICT,
    CHECK (pass_percent BETWEEN 0 AND 100)
);

CREATE TABLE quiz_questions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    quiz_version_id uuid NOT NULL REFERENCES quizzes(id) ON DELETE RESTRICT,
    ordinal integer NOT NULL,
    question_type text NOT NULL,
    prompt text NOT NULL,
    explanation text NOT NULL,
    points integer NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (quiz_version_id, ordinal),
    UNIQUE (id, quiz_version_id),
    CHECK (question_type IN ('single', 'ox', 'scenario')),
    CHECK (ordinal > 0 AND points > 0)
);

CREATE TABLE quiz_choices (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    question_id uuid NOT NULL REFERENCES quiz_questions(id) ON DELETE RESTRICT,
    ordinal integer NOT NULL,
    label text NOT NULL,
    is_correct boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (question_id, ordinal),
    UNIQUE (id, question_id),
    CHECK (ordinal > 0)
);

CREATE UNIQUE INDEX ix_quiz_choices_01 ON quiz_choices (question_id) WHERE is_correct;

CREATE TABLE quiz_results (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    quiz_version_id uuid NOT NULL REFERENCES quizzes(id) ON DELETE RESTRICT,
    status text NOT NULL DEFAULT 'started',
    score integer,
    max_score integer,
    submitted_at timestamptz,
    revision integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, quiz_version_id),
    CHECK (status IN ('started', 'submitted', 'abandoned')),
    CHECK (score IS NULL OR (max_score IS NOT NULL AND score BETWEEN 0 AND max_score)),
    CHECK (max_score IS NULL OR max_score > 0),
    CHECK (status <> 'submitted' OR (submitted_at IS NOT NULL AND score IS NOT NULL)),
    CHECK (revision >= 0)
);

CREATE INDEX ix_quiz_results_01 ON quiz_results (user_id, created_at DESC);

CREATE TABLE quiz_answers (
    result_id uuid NOT NULL,
    quiz_version_id uuid NOT NULL,
    question_id uuid NOT NULL,
    choice_id uuid NOT NULL,
    awarded_points integer NOT NULL DEFAULT 0,
    answered_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (result_id, question_id),
    FOREIGN KEY (result_id, quiz_version_id) REFERENCES quiz_results (id, quiz_version_id) ON DELETE CASCADE,
    FOREIGN KEY (question_id, quiz_version_id) REFERENCES quiz_questions (id, quiz_version_id) ON DELETE RESTRICT,
    FOREIGN KEY (choice_id, question_id) REFERENCES quiz_choices (id, question_id) ON DELETE RESTRICT,
    CHECK (awarded_points >= 0)
);

CREATE INDEX ix_quiz_answers_01 ON quiz_answers (question_id);

CREATE TABLE rag_documents (
    id uuid PRIMARY KEY,
    kind text NOT NULL DEFAULT 'rag_document',
    object_uri text NOT NULL,
    file_sha256 bytea NOT NULL,
    media_type text NOT NULL,
    extractor_version text NOT NULL,
    extraction_status text NOT NULL,
    document_date date,
    CHECK (kind='rag_document'),
    FOREIGN KEY (id, kind) REFERENCES content_versions (id, kind) ON DELETE RESTRICT,
    CHECK (octet_length(file_sha256)=32),
    CHECK (extraction_status IN ('pending', 'passed', 'failed'))
);

CREATE TABLE rag_chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_version_id uuid NOT NULL REFERENCES rag_documents(id) ON DELETE RESTRICT,
    ordinal integer NOT NULL,
    body text NOT NULL,
    locator text NOT NULL,
    token_count integer NOT NULL,
    body_sha256 bytea NOT NULL,
    search_terms tsvector,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (document_version_id, ordinal),
    UNIQUE (id, document_version_id),
    CHECK (ordinal >= 0 AND token_count > 0),
    CHECK (octet_length(body_sha256)=32)
);

CREATE INDEX ix_rag_chunks_01 ON rag_chunks USING gin (search_terms);

CREATE TABLE embedding_models (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    model_name text NOT NULL,
    model_digest text NOT NULL,
    dimension integer NOT NULL,
    config jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (model_name, model_digest),
    UNIQUE (id, dimension),
    CHECK (dimension=1024)
);

CREATE TABLE rag_embeddings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    chunk_id uuid NOT NULL REFERENCES rag_chunks(id) ON DELETE RESTRICT,
    model_id uuid NOT NULL,
    dimension integer NOT NULL DEFAULT 1024,
    embedding vector(1024) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (model_id, dimension) REFERENCES embedding_models (id, dimension) ON DELETE RESTRICT,
    UNIQUE (chunk_id, model_id),
    UNIQUE (id, chunk_id, model_id),
    CHECK (dimension=1024)
);

CREATE INDEX ix_rag_embeddings_01 ON rag_embeddings (model_id);

CREATE TABLE rag_index_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id uuid NOT NULL REFERENCES embedding_models(id) ON DELETE RESTRICT,
    release_no integer NOT NULL UNIQUE,
    status text NOT NULL DEFAULT 'staging',
    approved_by uuid REFERENCES users(id) ON DELETE SET NULL,
    approved_at timestamptz,
    activated_at timestamptz,
    retired_at timestamptz,
    config jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, model_id),
    CHECK (status IN ('staging', 'approved', 'active', 'retired', 'failed')),
    CHECK (release_no > 0),
    CHECK (status NOT IN ('approved','active') OR approved_at IS NOT NULL),
    CHECK (status <> 'active' OR activated_at IS NOT NULL)
);

CREATE UNIQUE INDEX ix_rag_index_versions_01 ON rag_index_versions ((1)) WHERE status='active';

CREATE TABLE rag_index_members (
    index_id uuid NOT NULL,
    model_id uuid NOT NULL,
    chunk_id uuid NOT NULL,
    embedding_id uuid NOT NULL,
    PRIMARY KEY (index_id, chunk_id),
    FOREIGN KEY (index_id, model_id) REFERENCES rag_index_versions (id, model_id) ON DELETE CASCADE,
    FOREIGN KEY (embedding_id, chunk_id, model_id) REFERENCES rag_embeddings (id, chunk_id, model_id) ON DELETE RESTRICT
);

CREATE INDEX ix_rag_index_members_01 ON rag_index_members (embedding_id);

CREATE TABLE rag_evaluation_runs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    index_id uuid NOT NULL REFERENCES rag_index_versions(id) ON DELETE RESTRICT,
    dataset_digest text NOT NULL,
    metrics jsonb NOT NULL DEFAULT '{}'::jsonb,
    case_count integer NOT NULL,
    result text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (case_count > 0),
    CHECK (result IN ('pass', 'fail', 'invalid'))
);

CREATE INDEX ix_rag_evaluation_runs_01 ON rag_evaluation_runs (index_id, created_at DESC);

CREATE TABLE emergency_protocol_versions (
    id uuid PRIMARY KEY,
    kind text NOT NULL DEFAULT 'emergency',
    scenario_code text NOT NULL,
    schema_version integer NOT NULL DEFAULT 1,
    required_facts jsonb NOT NULL DEFAULT '{}'::jsonb,
    max_questions smallint NOT NULL DEFAULT 2,
    CHECK (kind='emergency'),
    FOREIGN KEY (id, kind) REFERENCES content_versions (id, kind) ON DELETE RESTRICT,
    CHECK (schema_version > 0 AND max_questions >= 0)
);

CREATE TABLE emergency_steps (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    protocol_id uuid NOT NULL REFERENCES emergency_protocol_versions(id) ON DELETE RESTRICT,
    step_code text NOT NULL,
    approved_text text NOT NULL,
    action_ids text[] NOT NULL DEFAULT '{}',
    is_entry boolean NOT NULL DEFAULT false,
    is_terminal boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (protocol_id, step_code),
    UNIQUE (id, protocol_id),
    CHECK (action_ids <@ ARRAY['DIAL_119','DIAL_112','REQUEST_ADULT_HELP','SHOW_AED','SHOW_SHELTER','NEXT','STOP']::text[])
);

CREATE UNIQUE INDEX ix_emergency_steps_01 ON emergency_steps (protocol_id) WHERE is_entry;

CREATE TABLE emergency_questions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    protocol_id uuid NOT NULL REFERENCES emergency_protocol_versions(id) ON DELETE RESTRICT,
    step_id uuid NOT NULL,
    fact_code text NOT NULL,
    approved_text text NOT NULL,
    priority integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (step_id, protocol_id) REFERENCES emergency_steps (id, protocol_id) ON DELETE RESTRICT,
    UNIQUE (id, protocol_id, step_id),
    UNIQUE (protocol_id, step_id, fact_code)
);

CREATE TABLE emergency_question_options (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    question_id uuid NOT NULL REFERENCES emergency_questions(id) ON DELETE RESTRICT,
    answer_code text NOT NULL,
    approved_label text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (question_id, answer_code),
    UNIQUE (id, question_id)
);

CREATE TABLE emergency_branches (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    protocol_id uuid NOT NULL REFERENCES emergency_protocol_versions(id) ON DELETE RESTRICT,
    from_step_id uuid NOT NULL,
    question_id uuid NOT NULL,
    option_id uuid NOT NULL,
    to_step_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (question_id, protocol_id, from_step_id) REFERENCES emergency_questions (id, protocol_id, step_id) ON DELETE RESTRICT,
    FOREIGN KEY (option_id, question_id) REFERENCES emergency_question_options (id, question_id) ON DELETE RESTRICT,
    FOREIGN KEY (to_step_id, protocol_id) REFERENCES emergency_steps (id, protocol_id) ON DELETE RESTRICT,
    UNIQUE (question_id, option_id)
);

CREATE INDEX ix_emergency_branches_01 ON emergency_branches (protocol_id, from_step_id);

CREATE TABLE emergency_prohibitions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    protocol_id uuid NOT NULL REFERENCES emergency_protocol_versions(id) ON DELETE RESTRICT,
    step_id uuid NOT NULL,
    approved_text text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (step_id, protocol_id) REFERENCES emergency_steps (id, protocol_id) ON DELETE RESTRICT
);

CREATE INDEX ix_emergency_prohibitions_01 ON emergency_prohibitions (protocol_id, step_id);

CREATE TABLE offline_bundles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    bundle_no bigint NOT NULL UNIQUE,
    schema_version integer NOT NULL,
    min_app_version integer NOT NULL,
    object_uri text NOT NULL,
    content_hash bytea NOT NULL,
    signing_key_id text NOT NULL,
    signature bytea NOT NULL,
    issued_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (bundle_no > 0 AND schema_version > 0 AND min_app_version > 0),
    CHECK (octet_length(content_hash)=32 AND expires_at > issued_at)
);

CREATE INDEX ix_offline_bundles_01 ON offline_bundles (expires_at);

CREATE TABLE offline_bundle_members (
    bundle_id uuid NOT NULL REFERENCES offline_bundles(id) ON DELETE RESTRICT,
    protocol_id uuid NOT NULL REFERENCES emergency_protocol_versions(id) ON DELETE RESTRICT,
    PRIMARY KEY (bundle_id, protocol_id)
);

CREATE INDEX ix_offline_bundle_members_01 ON offline_bundle_members (protocol_id);

CREATE TABLE simulation_scenarios (
    id uuid PRIMARY KEY,
    kind text NOT NULL DEFAULT 'simulation',
    mode text NOT NULL,
    difficulty text NOT NULL,
    CHECK (kind='simulation'),
    FOREIGN KEY (id, kind) REFERENCES content_versions (id, kind) ON DELETE RESTRICT,
    CHECK (mode IN ('choice', 'dialogue', 'mixed'))
);

CREATE TABLE simulation_steps (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scenario_version_id uuid NOT NULL REFERENCES simulation_scenarios(id) ON DELETE RESTRICT,
    ordinal integer NOT NULL,
    prompt text NOT NULL,
    is_entry boolean NOT NULL DEFAULT false,
    is_terminal boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, scenario_version_id),
    UNIQUE (scenario_version_id, ordinal),
    CHECK (ordinal > 0)
);

CREATE UNIQUE INDEX ix_simulation_steps_01 ON simulation_steps (scenario_version_id) WHERE is_entry;

CREATE TABLE simulation_choices (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scenario_version_id uuid NOT NULL REFERENCES simulation_scenarios(id) ON DELETE RESTRICT,
    step_id uuid NOT NULL,
    label text NOT NULL,
    feedback text NOT NULL,
    points integer NOT NULL DEFAULT 0,
    next_step_id uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (step_id, scenario_version_id) REFERENCES simulation_steps (id, scenario_version_id) ON DELETE RESTRICT,
    FOREIGN KEY (next_step_id, scenario_version_id) REFERENCES simulation_steps (id, scenario_version_id) ON DELETE RESTRICT,
    UNIQUE (id, step_id, scenario_version_id),
    CHECK (points >= 0)
);

CREATE INDEX ix_simulation_choices_01 ON simulation_choices (step_id);

CREATE TABLE simulation_sessions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    scenario_version_id uuid NOT NULL REFERENCES simulation_scenarios(id) ON DELETE RESTRICT,
    current_step_id uuid,
    revision integer NOT NULL DEFAULT 0,
    status text NOT NULL DEFAULT 'started',
    updated_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, scenario_version_id),
    FOREIGN KEY (current_step_id, scenario_version_id) REFERENCES simulation_steps (id, scenario_version_id) ON DELETE RESTRICT,
    CHECK (revision >= 0),
    CHECK (status IN ('started', 'completed', 'abandoned'))
);

CREATE INDEX ix_simulation_sessions_01 ON simulation_sessions (user_id, updated_at DESC);

CREATE TABLE simulation_answers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL,
    scenario_version_id uuid NOT NULL,
    step_id uuid NOT NULL,
    choice_id uuid NOT NULL,
    revision integer NOT NULL,
    awarded_points integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (session_id, scenario_version_id) REFERENCES simulation_sessions (id, scenario_version_id) ON DELETE CASCADE,
    FOREIGN KEY (choice_id, step_id, scenario_version_id) REFERENCES simulation_choices (id, step_id, scenario_version_id) ON DELETE RESTRICT,
    UNIQUE (session_id, revision),
    CHECK (revision >= 0 AND awarded_points >= 0)
);

CREATE TABLE simulation_results (
    session_id uuid PRIMARY KEY REFERENCES simulation_sessions(id) ON DELETE CASCADE,
    score integer NOT NULL,
    max_score integer NOT NULL,
    completed_at timestamptz NOT NULL DEFAULT now(),
    CHECK (max_score >= 0 AND score BETWEEN 0 AND max_score)
);

CREATE TABLE ai_conversations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title text,
    mode text NOT NULL DEFAULT 'education',
    expires_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (mode IN ('education', 'live')),
    UNIQUE (id, user_id),
    CHECK (expires_at > created_at)
);

CREATE INDEX ix_ai_conversations_01 ON ai_conversations (user_id, updated_at DESC);

CREATE INDEX ix_ai_conversations_02 ON ai_conversations (expires_at);

CREATE TABLE ai_messages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id uuid NOT NULL REFERENCES ai_conversations(id) ON DELETE CASCADE,
    role text NOT NULL,
    body text NOT NULL,
    ordinal integer NOT NULL,
    model_version text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (role IN ('user', 'assistant')),
    UNIQUE (conversation_id, ordinal),
    CHECK (ordinal >= 0)
);

CREATE TABLE ai_citations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    message_id uuid NOT NULL REFERENCES ai_messages(id) ON DELETE CASCADE,
    chunk_id uuid NOT NULL REFERENCES rag_chunks(id) ON DELETE RESTRICT,
    source_id uuid NOT NULL REFERENCES content_sources(id) ON DELETE RESTRICT,
    locator text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (message_id, chunk_id, source_id, locator)
);

CREATE TABLE ai_tool_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id uuid REFERENCES ai_conversations(id) ON DELETE CASCADE,
    request_id uuid NOT NULL,
    tool_name text NOT NULL,
    status text NOT NULL,
    duration_ms integer NOT NULL,
    error_code text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (duration_ms >= 0),
    CHECK (status IN ('ok', 'failed', 'denied', 'timeout'))
);

CREATE INDEX ix_ai_tool_logs_01 ON ai_tool_logs (request_id);

CREATE INDEX ix_ai_tool_logs_02 ON ai_tool_logs (created_at);

CREATE TABLE ai_checkpoints (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id uuid NOT NULL REFERENCES ai_conversations(id) ON DELETE CASCADE,
    revision integer NOT NULL,
    state jsonb NOT NULL DEFAULT '{}'::jsonb,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (conversation_id, revision),
    CHECK (revision >= 0 AND expires_at > created_at)
);

CREATE INDEX ix_ai_checkpoints_01 ON ai_checkpoints (expires_at);

CREATE TABLE regions (
    code text PRIMARY KEY,
    name text NOT NULL,
    parent_code text REFERENCES regions(code),
    active boolean NOT NULL DEFAULT true,
    CHECK (parent_code IS NULL OR parent_code <> code)
);

CREATE TABLE aed_locations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    provider text NOT NULL,
    external_id text NOT NULL,
    source_id uuid NOT NULL REFERENCES content_sources(id) ON DELETE RESTRICT,
    observed_at timestamptz,
    fetched_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    name text NOT NULL,
    address text,
    region_code text REFERENCES regions(code),
    latitude double precision NOT NULL,
    longitude double precision NOT NULL,
    availability text NOT NULL DEFAULT 'unknown',
    opening_hours jsonb,
    manager_name text,
    access_note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, external_id),
    CHECK (latitude BETWEEN -90 AND 90),
    CHECK (longitude BETWEEN -180 AND 180),
    CHECK (availability IN ('available', 'unavailable', 'unknown')),
    CHECK (expires_at > fetched_at)
);

CREATE INDEX ix_aed_locations_01 ON aed_locations (region_code);

CREATE INDEX ix_aed_locations_02 ON aed_locations (latitude, longitude);

CREATE TABLE shelter_locations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    provider text NOT NULL,
    external_id text NOT NULL,
    source_id uuid NOT NULL REFERENCES content_sources(id) ON DELETE RESTRICT,
    observed_at timestamptz,
    fetched_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    name text NOT NULL,
    address text,
    region_code text REFERENCES regions(code),
    latitude double precision NOT NULL,
    longitude double precision NOT NULL,
    availability text NOT NULL DEFAULT 'unknown',
    shelter_type text NOT NULL,
    disaster_types text[] NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, external_id),
    CHECK (latitude BETWEEN -90 AND 90),
    CHECK (longitude BETWEEN -180 AND 180),
    CHECK (availability IN ('available', 'unavailable', 'unknown')),
    CHECK (expires_at > fetched_at)
);

CREATE INDEX ix_shelter_locations_01 ON shelter_locations (region_code);

CREATE INDEX ix_shelter_locations_02 ON shelter_locations (latitude, longitude);

CREATE TABLE disaster_alerts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    provider text NOT NULL,
    external_id text NOT NULL,
    source_id uuid NOT NULL REFERENCES content_sources(id) ON DELETE RESTRICT,
    observed_at timestamptz,
    fetched_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    region_code text REFERENCES regions(code),
    disaster_type text NOT NULL,
    body text NOT NULL,
    issued_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, external_id),
    CHECK (expires_at > fetched_at)
);

CREATE INDEX ix_disaster_alerts_01 ON disaster_alerts (region_code, issued_at DESC);

CREATE TABLE air_quality_stations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    provider text NOT NULL,
    external_id text NOT NULL,
    source_id uuid NOT NULL REFERENCES content_sources(id) ON DELETE RESTRICT,
    observed_at timestamptz,
    fetched_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    name text NOT NULL,
    region_code text REFERENCES regions(code),
    latitude double precision NOT NULL,
    longitude double precision NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, external_id),
    CHECK (latitude BETWEEN -90 AND 90),
    CHECK (longitude BETWEEN -180 AND 180),
    CHECK (expires_at > fetched_at)
);

CREATE INDEX ix_air_quality_stations_01 ON air_quality_stations (region_code);

CREATE TABLE air_quality_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    station_id uuid NOT NULL REFERENCES air_quality_stations(id) ON DELETE RESTRICT,
    measured_at timestamptz NOT NULL,
    fetched_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    pm10 numeric(8,2),
    pm25 numeric(8,2),
    pm10_grade smallint,
    pm25_grade smallint,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (station_id, measured_at),
    CHECK (pm10 >= 0 AND pm25 >= 0),
    CHECK (pm10_grade BETWEEN 1 AND 4 AND pm25_grade BETWEEN 1 AND 4),
    CHECK (expires_at > fetched_at)
);

CREATE INDEX ix_air_quality_records_01 ON air_quality_records (station_id, measured_at DESC);

CREATE TABLE air_quality_alerts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    provider text NOT NULL,
    external_id text NOT NULL,
    source_id uuid NOT NULL REFERENCES content_sources(id) ON DELETE RESTRICT,
    observed_at timestamptz,
    fetched_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    region_code text NOT NULL REFERENCES regions(code),
    pollutant text NOT NULL,
    alert_level text NOT NULL,
    issued_at timestamptz NOT NULL,
    ended_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, external_id),
    CHECK (pollutant IN ('PM10', 'PM25')),
    CHECK (alert_level IN ('advisory', 'warning')),
    CHECK (ended_at IS NULL OR ended_at >= issued_at),
    CHECK (expires_at > fetched_at)
);

CREATE INDEX ix_air_quality_alerts_01 ON air_quality_alerts (region_code, issued_at DESC);

CREATE TABLE infection_news (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    provider text NOT NULL,
    external_id text NOT NULL,
    source_id uuid NOT NULL REFERENCES content_sources(id) ON DELETE RESTRICT,
    observed_at timestamptz,
    fetched_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    title text NOT NULL,
    canonical_url text NOT NULL UNIQUE,
    summary text,
    published_at timestamptz,
    is_official boolean NOT NULL DEFAULT false,
    body_hash bytea,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, external_id),
    CHECK (expires_at > fetched_at)
);

CREATE INDEX ix_infection_news_01 ON infection_news (published_at DESC);

CREATE TABLE api_cache (
    cache_key text PRIMARY KEY,
    provider text NOT NULL,
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    fetched_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    CHECK (expires_at > fetched_at)
);

CREATE INDEX ix_api_cache_01 ON api_cache (expires_at);

CREATE TABLE card_news (
    id uuid PRIMARY KEY,
    kind text NOT NULL DEFAULT 'card_news',
    publish_date date NOT NULL,
    slot smallint NOT NULL,
    body text NOT NULL,
    generation_model text,
    CHECK (kind='card_news'),
    FOREIGN KEY (id, kind) REFERENCES content_versions (id, kind) ON DELETE RESTRICT,
    CHECK (slot BETWEEN 1 AND 3)
);

CREATE INDEX ix_card_news_01 ON card_news (publish_date, slot);

CREATE TABLE daily_card_slots (
    publish_date date NOT NULL,
    slot smallint NOT NULL,
    content_id uuid NOT NULL REFERENCES contents(id) ON DELETE RESTRICT,
    PRIMARY KEY (publish_date, slot),
    UNIQUE (content_id),
    CHECK (slot BETWEEN 1 AND 3)
);

CREATE TABLE idempotency_keys (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    operation text NOT NULL,
    key_digest bytea NOT NULL,
    request_digest bytea NOT NULL,
    resource_id uuid,
    status text NOT NULL,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, operation, key_digest),
    CHECK (status IN ('pending', 'completed', 'failed')),
    CHECK (expires_at > created_at)
);

CREATE INDEX ix_idempotency_keys_01 ON idempotency_keys (expires_at);

CREATE TABLE jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid REFERENCES users(id) ON DELETE CASCADE,
    kind text NOT NULL,
    request_id uuid NOT NULL,
    resource_id uuid,
    status text NOT NULL DEFAULT 'queued',
    deadline timestamptz NOT NULL,
    result_ref uuid,
    error_code text,
    finished_at timestamptz,
    updated_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled', 'expired')),
    CHECK (deadline > created_at)
);

CREATE INDEX ix_jobs_01 ON jobs (user_id, created_at DESC);

CREATE INDEX ix_jobs_02 ON jobs (status, deadline);

CREATE TABLE outbox_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id uuid NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    event_type text NOT NULL,
    dedupe_key text NOT NULL UNIQUE,
    available_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz,
    attempts integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (attempts >= 0)
);

CREATE INDEX ix_outbox_events_01 ON outbox_events (available_at) WHERE published_at IS NULL;

CREATE TABLE scheduled_jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_name text NOT NULL,
    scheduled_for timestamptz NOT NULL,
    status text NOT NULL,
    finished_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (job_name, scheduled_for),
    CHECK (status IN ('running', 'succeeded', 'failed'))
);

CREATE INDEX ix_scheduled_jobs_01 ON scheduled_jobs (created_at);

CREATE TABLE integration_status (
    provider text PRIMARY KEY,
    status text NOT NULL,
    last_success_at timestamptz,
    last_attempt_at timestamptz,
    error_code text,
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN ('unknown', 'ok', 'degraded', 'unavailable'))
);

CREATE TABLE system_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id uuid,
    severity text NOT NULL,
    event_code text NOT NULL,
    duration_ms integer,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (severity IN ('info', 'warning', 'error')),
    CHECK (duration_ms IS NULL OR duration_ms >= 0)
);

CREATE INDEX ix_system_events_01 ON system_events (created_at);

CREATE INDEX ix_system_events_02 ON system_events (request_id);

CREATE TABLE audit_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id uuid REFERENCES users(id) ON DELETE SET NULL,
    action text NOT NULL,
    target_type text NOT NULL,
    target_id uuid,
    outcome text NOT NULL,
    request_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (outcome IN ('success', 'denied', 'failure'))
);

CREATE INDEX ix_audit_logs_01 ON audit_logs (created_at);

CREATE INDEX ix_audit_logs_02 ON audit_logs (actor_id, created_at DESC);

CREATE TABLE app_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    version_code integer NOT NULL UNIQUE,
    version_name text NOT NULL,
    min_supported_code integer NOT NULL,
    download_url text NOT NULL,
    sha256 bytea NOT NULL,
    status text NOT NULL DEFAULT 'draft',
    released_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (version_code >= min_supported_code AND min_supported_code > 0),
    CHECK (octet_length(sha256)=32),
    CHECK (status IN ('draft', 'released', 'withdrawn'))
);

CREATE TABLE notification_tokens (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_ciphertext bytea NOT NULL,
    token_digest bytea NOT NULL UNIQUE,
    revoked_at timestamptz,
    last_seen_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ix_notification_tokens_01 ON notification_tokens (user_id);

CREATE TABLE notification_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    token_id uuid NOT NULL REFERENCES notification_tokens(id) ON DELETE CASCADE,
    event_code text NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN ('sent', 'failed', 'skipped'))
);

CREATE INDEX ix_notification_history_01 ON notification_history (created_at);

CREATE TABLE deletion_requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid REFERENCES users(id) ON DELETE SET NULL,
    subject_digest bytea NOT NULL,
    status text NOT NULL,
    completed_at timestamptz,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    CHECK (expires_at > created_at)
);

CREATE INDEX ix_deletion_requests_01 ON deletion_requests (status, created_at);

CREATE INDEX ix_deletion_requests_02 ON deletion_requests (expires_at);

CREATE INDEX ix_fk_user_roles_286 ON user_roles (granted_by);

CREATE INDEX ix_fk_admin_invites_287 ON admin_invites (role_code);

CREATE INDEX ix_fk_admin_invites_288 ON admin_invites (created_by);

CREATE INDEX ix_fk_admin_invites_289 ON admin_invites (used_by);

CREATE INDEX ix_fk_refresh_tokens_290 ON refresh_tokens (parent_id, user_id, family_id);

CREATE INDEX ix_fk_user_consents_291 ON user_consents (policy_version_id);

CREATE INDEX ix_fk_education_categories_292 ON education_categories (parent_id, grade_code);

CREATE INDEX ix_fk_user_settings_293 ON user_settings (grade_code);

CREATE INDEX ix_fk_contents_294 ON contents (created_by);

CREATE INDEX ix_fk_content_versions_295 ON content_versions (created_by);

CREATE INDEX ix_fk_content_versions_296 ON content_versions (content_id, kind);

CREATE INDEX ix_fk_content_category_mappings_297 ON content_category_mappings (version_id, grade_code);

CREATE INDEX ix_fk_content_category_mappings_298 ON content_category_mappings (category_id, grade_code);

CREATE INDEX ix_fk_content_reviews_299 ON content_reviews (reviewer_id);

CREATE INDEX ix_fk_content_publications_300 ON content_publications (published_by);

CREATE INDEX ix_fk_content_publications_301 ON content_publications (version_id, content_id);

CREATE INDEX ix_fk_content_publications_302 ON content_publications (review_id, version_id, review_decision);

CREATE INDEX ix_fk_content_reports_303 ON content_reports (version_id);

CREATE INDEX ix_fk_education_videos_304 ON education_videos (id, kind);

CREATE INDEX ix_fk_video_validation_logs_305 ON video_validation_logs (validator_id);

CREATE INDEX ix_fk_learning_progress_306 ON learning_progress (video_version_id);

CREATE INDEX ix_fk_learning_history_307 ON learning_history (video_version_id);

CREATE INDEX ix_fk_quizzes_308 ON quizzes (video_version_id);

CREATE INDEX ix_fk_quizzes_309 ON quizzes (id, kind);

CREATE INDEX ix_fk_quiz_results_310 ON quiz_results (quiz_version_id);

CREATE INDEX ix_fk_quiz_answers_311 ON quiz_answers (result_id, quiz_version_id);

CREATE INDEX ix_fk_quiz_answers_312 ON quiz_answers (question_id, quiz_version_id);

CREATE INDEX ix_fk_quiz_answers_313 ON quiz_answers (choice_id, question_id);

CREATE INDEX ix_fk_rag_documents_314 ON rag_documents (id, kind);

CREATE INDEX ix_fk_rag_embeddings_315 ON rag_embeddings (model_id, dimension);

CREATE INDEX ix_fk_rag_index_versions_316 ON rag_index_versions (model_id);

CREATE INDEX ix_fk_rag_index_versions_317 ON rag_index_versions (approved_by);

CREATE INDEX ix_fk_rag_index_members_318 ON rag_index_members (index_id, model_id);

CREATE INDEX ix_fk_rag_index_members_319 ON rag_index_members (embedding_id, chunk_id, model_id);

CREATE INDEX ix_fk_emergency_protocol_versions_320 ON emergency_protocol_versions (id, kind);

CREATE INDEX ix_fk_emergency_questions_321 ON emergency_questions (step_id, protocol_id);

CREATE INDEX ix_fk_emergency_branches_322 ON emergency_branches (question_id, protocol_id, from_step_id);

CREATE INDEX ix_fk_emergency_branches_323 ON emergency_branches (option_id, question_id);

CREATE INDEX ix_fk_emergency_branches_324 ON emergency_branches (to_step_id, protocol_id);

CREATE INDEX ix_fk_emergency_prohibitions_325 ON emergency_prohibitions (step_id, protocol_id);

CREATE INDEX ix_fk_simulation_scenarios_326 ON simulation_scenarios (id, kind);

CREATE INDEX ix_fk_simulation_choices_327 ON simulation_choices (scenario_version_id);

CREATE INDEX ix_fk_simulation_choices_328 ON simulation_choices (step_id, scenario_version_id);

CREATE INDEX ix_fk_simulation_choices_329 ON simulation_choices (next_step_id, scenario_version_id);

CREATE INDEX ix_fk_simulation_sessions_330 ON simulation_sessions (scenario_version_id);

CREATE INDEX ix_fk_simulation_sessions_331 ON simulation_sessions (current_step_id, scenario_version_id);

CREATE INDEX ix_fk_simulation_answers_332 ON simulation_answers (session_id, scenario_version_id);

CREATE INDEX ix_fk_simulation_answers_333 ON simulation_answers (choice_id, step_id, scenario_version_id);

CREATE INDEX ix_fk_ai_citations_334 ON ai_citations (chunk_id);

CREATE INDEX ix_fk_ai_citations_335 ON ai_citations (source_id);

CREATE INDEX ix_fk_ai_tool_logs_336 ON ai_tool_logs (conversation_id);

CREATE INDEX ix_fk_regions_337 ON regions (parent_code);

CREATE INDEX ix_fk_aed_locations_338 ON aed_locations (source_id);

CREATE INDEX ix_fk_shelter_locations_339 ON shelter_locations (source_id);

CREATE INDEX ix_fk_disaster_alerts_340 ON disaster_alerts (source_id);

CREATE INDEX ix_fk_air_quality_stations_341 ON air_quality_stations (source_id);

CREATE INDEX ix_fk_air_quality_alerts_342 ON air_quality_alerts (source_id);

CREATE INDEX ix_fk_infection_news_343 ON infection_news (source_id);

CREATE INDEX ix_fk_card_news_344 ON card_news (id, kind);

CREATE INDEX ix_fk_outbox_events_345 ON outbox_events (job_id);

CREATE INDEX ix_fk_notification_history_346 ON notification_history (token_id);

CREATE INDEX ix_fk_deletion_requests_347 ON deletion_requests (user_id);

CREATE VIEW published_content AS
SELECT v.id AS version_id, v.content_id, v.kind, v.title, p.id AS publication_id, p.published_at, p.expires_at
FROM content_publications p JOIN content_versions v ON v.id=p.version_id
JOIN content_reviews r ON r.id=p.review_id
JOIN contents c ON c.id=v.content_id
WHERE p.revoked_at IS NULL AND p.published_at <= now()
  AND (p.expires_at IS NULL OR p.expires_at > now()) AND c.archived_at IS NULL
  AND v.sealed_at IS NOT NULL AND r.reviewed_hash=v.body_hash
  AND EXISTS (SELECT 1 FROM content_version_sources s JOIN content_sources cs ON cs.id=s.source_id WHERE s.version_id=v.id AND cs.source_status='verified')
  AND NOT EXISTS (SELECT 1 FROM content_version_sources s JOIN content_sources cs ON cs.id=s.source_id WHERE s.version_id=v.id AND cs.source_status<>'verified');

CREATE VIEW public_rag_candidates AS
SELECT m.index_id, m.chunk_id, m.embedding_id, e.embedding, c.body, c.locator, c.search_terms, c.document_version_id
FROM rag_index_members m JOIN rag_index_versions i ON i.id=m.index_id
JOIN rag_embeddings e ON e.id=m.embedding_id JOIN rag_chunks c ON c.id=m.chunk_id
JOIN published_content p ON p.version_id=c.document_version_id AND p.kind='rag_document'
WHERE i.status='active';

CREATE VIEW public_emergency_protocols AS
SELECT e.* FROM emergency_protocol_versions e JOIN published_content p ON p.version_id=e.id AND p.kind='emergency';

INSERT INTO roles(code,description) VALUES ('USER','일반'),('CONTENT_EDITOR','편집'),('CONTENT_REVIEWER','검수'),('ADMIN','운영'),('SUPER_ADMIN','권한 관리') ON CONFLICT DO NOTHING;

INSERT INTO education_grades(code,label,sort_order) VALUES ('E12','초등 1~2',1),('E34','초등 3~4',2),('E56','초등 5~6',3),('M','중등',4),('H','고등',5) ON CONFLICT DO NOTHING;

SET LOCAL search_path = public;

UPDATE public.alembic_version SET version_num='0002_business_schema' WHERE public.alembic_version.version_num = '0001_dev_vector';

-- Running upgrade 0002_business_schema -> 0003_auth_runtime

CREATE TABLE skylibrary.auth_challenges (
      id uuid PRIMARY KEY, kind text NOT NULL, user_id uuid REFERENCES skylibrary.users(id) ON DELETE CASCADE,
      email_challenge_id uuid REFERENCES skylibrary.email_verifications(id) ON DELETE CASCADE,
      digest bytea UNIQUE, encrypted_payload bytea, auth_version integer, attempts integer NOT NULL,
      expires_at timestamptz NOT NULL, used_at timestamptz,
      CHECK (kind IN ('email_binding','email_grant','mfa_login','mfa_setup','reauth:delete_account','reauth:export_data','reauth:mfa_setup','reauth:change_roles','reauth:create_invite')),
      CHECK (attempts BETWEEN 0 AND 5));

CREATE INDEX ix_auth_challenges_expiry ON skylibrary.auth_challenges(expires_at);

CREATE TABLE skylibrary.auth_rate_limits (key_digest bytea NOT NULL, bucket integer NOT NULL, count integer NOT NULL CHECK (count > 0), expires_at timestamptz NOT NULL, PRIMARY KEY(key_digest,bucket));

CREATE INDEX ix_auth_rate_limits_expiry ON skylibrary.auth_rate_limits(expires_at);

CREATE TABLE skylibrary.auth_mfa_counters (credential_id uuid PRIMARY KEY REFERENCES skylibrary.admin_mfa_credentials(id) ON DELETE CASCADE, last_counter integer NOT NULL CHECK(last_counter >= 0));

CREATE TABLE skylibrary.auth_sessions (family_id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES skylibrary.users(id) ON DELETE CASCADE, auth_version integer NOT NULL, mfa_verified boolean NOT NULL, expires_at timestamptz NOT NULL);

CREATE INDEX ix_auth_sessions_user ON skylibrary.auth_sessions(user_id);

CREATE INDEX ix_auth_sessions_expiry ON skylibrary.auth_sessions(expires_at);

UPDATE public.alembic_version SET version_num='0003_auth_runtime' WHERE public.alembic_version.version_num = '0002_business_schema';

-- Running upgrade 0003_auth_runtime -> 0004_learning_runtime

CREATE TABLE skylibrary.learning_write_receipts (
      key_id uuid PRIMARY KEY REFERENCES skylibrary.idempotency_keys(id) ON DELETE CASCADE,
      version_id uuid NOT NULL REFERENCES skylibrary.content_versions(id) ON DELETE RESTRICT,
      ciphertext bytea NOT NULL);

CREATE TABLE skylibrary.learning_watch_segments (
      user_id uuid NOT NULL, video_version_id uuid NOT NULL, start_second integer NOT NULL,
      end_second integer NOT NULL, PRIMARY KEY(user_id,video_version_id,start_second),
      FOREIGN KEY(user_id,video_version_id) REFERENCES skylibrary.learning_progress(user_id,video_version_id) ON DELETE CASCADE,
      CHECK(start_second >= 0 AND end_second > start_second AND end_second <= 86400));

UPDATE public.alembic_version SET version_num='0004_learning_runtime' WHERE public.alembic_version.version_num = '0003_auth_runtime';

-- Running upgrade 0004_learning_runtime -> 0005_admin_runtime

CREATE TABLE skylibrary.admin_job_requests (job_id uuid PRIMARY KEY REFERENCES skylibrary.jobs(id) ON DELETE CASCADE, payload jsonb NOT NULL);

CREATE TABLE skylibrary.admin_source_evidence (source_id uuid PRIMARY KEY REFERENCES skylibrary.content_sources(id) ON DELETE RESTRICT, verified_by uuid REFERENCES skylibrary.users(id) ON DELETE SET NULL, original_sha256 bytea NOT NULL CHECK(octet_length(original_sha256)=32), original_path text NOT NULL, permission_ref text NOT NULL, review_ref text NOT NULL, expires_at timestamptz NOT NULL);

CREATE OR REPLACE VIEW skylibrary.published_content AS
    SELECT v.id AS version_id, v.content_id, v.kind, v.title, p.id AS publication_id, p.published_at, p.expires_at
    FROM skylibrary.content_publications p JOIN skylibrary.content_versions v ON v.id=p.version_id
    JOIN skylibrary.content_reviews r ON r.id=p.review_id JOIN skylibrary.contents c ON c.id=v.content_id
    WHERE p.revoked_at IS NULL AND p.published_at<=now() AND p.expires_at>now()
      AND c.archived_at IS NULL AND v.sealed_at IS NOT NULL AND r.reviewed_hash=v.body_hash AND r.decision='approved'
      AND v.created_by IS NOT NULL AND c.created_by IS NOT NULL AND r.reviewer_id IS NOT NULL AND p.published_by IS NOT NULL
      AND r.reviewer_id<>v.created_by AND r.reviewer_id<>c.created_by AND p.published_by<>v.created_by AND p.published_by<>c.created_by AND p.published_by<>r.reviewer_id
      AND NOT EXISTS (SELECT 1 FROM skylibrary.content_reviews nr WHERE nr.version_id=v.id AND (nr.created_at,nr.id)>(r.created_at,r.id))
      AND EXISTS (SELECT 1 FROM skylibrary.content_version_sources s WHERE s.version_id=v.id)
      AND NOT EXISTS (SELECT 1 FROM skylibrary.content_version_sources s JOIN skylibrary.content_sources cs ON cs.id=s.source_id
       LEFT JOIN skylibrary.admin_source_evidence e ON e.source_id=cs.id WHERE s.version_id=v.id AND (cs.source_status<>'verified' OR cs.fetched_at IS NULL OR e.source_id IS NULL OR e.verified_by IS NULL OR e.expires_at<=now() OR e.expires_at<p.expires_at));

UPDATE public.alembic_version SET version_num='0005_admin_runtime' WHERE public.alembic_version.version_num = '0004_learning_runtime';

-- Running upgrade 0005_admin_runtime -> 0006_privacy_runtime

CREATE TABLE skylibrary.privacy_export_artifacts (job_id uuid PRIMARY KEY REFERENCES skylibrary.jobs(id) ON DELETE CASCADE, family_id uuid NOT NULL, auth_version integer NOT NULL, ciphertext bytea, expires_at timestamptz NOT NULL, consumed_at timestamptz, CHECK ((consumed_at IS NULL) = (ciphertext IS NOT NULL)));

CREATE INDEX ix_privacy_export_expiry ON skylibrary.privacy_export_artifacts(expires_at);

UPDATE public.alembic_version SET version_num='0006_privacy_runtime' WHERE public.alembic_version.version_num = '0005_admin_runtime';

COMMIT;

