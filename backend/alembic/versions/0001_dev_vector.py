"""Development prerequisite only, not the TASK-03 business schema."""
from alembic import op
revision = '0001_dev_vector'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')

def downgrade():
    # Extension may be shared by other schemas; do not drop automatically.
    raise RuntimeError('Non-destructive downgrade: vector extension retained. Use a disposable dev database.')
