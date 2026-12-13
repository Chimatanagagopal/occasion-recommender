#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/.venv"
PYTHON="$VENV/bin/python"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"

if [[ ! -x "$PYTHON" ]]; then
    python3 -m venv "$VENV"
fi

"$PYTHON" -m pip install --no-cache-dir \
    --index-url https://download.pytorch.org/whl/cpu torch
"$PYTHON" -m pip install --no-cache-dir -r "$BACKEND/requirements.txt"

if [[ ! -f "$BACKEND/.env" ]]; then
    cp "$BACKEND/.env.example" "$BACKEND/.env"
fi

if [[ ! -d "$FRONTEND/dist" ]]; then
    if [[ ! -d "$FRONTEND/node_modules" ]]; then
        npm --prefix "$FRONTEND" ci
    fi
    npm --prefix "$FRONTEND" run build
fi

cd "$BACKEND"
exec "$PYTHON" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
