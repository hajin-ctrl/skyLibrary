-- Bootstrap only. No owner/bootstrap secret in application containers.
\set QUIET on
\getenv owner_password SKY_OWNER_PASSWORD
\getenv api_password SKY_API_PASSWORD
\getenv ai_password SKY_AI_PASSWORD
\getenv content_password SKY_CONTENT_PASSWORD
\getenv live_password SKY_LIVE_PASSWORD
\getenv scheduler_password SKY_SCHEDULER_PASSWORD
BEGIN;
SELECT 'CREATE ROLE ' || quote_ident(n) || ' LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS' FROM unnest(ARRAY['sky_owner','sky_api','sky_ai','sky_content','sky_live','sky_scheduler']) n WHERE NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=n) \gexec
ALTER ROLE sky_owner PASSWORD :'owner_password';
ALTER ROLE sky_api PASSWORD :'api_password';
ALTER ROLE sky_ai PASSWORD :'ai_password';
ALTER ROLE sky_content PASSWORD :'content_password';
ALTER ROLE sky_live PASSWORD :'live_password';
ALTER ROLE sky_scheduler PASSWORD :'scheduler_password';
REVOKE ALL ON DATABASE skylibrary_stage FROM PUBLIC;
GRANT CONNECT ON DATABASE skylibrary_stage TO sky_owner,sky_api,sky_ai,sky_content,sky_live,sky_scheduler;
GRANT CREATE ON DATABASE skylibrary_stage TO sky_owner;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE,CREATE ON SCHEMA public TO sky_owner;
GRANT USAGE ON SCHEMA public TO sky_api,sky_ai,sky_content,sky_live,sky_scheduler;
CREATE EXTENSION IF NOT EXISTS vector;
COMMIT;
