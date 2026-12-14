#!/usr/bin/env bash
# Vitalens — one-command startup (backend + frontend + index check)
set -e
cd "$(dirname "$0")"

VENV=".venv/bin/python"

if [ ! -f "$VENV" ]; then
  echo "• Creating Python environment (first run)…"
  python3.11 -m venv .venv
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r backend/requirements.txt
fi

# --- knowledge index (LLM-first: index before serve) ---
CHUNKS=$(cd backend && $VENV -c "
import sys; sys.path.insert(0,'.')
from app.services.rag.store import count
print(count())
" 2>/dev/null || echo 0)
if [ "${CHUNKS:-0}" -lt 100 ]; then
  echo "• Building knowledge index (first run — a few minutes)…"
  (cd backend && $VENV -m app.cli index build --full)
else
  echo "• Knowledge index ready ($CHUNKS chunks)"
fi

# --- backend ---
echo "• Starting API on :8000 …"
pkill -f "uvicorn app.main" 2>/dev/null || true
sleep 1
(cd backend && nohup $VENV -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > /tmp/vitalens_server.log 2>&1 &)

# --- frontend (dev server with hot reload + API proxy) ---
echo "• Starting web app on :5173 …"
pkill -f "vite" 2>/dev/null || true
sleep 1
(cd frontend && [ -d node_modules ] || npm install -s; nohup npm run dev > /tmp/vitalens_frontend.log 2>&1 &)

sleep 5
echo ""
echo "✅ Vitalens is running:"
echo "   Web:  http://localhost:5173"
echo "   API:  http://localhost:8000  (docs: /api/docs)"
echo "   Logs: /tmp/vitalens_server.log · /tmp/vitalens_frontend.log"
echo ""
echo "   Add GEMINI_API_KEY / HF_TOKEN / OPEN_FDA_API_KEY to .env for Tier 1."
