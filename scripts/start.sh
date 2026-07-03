#!/usr/bin/env bash
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

cd "$ROOT/backend"
if [ ! -d .venv ]; then
  python -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
else
  source .venv/bin/activate
fi

uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload &
BACKEND_PID=$!

cd "$ROOT/frontend"
if [ ! -d node_modules ]; then npm install; fi
npm run dev &
FRONTEND_PID=$!

echo "Backend: http://127.0.0.1:8765"
echo "Frontend: http://localhost:5173"
trap "kill $BACKEND_PID $FRONTEND_PID" EXIT
wait
