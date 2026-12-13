"""Add atomic short-lived authentication state, preserving 79 business tables."""
from alembic import op
revision = '0003_auth_runtime'
down_revision = '0002_business_schema'
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""CREATE TABLE skylibrary.auth_challenges (
      id uuid PRIMARY KEY, kind text NOT NULL, user_id uuid REFERENCES skylibrary.users(id) ON DELETE CASCADE,
      email_challenge_id uuid REFERENCES skylibrary.email_verifications(id) ON DELETE CASCADE,
      digest bytea UNIQUE, encrypted_payload bytea, auth_version integer, attempts integer NOT NULL,
      expires_at timestamptz NOT NULL, used_at timestamptz,
      CHECK (kind IN ('email_binding','email_grant','mfa_login','mfa_setup','reauth:delete_account','reauth:export_data','reauth:mfa_setup','reauth:change_roles','reauth:create_invite')),
      CHECK (attempts BETWEEN 0 AND 5))""")
    op.execute('CREATE INDEX ix_auth_challenges_expiry ON skylibrary.auth_challenges(expires_at)')
    op.execute('CREATE TABLE skylibrary.auth_rate_limits (key_digest bytea NOT NULL, bucket integer NOT NULL, count integer NOT NULL CHECK (count > 0), expires_at timestamptz NOT NULL, PRIMARY KEY(key_digest,bucket))')
    op.execute('CREATE INDEX ix_auth_rate_limits_expiry ON skylibrary.auth_rate_limits(expires_at)')
    op.execute('CREATE TABLE skylibrary.auth_mfa_counters (credential_id uuid PRIMARY KEY REFERENCES skylibrary.admin_mfa_credentials(id) ON DELETE CASCADE, last_counter integer NOT NULL CHECK(last_counter >= 0))')
    op.execute('CREATE TABLE skylibrary.auth_sessions (family_id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES skylibrary.users(id) ON DELETE CASCADE, auth_version integer NOT NULL, mfa_verified boolean NOT NULL, expires_at timestamptz NOT NULL)')
    op.execute('CREATE INDEX ix_auth_sessions_user ON skylibrary.auth_sessions(user_id)')
    op.execute('CREATE INDEX ix_auth_sessions_expiry ON skylibrary.auth_sessions(expires_at)')

def downgrade():
    raise RuntimeError('Restore a verified backup; destructive auth downgrade disabled.')
