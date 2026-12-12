#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT/backend"
FRONTEND_DIR="$ROOT/frontend"
VENV_PY="$BACKEND_DIR/.venv/bin/python"

echo "============================================================"
echo "  AI Factory Intelligence - Self-Learning Industrial Inspector"
echo "============================================================"

if [ ! -x "$VENV_PY" ]; then
  echo "[1/4] Creating Python virtual environment in backend/.venv..."
  PY_CMD="python3"
  if ! command -v python3 >/dev/null 2>&1; then
    PY_CMD="python"
  fi
  (cd "$BACKEND_DIR" && "$PY_CMD" -m venv .venv)
  echo "[1/4] Installing backend dependencies..."
  (cd "$BACKEND_DIR" && "$VENV_PY" -m pip install --upgrade pip && "$VENV_PY" -m pip install -r requirements.txt)
else
  echo "[1/4] Found existing backend/.venv"
fi

if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "[2/4] Installing frontend npm dependencies..."
  (cd "$FRONTEND_DIR" && npm install)
else
  echo "[2/4] Found existing frontend/node_modules"
fi

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  echo ""
  echo "Shutting down AI Factory Intelligence servers..."
  if [ -n "${FRONTEND_PID}" ] && kill -0 "${FRONTEND_PID}" 2>/dev/null; then
    kill "${FRONTEND_PID}" 2>/dev/null || true
  fi
  if [ -n "${BACKEND_PID}" ] && kill -0 "${BACKEND_PID}" 2>/dev/null; then
    kill "${BACKEND_PID}" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

echo "[3/4] Starting FastAPI Backend on http://localhost:8000 ..."
(
  cd "$BACKEND_DIR"
  exec "$VENV_PY" -m uvicorn main:app --reload --port 8000
) &
BACKEND_PID=$!

sleep 2

echo "[4/4] Starting Vite React Frontend on http://localhost:5173 ..."
(
  cd "$FRONTEND_DIR"
  exec npm run dev -- --port 5173
) &
FRONTEND_PID=$!

echo ""
echo "Ready!"
echo "  - Frontend UI : http://localhost:5173"
echo "  - Backend API : http://localhost:8000/docs"
echo "Press Ctrl+C to stop both services."
echo ""

wait
