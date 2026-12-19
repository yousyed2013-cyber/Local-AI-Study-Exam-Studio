# 🎓 Local AI Study & Calligraphy Studio

A privacy-first AI study and creative studio running locally via **Strands Agents**, **Ollama (`llama3.2`)**, and **Streamlit**. Built for zero-cost offline studying, document Q&A, math solving, and Islamic calligraphy grid scaling—with live web search and YouTube lecture tools built in.

## ✨ Key Features
- **💬 Live Streaming & Auto-Save:** Real-time token streaming with auto-saved sessions and one-click Markdown note exports.
- **🎭 Custom Personas:** Switch on the fly between *Balanced Study Tutor*, *Islamic Calligraphy Master*, *ELI5*, *Strict Exam Grader*, and *Senior Code Reviewer*.
- **✒️ Calligraphy Grid Builder:** Scale large calligraphy pieces proportionally onto **A0–A5** paper with exact millimeter/centimeter ruler measurements and downloadable labeled grid overlays (`A1, A2, B1...`).
- **🃏 Flashcard Studio:** Turn any topic or uploaded document into interactive flip-cards.
- **📂 Multi-Format Reader & Cross-Platform OCR:** Reads **PDF**, **Word (`.docx`)**, **PowerPoint (`.pptx`)**, **Excel (`.xlsx`)**, **Markdown/Text**, and **Images** (via built-in Windows OCR or Tesseract on Linux/macOS).
- **🔍 PDF Search & YouTube Summaries:** Scans long textbooks for keywords and extracts spoken transcripts from YouTube lecture links.
- **🧮 LaTeX Math & Live Lookup:** Computes exact algebra and calculus with SymPy rendered in textbook LaTeX, plus live DuckDuckGo and Wikipedia lookups.
- **🗂️ Downloads Organizer:** Sorts loose study files into categorized subfolders automatically.

---

## 🚀 Setup & Launch

### 1. Prerequisites
1. **Python 3.10+** (check *"Add Python to PATH"* on Windows).
2. **Ollama** installed locally with the base model pulled:
   ```bash
   ollama pull llama3.2

3. (Optional for Linux/macOS image OCR) Install Tesseract:
	• Arch / Omarchy: sudo pacman -S tesseract tesseract-data-eng tesseract-data-ara
	• Ubuntu / Debian: sudo apt install tesseract-ocr tesseract-ocr-ara
	• macOS: brew install tesseract tesseract-lang

2. Windows One-Click Launch

1. Clone this repository or download and extract the ZIP:powershell
git clone https://github.com
Use code with caution.
2. Double-click setup.bat once to create .venv and install all dependencies.
3. Double-click StudyStudio.bat anytime to launch the web interface in your browser.

3. Linux / Omarchy / macOS Launch

bash
git clone https://github.com
cd Local-AI-Study-Exam-Studio

./setup.sh
./studystudio.sh
Use code with caution.
(Or run the terminal CLI directly with .venv/bin/python agent.py.)

🛠️ Tech Stack

• Agent Framework: Strands Agents SDK
• Local LLM: Ollama (llama3.2)
• Web Interface: Streamlit
• Core Libraries: PyPDF, python-docx, python-pptx, OpenPyXL, Pillow, SymPy, YouTube Transcript API, DDGS, Wikipedia

---

### Push to GitHub & Sync Omarchy
1. **On Windows (`C:\Agent`):** Save `README.md` (`Ctrl + S`) and run:
   ```powershell
   git add README.md
   git commit -m "Update README with Calligraphy Grid Builder and Linux/macOS instructions"
   git push