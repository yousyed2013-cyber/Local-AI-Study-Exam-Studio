@echo off
title Local AI Study & Exam Studio
cd /d "%~dp0"

:: Start Ollama in the background if it isn't already running
tasklist /FI "IMAGENAME eq ollama.exe" 2>NUL | find /I /N "ollama.exe">NUL
if "%ERRORLEVEL%"=="1" (
    if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
        start "" "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" serve
        timeout /t 3 /nobreak >NUL
    )
)

:: Activate virtual environment and launch Streamlit UI
if not exist ".venv\Scripts\activate.bat" (
    echo Virtual environment not found! Please run setup.bat first.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat
python -m streamlit run app.py
pause
