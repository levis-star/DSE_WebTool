#!/usr/bin/env bash
# Start the DSE frontend (Next.js).
#
# This machine's native SWC compiler crashes (SIGBUS), so we use Next's WASM SWC
# compiler (NEXT_FORCE_WASM=1, set by the npm scripts). The WASM dev server does
# not initialise reliably here, so we run a production build once and serve that
# with `next start` — fast, stable, and the same UI.
#
# Note: `next build` can emit a harmless "Bus error" from a worker AFTER all build
# artifacts are written, so we check for .next/BUILD_ID instead of the exit code.
set -e
cd "$(dirname "$0")"

if [ ! -d "node_modules" ]; then
  echo "[frontend] Installing dependencies..."
  npm install
fi

# Ensure the Next SWC loader patch is applied (idempotent).
node scripts/fix-next-swc.js || true

if [ ! -f ".next/BUILD_ID" ]; then
  echo "[frontend] Building (first run, ~2-5 min with WASM compiler)..."
  npm run build || true
  if [ ! -f ".next/BUILD_ID" ]; then
    echo "[frontend] ERROR: build did not produce .next/BUILD_ID." >&2
    exit 1
  fi
fi

echo "[frontend] Starting Next.js on http://localhost:3000"
exec npm run start
