# 🎓 Local AI Study & Exam Studio

A 100% free, privacy-first AI study and productivity assistant built with the **Strands Agents SDK**, **Ollama (Llama 3.2)**, and **Streamlit**. Runs completely locally on your laptop with zero cloud API fees—while still supporting live web search and YouTube lecture summarization.

## ✨ Features
- **💬 Live Word-by-Word Streaming Chat:** Real-time token streaming with auto-saving session history and one-click Markdown study note exports.
- **🎭 Teaching Personas:** Switch dynamically between *Balanced Study Tutor*, *ELI5 (Simple Analogies)*, *Strict Exam Grader*, and *Senior Code Reviewer*.
- **🃏 Interactive Flashcard & Quiz Studio:** Generate flip-cards from any topic or uploaded lecture slides/PDFs.
- **📂 Multi-Format Document & Image Reader:** Extracts and summarizes text from **PDF**, **Word (`.docx`)**, **PowerPoint (`.pptx`)**, **Excel (`.xlsx`)**, **Markdown/Text**, and **Images/Screenshots** (via built-in Windows OCR).
- **🔍 Whole-PDF Keyword Search:** Search across 100+ page textbooks for specific concepts with page numbers and context snippets.
- **🎥 YouTube Lecture Summarizer:** Paste any YouTube URL to fetch its transcript and generate exam summaries.
- **🧮 Exact Math & Calculus Solver:** Powered by Python `SymPy` for accurate algebra, derivatives, and integrals.
- **🌐 Live Web & Wikipedia Lookup:** Uses DuckDuckGo (`ddgs`) and Wikipedia for post-2023 facts and current events.
- **🗂️ Smart Downloads Organizer:** Automatically sorts loose study files into categorized subfolders.

---

## 🚀 Quick Start

### 1. Prerequisites
- **Python 3.10+**
- **[Ollama](https://ollama.com)** installed and running locally with `llama3.2`:
  ```bash
  ollama pull llama3.2

Step 1: Install Prerequisites on the Other Laptop

Make sure the target laptop has these two free tools installed first:
1. Python 3.10+ (from python.org — on Windows, remember to check "Add Python to PATH" during setup).
2. Ollama (from ollama.com), then open a terminal on that laptop and download the model:bash
ollama pull llama3.2
Use code with caution.
(Optional: Install Git if you want to use git clone, or simply click Code > Download ZIP on your GitHub page if Git isn't installed on that PC.)

Step 2: Clone Your Repository

Open a terminal (PowerShell, Command Prompt, or Mac Terminal) in the folder where you want the project, and run:
bash
git clone https://github.com
cd Local-AI-Study-Exam-Studio
Use code with caution.

Step 3: Set Up the Virtual Environment & Install Packages

Create a clean virtual environment inside the cloned folder and install everything from your requirements.txt:
• On Windows (PowerShell / CMD):powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
Use code with caution.
• On Mac / Linux:bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
Use code with caution.

Step 4: Launch the App

Make sure Ollama is running in the background, then start either interface:
• Browser UI (Recommended):bash
python -m streamlit run app.py
Use code with caution.
• Terminal CLI Mode:bash
python agent.py
Use code with caution.
