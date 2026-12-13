"""Private expiring export artifact. No production enablement."""
from alembic import op
revision='0006_privacy_runtime'
down_revision='0005_admin_runtime'
branch_labels=None
depends_on=None
def upgrade():
    op.execute('CREATE TABLE skylibrary.privacy_export_artifacts (job_id uuid PRIMARY KEY REFERENCES skylibrary.jobs(id) ON DELETE CASCADE, family_id uuid NOT NULL, auth_version integer NOT NULL, ciphertext bytea, expires_at timestamptz NOT NULL, consumed_at timestamptz, CHECK ((consumed_at IS NULL) = (ciphertext IS NOT NULL)))')
    op.execute('CREATE INDEX ix_privacy_export_expiry ON skylibrary.privacy_export_artifacts(expires_at)')
def downgrade():
    raise RuntimeError('Restore verified backup; destructive downgrade disabled.')
