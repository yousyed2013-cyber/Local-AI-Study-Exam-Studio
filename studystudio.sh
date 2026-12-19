#!/usr/bin/env bash
cd "$(dirname "$0")"

# Start Ollama in the background if not already running
if command -v ollama &> /dev/null && ! pgrep -x "ollama" > /dev/null; then
    ollama serve > /dev/null 2>&1 &
    sleep 3
fi

if [ ! -f ".venv/bin/activate" ]; then
    echo "Virtual environment not found! Please run ./setup.sh first."
    exit 1
fi

source .venv/bin/activate
python3 -m streamlit run app.py
