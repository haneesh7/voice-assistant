@echo off
title JARVIS Offline Voice Assistant Launcher
color 0b

echo =======================================================
echo          JARVIS OFFLINE VOICE ASSISTANT SETUP
echo =======================================================
echo.

:: 1. Check if virtual environment exists, if not create it
if not exist .venv (
    echo [SYSTEM] Creating virtual environment (.venv)...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment. Make sure Python is installed and in your PATH.
        pause
        exit /b 1
    )
    echo [SYSTEM] Virtual environment created successfully.
    echo.
)

:: 2. Activate virtual environment
echo [SYSTEM] Activating virtual environment...
call .venv\Scripts\activate
if errorlevel 1 (
    echo [ERROR] Failed to activate virtual environment.
    pause
    exit /b 1
)
echo.

:: 3. Verify/Install dependencies
echo [SYSTEM] Verifying dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)
echo.

:: 4. Start assistant
echo [SYSTEM] Launching application...
python run.py
if errorlevel 1 (
    echo [ERROR] Application terminated with an error.
    pause
    exit /b 1
)

pause
