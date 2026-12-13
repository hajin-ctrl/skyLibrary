#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
: "${SKY_STAGE_DIR:?set absolute private staging config directory}"
[[ "$SKY_STAGE_DIR" = /* && -f "$SKY_STAGE_DIR/compose.env" && -d "$SKY_STAGE_DIR/raw" ]] || exit 2
[[ $(awk -F= '$1=="STAGE_DIR" {print $2}' "$SKY_STAGE_DIR/compose.env") == "$SKY_STAGE_DIR" ]] || exit 2
# No implicit local .env, and no externally overridden interpolation.
unset STAGE_DIR STAGE_RELEASE STAGE_PORT PG_IMAGE REDIS_IMAGE OLLAMA_IMAGE COMPOSE_FILE COMPOSE_PROJECT_NAME
project=${SKY_STAGE_PROJECT:-skylibrary-stage}
[[ "$project" =~ ^skylibrary-stage(-[a-z0-9]+)?$ ]] || exit 2
args=(--env-file "$SKY_STAGE_DIR/compose.env" -p "$project" -f "$ROOT/infrastructure/staging/compose.yml")
if [[ ${SKY_STAGE_GPU:-0} == 1 ]]; then args+=(-f "$ROOT/infrastructure/staging/compose.gpu.yml"); fi
if [[ ${SKY_STAGE_API_EGRESS:-0} == 1 ]]; then args+=(-f "$ROOT/infrastructure/staging/compose.egress.yml"); fi
exec docker compose "${args[@]}" "$@"
