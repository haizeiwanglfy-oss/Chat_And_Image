@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0.."

echo ========================================
echo  Chat ^& Image - Build Desktop .exe
echo ========================================

echo.
echo [1/4] Building frontend...
cd frontend
call npm run build
if errorlevel 1 (
    echo Frontend build failed.
    exit /b 1
)
cd ..

echo.
echo [2/4] Copying frontend to backend/static...
if exist backend\static rmdir /s /q backend\static
xcopy /E /I /Q frontend\dist backend\static

echo.
echo [3/4] Copying seed data...
if exist backend\seed_data rmdir /s /q backend\seed_data
xcopy /E /I /Q data backend\seed_data

echo.
echo [4/4] Building .exe with PyInstaller...
cd backend
if not exist .venv (
    python -m venv .venv
)
call .venv\Scripts\activate
pip install -r requirements.txt -q
pip install -r requirements-desktop.txt -q
pyinstaller ChatAndImage.spec --noconfirm
cd ..

if exist backend\dist\ChatAndImage.exe (
    echo.
    echo ========================================
    echo  Build successful!
    echo  Output: backend\dist\ChatAndImage.exe
    echo ========================================
    echo.
    echo Double-click ChatAndImage.exe to launch the app.
) else (
    echo.
    echo Build failed. Check errors above.
    exit /b 1
)
