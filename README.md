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
