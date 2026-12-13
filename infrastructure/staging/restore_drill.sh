#!/usr/bin/env bash
# Restore only to a fresh, separately named drill project. No in-place destructive restore.
set -euo pipefail
umask 077
DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd); stage="$DIR/stage.sh"
: "${SKY_STAGE_DIR:?}" "${SKY_STAGE_PROJECT:?}" "${SKY_RESTORE_ACK:?}"
[[ "$SKY_STAGE_PROJECT" =~ ^skylibrary-stage-drill[a-z0-9]+$ && "$SKY_RESTORE_ACK" == NEW_ISOLATED_DATABASE && $# == 1 && -f "$1" ]] || exit 2
[[ -z $(find "$SKY_STAGE_DIR/raw" "$SKY_STAGE_DIR/mapping" -mindepth 1 -print -quit) ]] || { echo 'Content directories not empty' >&2; exit 2; }
[[ -z $("$stage" ps --status running --services | grep -v '^postgres$' || true) ]] || exit 2
# Never restore archives from an untrusted origin; GPG recipient encryption is not a publisher signature.
tmp=$(mktemp -d); trap 'rm -rf -- "$tmp"' EXIT
gpg --batch --decrypt "$1" > "$tmp/archive.tar"
python3 "$DIR/../../scripts/task16_restore_files.py" "$tmp" "$SKY_STAGE_DIR"
"$stage" up -d --wait postgres
# First insist no prior business schema or Alembic table, then bootstrap roles + vector.
[[ $("$stage" exec -T postgres sh -ec 'PGPASSWORD="$POSTGRES_PASSWORD" psql -XAt -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT (to_regnamespace('\''skylibrary'\'') IS NULL AND to_regclass('\''public.alembic_version'\'') IS NULL)"') == t ]] || { echo 'Existing database rejected' >&2; exit 2; }
"$stage" run --rm --no-deps bootstrap
"$stage" exec -T postgres sh -ec 'PGPASSWORD="$POSTGRES_PASSWORD" pg_restore -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" --role=sky_owner --no-owner --no-acl --exit-on-error --single-transaction' < "$tmp/db.dump"
"$stage" run --rm --no-deps grants
# Content archive verified in temporary location before copying; no overwrite.
cp -a "$tmp/files/raw/." "$SKY_STAGE_DIR/raw/"
cp -a "$tmp/files/mapping/." "$SKY_STAGE_DIR/mapping/"
echo 'Restore imported. Repair directory ownership, test readiness and privileges, then verify source hashes. Do not publish.'
