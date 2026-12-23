#!/usr/bin/env bash
# Lancement sur macOS / Linux
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q --disable-pip-version-check -r backend/requirements.txt
(sleep 3 && (xdg-open http://127.0.0.1:8765 2>/dev/null || open http://127.0.0.1:8765)) &
cd backend && ../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
