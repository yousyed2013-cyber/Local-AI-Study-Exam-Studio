#!/usr/bin/env bash
cd "$(dirname "$0")"

# Start Ollama if installed and not already running (supports systemd on Arch/Omarchy + background serve)
if command -v ollama &> /dev/null && ! pgrep -x "ollama" > /dev/null; then
    if command -v systemctl &> /dev/null && systemctl list-unit-files | grep -q "^ollama.service"; then
        sudo systemctl start ollama
    else
        ollama serve > /dev/null 2>&1 &
        sleep 3
    fi
fi

if [ ! -f ".venv/bin/activate" ]; then
    echo "Virtual environment not found! Please run ./setup.sh first."
    exit 1
fi

source .venv/bin/activate
python3 -m streamlit run app.py
