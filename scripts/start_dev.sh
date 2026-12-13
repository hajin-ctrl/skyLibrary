#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/init_env.py
docker compose config --quiet
docker compose up -d --build
printf 'Development liveness: http://127.0.0.1:8000/api/v1/health (or configured API_PORT)\n'
