#!/usr/bin/env bash
# AI Career Agent — local launcher (Linux/macOS)
# Usage: ./scripts/start-dev.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -d backend/venv ]; then
  echo "[setup] Creating backend venv..."
  python3 -m venv backend/venv
  backend/venv/bin/pip install -r backend/requirements.txt
fi

(cd backend && venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000) &
BACKEND_PID=$!
trap "kill $BACKEND_PID 2>/dev/null || true" EXIT

echo "[backend] running on http://127.0.0.1:8000 (pid $BACKEND_PID)"
wait $BACKEND_PID
