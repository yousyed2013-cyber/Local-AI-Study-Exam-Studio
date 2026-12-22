# 🟩 Local AI Study, Calligraphy & F1 Telemetry Studio (Matrix Edition)

A fast, privacy-first **Local AI Study & Exam Studio** powered by **Ollama (`llama3.2`)**, the **Strands Agents SDK**, **SymPy**, **Matplotlib**, and **Streamlit**—styled as a **Matrix green phosphor terminal** with an animated digital rain background and a matching green ANSI CLI.

Runs 100% locally across **Windows 10/11** and **Linux (Arch / Omarchy / Ubuntu)** with zero cloud API fees.

---

## ✨ Key Features

### 🖥️ 5-Tab Matrix Web Studio (`app.py`)
1. **`01_TERMINAL` (Streaming AI Chat & Smart Document Reader):**
   * Real-time token streaming with `8192`-token context window and automatic **12-message sliding-window memory** so long study sessions stay fast forever.
   * **Smart Fuzzy File Resolver:** Reads `.pdf`, `.docx` (including tables), `.pptx`, `.xlsx`, `.txt`, `.md`, and images (`.png`, `.jpg`) from `Downloads` and study subfolders—automatically matching filenames even with partial names, spaces, or symbols (`&`, `()`), plus a one-click **Mounted File Context** selector.
   * **YouTube Lecture Summarizer:** Paste any YouTube URL to fetch its transcript and generate notes or exam questions.
   * **Live Web & Wikipedia Uplink:** Automatically fetches current facts via DuckDuckGo (`ddgs`) and Wikipedia when needed.
   * **Session Persistence:** Auto-saves every chat session locally to `chat_history/` with one-click load, rename, purge, and `.md` export.
2. **`02_FLASHCARDS` (Interactive Exam Deck):**
   * Generates active-recall Q&A flashcards from any topic or local study document (`PDF`, `DOCX`, `PPTX`) with flip-card controls and LaTeX math support.
3. **`03_CALLIGRAPHY_GRID` (Islamic Calligraphy Proportional Scaler):**
   * Calculates exact ruler measurements (in `mm` and `cm`), centering margins, and square grid dimensions to scale large calligraphy artworks onto standard **A0–A5** paper.
   * Overlays labeled coordinate grids (`A1, A2, B1...`) onto uploaded calligraphy images in **Matrix Green**, Red, Blue, Black, or White with instant `.png` export.
4. **`04_F1_TELEMETRY` (Auto-Updating Live F1 Hub):**
   * Live **Drivers' Championship**, **Constructors' Standings**, and **Grand Prix Race Schedule** powered by the Jolpica F1 API (`api.jolpi.ca`) with a **60-second auto-sync toggle** for live race weekends.
5. **`05_GRAPH_PLOTTER` (Equations & Pictorial Charts):**
   * **Math Equation Plotter:** Plots single or multiple functions of $x$ simultaneously (e.g., `x**2 - 4, 2*x + 1`, `sin(x)`) with SymPy + NumPy.
   * **Pictorial Charts:** Generates Matrix-styled **Vertical Bar Graphs**, **Horizontal Bar Graphs**, **Line Graphs**, **Scatter Plots**, and **Pie Charts**—both interactively and directly inside chat—with `.png` download.

### 💻 Matching Matrix Green CLI (`agent.py`)
* Run directly in your terminal (`python agent.py`) with phosphor green ANSI styling and instant slash commands:
  * `/persona` — Switch between **Balanced Study Tutor**, **Islamic Calligraphy Master**, **F1 Race Engineer**, **ELI5**, **Strict Exam Grader**, and **Senior Code Reviewer**.
  * `/f1 [drivers|teams|schedule]` — Instant live F1 tables in the terminal.
  * `/search <query>` — Force a live DuckDuckGo web search.
  * `/clear` — Purge active memory for a fresh session.

### 🔍 Cross-Platform Native OCR
* **Windows 10/11:** Built-in Windows Runtime OCR via PowerShell (zero external dependencies).
* **Linux / macOS:** Native Tesseract CLI (`eng+ara` for English and Arabic text extraction).

---

## 🚀 Installation & Setup

### 1. Prerequisites
* **Python 3.10+**
* **[Ollama](https://ollama.com)** installed locally with `llama3.2` pulled:
  ```bash
  ollama pull llama3.2
Use code with caution.
• (Linux / Omarchy only) Install Tesseract for image OCR:bash
sudo pacman -S tesseract tesseract-data-eng tesseract-data-ara
Use code with caution.

2. Clone & Install Dependencies


On Windows (PowerShell)

powershell
git clone https://github.com
cd Local-AI-Study-Exam-Studio
pip install -r requirements.txt
Use code with caution.

On Linux / Omarchy (Bash / Zsh)

bash
git clone https://github.com
cd Local-AI-Study-Exam-Studio
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
Use code with caution.

▶️ Usage


Launch the Matrix Web Studio

bash
# Windows
streamlit run app.py

# Linux / Omarchy
.venv/bin/streamlit run app.py
Use code with caution.
Open http://localhost:8501 in your browser.

Launch the Matrix Terminal CLI

bash
# Windows
python agent.py

# Linux / Omarchy
.venv/bin/python agent.py
Use code with caution.

🛠️ Tech Stack

• LLM & Agent Framework: Ollama (llama3.2), Strands Agents SDK
• Frontend & Visualization: Streamlit, HTML5 Canvas (Matrix Digital Rain), Matplotlib, Pillow
• Document & Math Engines: PyPDF, python-docx, python-pptx, OpenPyXL, SymPy, NumPy
• Live Data APIs: Jolpica F1 API, DuckDuckGo (ddgs), Wikipedia API, youtube-transcript-api

---

### Sync Both Laptops
Save **`requirements.txt`** and **`README.md`** (`Ctrl + S`), then push to GitHub:
```powershell
git add .
git commit -m "Update README and requirements.txt with Graph Plotter, F1 Hub, and Matrix UI"
git push