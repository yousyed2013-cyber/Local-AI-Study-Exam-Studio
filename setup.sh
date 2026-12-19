#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo "============================================================"
echo "  Setting up Local AI Study & Calligraphy Studio..."
echo "============================================================"

# 1. Check Python 3
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] python3 is not installed. Please install Python 3.10+ first."
    exit 1
fi

# 2. Create virtual environment
if [ ! -d ".venv" ]; then
    echo "[1/3] Creating virtual environment (.venv)..."
    python3 -m venv .venv
else
    echo "[1/3] Virtual environment (.venv) already exists."
fi

# 3. Install dependencies
echo "[2/3] Installing dependencies from requirements.txt..."
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt

# 4. Check Ollama
echo "[3/3] Checking Ollama..."
if command -v ollama &> /dev/null; then
    echo "Ollama found! Pulling llama3.2..."
    ollama pull llama3.2
else
    echo "[NOTE] Ollama not found. Install it from https://ollama.com and run: ollama pull llama3.2"
fi

echo ""
echo "============================================================"
echo "  Setup Complete! Run ./studystudio.sh to launch."
echo "============================================================"
