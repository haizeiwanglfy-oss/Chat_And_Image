@echo off
cd /d "%~dp0.."

echo Building frontend...
cd frontend
call npm run build
cd ..

echo Copying static files...
if exist backend\static rmdir /s /q backend\static
xcopy /E /I /Q frontend\dist backend\static

echo Starting desktop app (dev mode)...
cd backend
set CHAT_IMAGE_DESKTOP=1
call .venv\Scripts\activate
python run_desktop.py
