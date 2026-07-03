@echo off
cd /d "%~dp0.."

echo Starting backend...
start "Chat-Image-Backend" cmd /k "cd backend && .venv\Scripts\activate && uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload"

echo Starting frontend...
start "Chat-Image-Frontend" cmd /k "cd frontend && npm run dev"

echo Done. Backend: http://127.0.0.1:8765  Frontend: http://localhost:5173
