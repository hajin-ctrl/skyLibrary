#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python -m pip check
.venv/bin/python -m pytest backend/tests -q
.venv/bin/python scripts/validate_api_contract.py
.venv/bin/python -m alembic -c backend/alembic.ini heads
for f in scripts/*.sh; do bash -n "$f"; done
