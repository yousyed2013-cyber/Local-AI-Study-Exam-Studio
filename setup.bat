@echo off
title Setup - Local AI Study & Exam Studio
cd /d "%~dp0"

echo ============================================================
echo   Setting up Local AI Study ^& Exam Studio...
echo ============================================================
echo.

:: 1. Check if Python is installed
python --version >nul 2>&1
if "%ERRORLEVEL%" NEQ "0" (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

:: 2. Create virtual environment if it doesn't exist
if not exist ".venv" (
    echo [1/3] Creating virtual environment (.venv)...
    python -m venv .venv
) else (
    echo [1/3] Virtual environment (.venv) already exists.
)

:: 3. Install required packages using python -m pip (avoids pip.exe blocks)
echo [2/3] Installing dependencies from requirements.txt...
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

:: 4. Check if Ollama is available and remind to pull llama3.2
echo.
echo [3/3] Checking Ollama...
where ollama >nul 2>&1
if "%ERRORLEVEL%"=="0" (
    echo Ollama found! Ensuring llama3.2 model is ready...
    ollama pull llama3.2
) else if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
    echo Ollama found! Ensuring llama3.2 model is ready...
    "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" pull llama3.2
) else (
    echo [NOTE] Ollama was not detected automatically.
    echo Make sure Ollama is installed from https://ollama.com and run: ollama pull llama3.2
)

echo.
echo ============================================================
echo   Setup Complete! Double-click StudyStudio.bat to launch.
echo ============================================================
pause
