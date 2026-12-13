#!/usr/bin/env bash
# Operator-run maintenance backup; encryption keys remain outside repository.
set -euo pipefail
umask 077
DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd); stage="$DIR/stage.sh"
: "${SKY_STAGE_DIR:?}" "${SKY_BACKUP_DIR:?}" "${SKY_BACKUP_RECIPIENT:?GPG recipient full fingerprint required}"
[[ "$SKY_BACKUP_RECIPIENT" =~ ^[A-Fa-f0-9]{40,64}$ && -d "$SKY_BACKUP_DIR" ]] || exit 2
[[ ${SKY_BACKUP_MAINTENANCE_ACK:-} == STOPPED_WRITERS ]] || { echo 'Stop API and workers, stop scheduler and confirm no CLI writers before backup.' >&2; exit 2; }
# Abort if a writer container still running. Does not restart services automatically.
if "$stage" ps --status running --services | grep -Eq '^(api|ai-worker|content-worker|live-worker|scheduler|bootstrap|migrate|grants)$'; then echo 'Writers still running' >&2; exit 2; fi
# Keep plaintext only in operator-controlled temporary directory (prefer encrypted filesystem).
tmp=$(mktemp -d "$SKY_BACKUP_DIR/.tmp.XXXXXXXX"); trap 'rm -rf -- "$tmp"' EXIT
"$stage" exec -T postgres sh -ec 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner --no-acl --no-comments' > "$tmp/db.dump"
"$stage" exec -T postgres pg_restore -l < "$tmp/db.dump" >/dev/null
# Backup immutable source files + verified mapping; no credentials or Redis state.
tar --numeric-owner -C "$SKY_STAGE_DIR" -cf "$tmp/content.tar" raw mapping
(cd "$tmp" && sha256sum db.dump content.tar > SHA256SUMS)
name="sky-stage-$(date -u +%Y%m%dT%H%M%SZ)-$(basename "$tmp").tar.gpg"
tar -C "$tmp" -cf - db.dump content.tar SHA256SUMS | gpg --batch --yes --trust-model always --recipient "$SKY_BACKUP_RECIPIENT" --encrypt --output "$tmp/archive.gpg"
# Never overwrite an existing backup.
ln "$tmp/archive.gpg" "$SKY_BACKUP_DIR/$name"
(cd "$SKY_BACKUP_DIR" && sha256sum "$name" > "$name.sha256")
echo 'Encrypted backup created; restoration not yet verified.'
