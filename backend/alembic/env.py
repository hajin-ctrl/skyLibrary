from alembic import context
from backend.app.core.config import get_settings
from backend.app.core.db import Base, engine

get_settings().assert_development()
from backend.app.models import TABLES  # register ORM metadata
from backend.app.models.auth_runtime import metadata as auth_metadata
from backend.app.models.learning_runtime import metadata as learning_metadata
from backend.app.models.admin_runtime import metadata as admin_metadata
from backend.app.models.privacy_runtime import metadata as privacy_metadata
target_metadata = [Base.metadata, auth_metadata, learning_metadata, admin_metadata, privacy_metadata]

def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name == "skylibrary"
    return True
if context.is_offline_mode():
    url = get_settings().database_url.get_secret_value()
    if not url.startswith('postgresql+psycopg://'):
        raise RuntimeError('Configure PostgreSQL DSN.')
    context.configure(url=url, target_metadata=target_metadata, version_table_schema="public", literal_binds=True, dialect_opts={'paramstyle':'named'})
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine().connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True, compare_server_default=True, include_schemas=True, include_name=include_name, version_table_schema="public")
        with context.begin_transaction():
            context.run_migrations()
