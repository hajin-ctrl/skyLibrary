#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON=${PYTHON:-python3.12}
"$PYTHON" -c 'import sys; assert sys.version_info[:2]==(3,12), "Python 3.12 required"'
"$PYTHON" -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
.venv/bin/python -m pip check
.venv/bin/python scripts/init_env.py
.venv/bin/python -m pytest backend/tests -q
