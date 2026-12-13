"""Install frozen TASK-03 business schema, views and safe reference seeds."""
import json
from pathlib import Path
from alembic import op
revision = '0002_business_schema'
down_revision = '0001_dev_vector'
branch_labels = None
depends_on = None

def upgrade():
    statements = json.loads((Path(__file__).resolve().parents[1] / 'sql' / '0002_business_schema.json').read_text(encoding='utf-8'))
    for statement in statements:
        op.execute(statement)
    # Keep Alembic's version table in public, even on the same transaction.
    op.execute('SET LOCAL search_path = public')

def downgrade():
    raise RuntimeError('Destructive downgrade disabled. Restore a verified backup or use a disposable DB.')
