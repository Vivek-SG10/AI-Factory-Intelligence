@echo off
setlocal enabledelayedexpansion

title AI Factory Intelligence - Hackathon Demo Launcher
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

echo ============================================================
echo   AI Factory Intelligence - Self-Learning Industrial Inspector
echo ============================================================
echo.

set "BACKEND_DIR=%ROOT%\backend"
set "FRONTEND_DIR=%ROOT%\frontend"
set "VENV_PY=%BACKEND_DIR%\.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [1/4] Creating Python virtual environment in backend\.venv ...
    pushd "%BACKEND_DIR%"
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Python not found or failed to create virtualenv. Ensure Python 3.10+ is on PATH.
        popd
        pause
        exit /b 1
    )
    echo [1/4] Installing backend dependencies...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install backend requirements.
        popd
        pause
        exit /b 1
    )
    popd
) else (
    echo [1/4] Found existing backend\.venv
)

if not exist "%FRONTEND_DIR%\node_modules" (
    echo [2/4] Installing frontend npm dependencies...
    pushd "%FRONTEND_DIR%"
    call npm install
    if errorlevel 1 (
        echo ERROR: npm install failed. Ensure Node.js 18+ is installed.
        popd
        pause
        exit /b 1
    )
    popd
) else (
    echo [2/4] Found existing frontend\node_modules
)

echo [3/4] Starting FastAPI Backend on http://localhost:8000 ...
start "AI Factory Backend (Port 8000)" /D "%BACKEND_DIR%" cmd /k ".venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000"

echo [4/4] Starting Vite React Frontend on http://localhost:5173 ...
start "AI Factory Frontend (Port 5173)" /D "%FRONTEND_DIR%" cmd /k "npm run dev -- --port 5173"

echo.
echo Waiting 4 seconds for servers to initialize...
timeout /t 4 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo Both services launched in separate terminal windows:
echo   - Frontend UI : http://localhost:5173
echo   - Backend API : http://localhost:8000/docs
echo.
echo Close those terminal windows to stop the servers.
pause
