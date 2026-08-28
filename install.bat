@echo off
REM ============================================================
REM  Advanced Download Manager Pro - Automatic Windows Setup
REM  Creates a virtual environment, installs all dependencies
REM  (including a portable ffmpeg via imageio-ffmpeg) and runs.
REM ============================================================
setlocal
cd /d "%~dp0"

echo.
echo === Advanced Download Manager Pro - Setup ===
echo.

REM --- Check Python ---
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not on PATH.
    echo Download it from https://www.python.org/downloads/ and tick "Add to PATH".
    pause
    exit /b 1
)

REM --- Validate existing venv (fixes cross-machine path issues) ---
if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" --version >nul 2>&1
    if errorlevel 1 (
        echo Existing venv is from a different machine. Recreating...
        rmdir /s /q venv
    )
)

REM --- Create virtual environment if missing ---
if not exist "venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

REM --- Activate venv ---
call "venv\Scripts\activate.bat"

REM --- Upgrade pip and install requirements ---
echo Installing dependencies...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

echo.
echo === Setup complete. Launching app... ===
echo.
python adm_pro.py

pause
endlocal
