#!/usr/bin/env bash
# Start the DSE backend API (FastAPI). Creates the venv + seeds the database
# on first run, then launches uvicorn on http://localhost:8000.
set -e
cd "$(dirname "$0")"

PY=python3
VENV=.venv

if [ ! -d "$VENV" ]; then
  echo "[backend] Creating virtual environment..."
  $PY -m venv "$VENV"
fi

# shellcheck disable=SC1091
source "$VENV/bin/activate"

echo "[backend] Installing dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

if [ ! -f "dse_platform.db" ]; then
  echo "[backend] Seeding database (DSE stocks, 5y history, demo user)..."
  python -m app.seed
fi

echo "[backend] Starting API on http://localhost:8000  (docs: /docs)"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
