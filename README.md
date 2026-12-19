# 🎓 Local AI Study & Exam Studio

An offline-first AI study companion powered by **Strands Agents**, **Ollama (Llama 3.2)**, and **Streamlit**. Run private Q&A, exam prep, and file analysis directly on your computer with zero API bills—while keeping live search and lecture tools one click away.

## ✨ Capabilities
- **💬 Real-Time Streaming & Auto-Save:** Streams replies token-by-token, persists sessions locally, and exports notes to Markdown.
- **🎭 Switchable Tutor Styles:** Choose between *Balanced Tutor*, *ELI5*, *Strict Grader*, and *Code Reviewer*.
- **🃏 Flashcard Studio:** Turn notes or study topics into interactive flip-cards.
- **📂 Multi-Format Reader & OCR:** Parses PDF, Word, PowerPoint, Excel, text files, and screenshots via built-in Windows OCR.
- **🔍 Textbook Search & YouTube Notes:** Finds keywords across large PDFs and pulls spoken transcripts from lecture links.
- **🧮 Symbolic Math & Live Lookup:** Computes exact algebra/calculus with SymPy and fetches current facts via DuckDuckGo and Wikipedia.
- **🗂️ Folder Cleanup:** Sorts loose study downloads into categorized subfolders automatically.

---

## 🚀 Setup & Launch

### Prerequisites
1. Install **Python 3.10+** (check *"Add Python to PATH"* on Windows).
2. Install **Ollama** and download the base model:
   ```bash
   ollama pull llama3.2
