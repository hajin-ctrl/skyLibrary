"""Track encrypted idempotency receipts and nonoverlapping watch coverage."""
from alembic import op
revision='0004_learning_runtime'
down_revision='0003_auth_runtime'
branch_labels=None
depends_on=None

def upgrade():
    op.execute('''CREATE TABLE skylibrary.learning_write_receipts (
      key_id uuid PRIMARY KEY REFERENCES skylibrary.idempotency_keys(id) ON DELETE CASCADE,
      version_id uuid NOT NULL REFERENCES skylibrary.content_versions(id) ON DELETE RESTRICT,
      ciphertext bytea NOT NULL)''')
    op.execute('''CREATE TABLE skylibrary.learning_watch_segments (
      user_id uuid NOT NULL, video_version_id uuid NOT NULL, start_second integer NOT NULL,
      end_second integer NOT NULL, PRIMARY KEY(user_id,video_version_id,start_second),
      FOREIGN KEY(user_id,video_version_id) REFERENCES skylibrary.learning_progress(user_id,video_version_id) ON DELETE CASCADE,
      CHECK(start_second >= 0 AND end_second > start_second AND end_second <= 86400))''')

def downgrade():
    raise RuntimeError('Restore verified backup; destructive downgrade disabled.')
