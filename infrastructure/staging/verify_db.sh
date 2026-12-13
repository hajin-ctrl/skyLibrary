#!/usr/bin/env bash
# Real PostgreSQL privilege probe; use only isolated staging, does not mutate business rows.
set -euo pipefail
DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
"$DIR/stage.sh" exec -T postgres sh -ec 'PGPASSWORD="$POSTGRES_PASSWORD" psql -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -X -v ON_ERROR_STOP=1' <<'SQL'
DO $$ BEGIN
IF (SELECT version_num FROM public.alembic_version) <> '0006_privacy_runtime' THEN RAISE EXCEPTION 'revision'; END IF;
IF (SELECT count(*) FROM information_schema.tables WHERE table_schema='skylibrary' AND table_type='BASE TABLE') <> 88 THEN RAISE EXCEPTION 'table count'; END IF;
IF (SELECT '[1,0]'::vector <=> '[1,0]'::vector) <> 0 THEN RAISE EXCEPTION 'vector'; END IF;
IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname IN ('sky_owner','sky_api','sky_ai','sky_content','sky_live','sky_scheduler') AND (rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls OR rolreplication)) THEN RAISE EXCEPTION 'excess role'; END IF;
IF has_schema_privilege('sky_api','skylibrary','CREATE') OR has_table_privilege('sky_live','skylibrary.users','SELECT') OR has_table_privilege('sky_ai','skylibrary.refresh_tokens','SELECT') OR has_table_privilege('sky_api','skylibrary.audit_logs','DELETE') OR has_table_privilege('sky_api','skylibrary.app_versions','UPDATE') OR has_table_privilege('sky_content','skylibrary.content_publications','UPDATE') THEN RAISE EXCEPTION 'excess privilege'; END IF;
IF NOT has_table_privilege('sky_api','skylibrary.app_versions','INSERT') OR NOT has_table_privilege('sky_api','public.alembic_version','SELECT') OR NOT has_table_privilege('sky_live','skylibrary.api_cache','INSERT') OR NOT has_table_privilege('sky_content','skylibrary.jobs','UPDATE') THEN RAISE EXCEPTION 'missing privilege'; END IF;
END $$;
SQL
echo 'Database revision, table count, vector and selected role privileges verified.'
