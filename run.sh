#!/usr/bin/env bash
# One-command local start: setup (first run) -> Ollama -> backend (8000) -> frontend (5173).
# Usage: ./run.sh [setup|start|test]
set -euo pipefail
cd "$(dirname "$0")"
ROOT=$PWD
MODEL=$(grep -E '^OLLAMA_MODEL=' .env 2>/dev/null | cut -d= -f2 || true); MODEL=${MODEL:-qwen2.5:3b}
OLLAMA_BIN=$(command -v ollama || echo "$HOME/ollama-local/bin/ollama")

setup() {
  [ -f .env ] || cp .env.example .env
  [ -d backend/.venv ] || python3 -m venv backend/.venv
  backend/.venv/bin/pip install -q -r backend/requirements.txt
  (cd backend && .venv/bin/python -m scripts.init_db --seed)
  (cd frontend && npm install --silent)
  if [ -x "$OLLAMA_BIN" ]; then
    curl -s localhost:11434/api/version >/dev/null || { (nohup "$OLLAMA_BIN" serve >/tmp/ollama.log 2>&1 &); sleep 3; }
    "$OLLAMA_BIN" list | grep -q "^${MODEL%%:*}" || "$OLLAMA_BIN" pull "$MODEL"
  else
    echo "WARNING: Ollama not found. Install it from https://ollama.com (see README). The app still runs, with AI shown as offline."
  fi
}

start() {
  trap 'kill 0' EXIT
  if [ -x "$OLLAMA_BIN" ] && ! curl -s localhost:11434/api/version >/dev/null; then (nohup "$OLLAMA_BIN" serve >/tmp/ollama.log 2>&1 &); sleep 2; fi
  (cd backend && .venv/bin/uvicorn app.main:app --port 8000) &
  (cd frontend && npm run dev -- --host 127.0.0.1) &
  echo "AutoSense AI: http://localhost:5173  (API docs: http://localhost:8000/docs)"
  wait
}

case "${1:-all}" in
  setup) setup ;;
  start) start ;;
  test) (cd backend && .venv/bin/python -m pytest -q) && (cd frontend && npm test --silent) ;;
  all) setup; start ;;
  *) echo "usage: $0 [setup|start|test]"; exit 1 ;;
esac
