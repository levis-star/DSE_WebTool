#!/usr/bin/env bash
# One command to run the whole DSE Investor Intelligence Platform.
#   ./start.sh
# Starts the FastAPI backend (http://localhost:8000) and the Next.js
# frontend (http://localhost:3000). Press Ctrl+C to stop both.
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"

# Free the ports if a previous run is still holding them.
fuser -k 8000/tcp 3000/tcp >/dev/null 2>&1 || true
sleep 1

echo "=============================================="
echo " DSE Investor Intelligence Platform"
echo "=============================================="

# --- backend ---
bash "$ROOT/backend/run.sh" &
BACKEND_PID=$!

# --- frontend ---
bash "$ROOT/frontend/run.sh" &
FRONTEND_PID=$!

cleanup() {
  echo ""
  echo "[start] Shutting down..."
  kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
  fuser -k 8000/tcp 3000/tcp >/dev/null 2>&1 || true
}
trap cleanup INT TERM EXIT

echo ""
echo "Backend : http://localhost:8000   (API docs: http://localhost:8000/docs)"
echo "Frontend: http://localhost:3000"
echo "Demo login -> demo@dse.co.tz / demo1234"
echo "Press Ctrl+C to stop."
echo ""

wait
