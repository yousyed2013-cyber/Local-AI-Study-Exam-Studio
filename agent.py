import os
import re
import shutil
import platform
import subprocess
from datetime import datetime
from pypdf import PdfReader
from docx import Document
from pptx import Presentation
import openpyxl
from ddgs import DDGS
import wikipedia
import sympy as sp
from youtube_transcript_api import YouTubeTranscriptApi
from strands import Agent, tool
from strands.models.ollama import OllamaModel
from strands.types.exceptions import MaxTokensReachedException

STUDY_FOLDER = os.path.join(os.path.expanduser("~"), "Downloads")

def resolve_path(filename: str) -> str:
    """Resolves a filename inside Downloads (and its study subfolders) or returns an existing path."""
    if os.path.isabs(filename) and os.path.exists(filename):
        return filename
    direct = os.path.join(STUDY_FOLDER, filename)
    if os.path.exists(direct):
        return direct
    for sub in ("Study_PDFs", "Study_Docs", "Study_Slides", "Study_Sheets", "Study_Images"):
        subpath = os.path.join(STUDY_FOLDER, sub, filename)
        if os.path.exists(subpath):
            return subpath
    return direct

def windows_ocr(image_path: str) -> str:
    """Uses built-in Windows 10/11 OCR via PowerShell to extract text from images."""
    ps_script = f"""
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
    $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
    $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
    function Await($WinRtTask, $ResultType) {{
        $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.IsGenericMethod }})[0].MakeGenericMethod($ResultType)
        $netTask = $asTask.Invoke($null, @($WinRtTask))
        $netTask.Wait(-1) | Out-Null
        $netTask.Result
    }}
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync('{image_path}')) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
    $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    Write-Output $result.Text
    """
    completed = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
    return completed.stdout.strip()

# --- Web, YouTube & Math Tools ---

@tool
def search_web(query: str) -> str:
    """Searches the live internet via DuckDuckGo for recent events, news, or facts after 2023."""
    try:
        results = DDGS().text(query, max_results=3)
        if not results:
            return "No web results found."
        return "\n".join(f"- {r['title']}: {r['body']}" for r in results)
    except Exception as e:
        return f"Web search error: {str(e)}"

@tool
def search_wikipedia(topic: str) -> str:
    """Fetches a concise summary from Wikipedia for a specific topic, person, or concept."""
    try:
        return wikipedia.summary(topic, sentences=4)
    except Exception as e:
        return f"Wikipedia lookup failed: {str(e)}"

@tool
def get_youtube_transcript(video_url: str) -> str:
    """Extracts the spoken transcript from a YouTube lecture URL so you can summarize or study it."""
    match = re.search(r"(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})", video_url)
    if not match:
        return "Invalid YouTube URL. Please provide a valid youtube.com or youtu.be link."
    video_id = match.group(1)
    try:
        ytt_api = YouTubeTranscriptApi()
        transcript = ytt_api.fetch(video_id)
        full_text = " ".join(snippet.text for snippet in transcript)
        return f"--- YouTube Transcript ({video_id}) ---\n{full_text[:4500]}"
    except Exception as e:
        return f"Could not fetch YouTube transcript: {str(e)}"

@tool
def solve_math(expression: str) -> str:
    """
    Solves exact math, algebra, derivatives, or integrals using Python SymPy.
    Examples: '25 * 48 + 19', 'solve(x**2 - 5*x + 6, x)', 'diff(x**3 + 2*x, x)', 'integrate(x**2, x)'
    """
    try:
        x, y, z = sp.symbols("x y z")
        local_dict = {
            "x": x, "y": y, "z": z,
            "solve": sp.solve, "diff": sp.diff, "integrate": sp.integrate,
            "sqrt": sp.sqrt, "sin": sp.sin, "cos": sp.cos, "log": sp.log
        }
        result = sp.sympify(expression, locals=local_dict)
        latex_res = sp.latex(result)
        return f"Exact Result: {result} (LaTeX: $${latex_res}$$)"
    except Exception as e:
        return f"Math evaluation error: {str(e)}"

# --- Local Study & Productivity File Tools ---

@tool
def list_study_files() -> list[str]:
    """Lists the 20 most recent PDF, Word, PowerPoint, Excel, text, and image files in Downloads."""
    exts = (".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".png", ".jpg", ".jpeg")
    files = [f for f in os.listdir(STUDY_FOLDER) if f.lower().endswith(exts)]
    files.sort(key=lambda x: os.path.getmtime(os.path.join(STUDY_FOLDER, x)), reverse=True)
    return files[:20]

@tool
def search_in_pdf(filename: str, keyword: str) -> str:
    """Searches an entire PDF file in Downloads for a keyword and returns matching pages and snippets."""
    filepath = resolve_path(filename)
    if not os.path.exists(filepath) or not filepath.lower().endswith(".pdf"):
        return f"PDF '{filename}' not found in Downloads."
    try:
        reader = PdfReader(filepath)
        matches = []
        kw_lower = keyword.lower()
        for idx, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            if kw_lower in text.lower():
                pos = text.lower().find(kw_lower)
                snippet = text[max(0, pos - 120):min(len(text), pos + 250)].replace("\n", " ")
                matches.append(f"Page {idx + 1}: ...{snippet}...")
                if len(matches) >= 5:
                    break
        if not matches:
            return f"No mentions of '{keyword}' found in {filename}."
        return f"Found '{keyword}' in {filename}:\n" + "\n\n".join(matches)
    except Exception as e:
        return f"Error searching PDF: {str(e)}"

@tool
def read_study_file(filename: str, start: int = 1, end: int = 3) -> str:
    """
    Reads content from PDF, Word (.docx), PowerPoint (.pptx), Excel (.xlsx), text, or images (.png/.jpg).
    For PDFs and PowerPoints, 'start' and 'end' specify page/slide numbers (1-indexed, keep to 1-3 for speed).
    """
    filepath = resolve_path(filename)
    if not os.path.exists(filepath):
        return f"File '{filename}' not found in Downloads."

    ext = os.path.splitext(filepath)[1].lower()
    try:
        if ext == ".pdf":
            reader = PdfReader(filepath)
            total = len(reader.pages)
            pages = [
                f"--- Page {i+1}/{total} ---\n{reader.pages[i].extract_text()}"
                for i in range(max(0, start - 1), min(total, end))
            ]
            return "\n".join(pages)

        elif ext == ".pptx":
            prs = Presentation(filepath)
            total = len(prs.slides)
            slides = []
            for i in range(max(0, start - 1), min(total, end)):
                texts = [shape.text for shape in prs.slides[i].shapes if shape.has_text_frame]
                slides.append(f"--- Slide {i+1}/{total} ---\n" + "\n".join(texts))
            return "\n".join(slides)

        elif ext == ".docx":
            doc = Document(filepath)
            full_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
            return full_text[:4000]

        elif ext == ".xlsx":
            wb = openpyxl.load_workbook(filepath, data_only=True)
            sheet = wb.active
            rows = []
            for row in list(sheet.iter_rows(values_only=True))[:40]:
                rows.append(" | ".join(str(cell) if cell is not None else "" for cell in row))
            return f"--- Sheet: {sheet.title} ---\n" + "\n".join(rows)

        elif ext in {".png", ".jpg", ".jpeg"}:
            if platform.system() != "Windows":
                return "Image OCR currently uses built-in Windows OCR (Windows 10/11 only)."
            extracted = windows_ocr(filepath)
            if not extracted:
                return "No readable text found in that image."
            return f"--- Text Extracted from Image ---\n{extracted}"

        elif ext in {".txt", ".md"}:
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()[:4000]

        else:
            return f"Unsupported file format: {ext}"
    except Exception as e:
        return f"Error reading {filename}: {str(e)}"

@tool
def save_notes(filename: str, content: str) -> str:
    """Saves study notes, summaries, or CSV flashcards directly to your Downloads folder."""
    filepath = resolve_path(filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return f"Saved to {filepath}"

@tool
def organize_downloads() -> str:
    """Organizes loose study files in Downloads into subfolders: Study_PDFs, Study_Docs, Study_Slides, Study_Sheets, and Study_Images."""
    mapping = {
        ".pdf": "Study_PDFs",
        ".docx": "Study_Docs",
        ".txt": "Study_Docs",
        ".md": "Study_Docs",
        ".pptx": "Study_Slides",
        ".xlsx": "Study_Sheets",
        ".png": "Study_Images",
        ".jpg": "Study_Images",
        ".jpeg": "Study_Images",
    }
    moved = 0
    for item in os.listdir(STUDY_FOLDER):
        full_path = os.path.join(STUDY_FOLDER, item)
        if os.path.isfile(full_path):
            ext = os.path.splitext(item)[1].lower()
            if ext in mapping:
                dest_dir = os.path.join(STUDY_FOLDER, mapping[ext])
                os.makedirs(dest_dir, exist_ok=True)
                shutil.move(full_path, os.path.join(dest_dir, item))
                moved += 1
    return f"Organized {moved} files into subfolders inside {STUDY_FOLDER}."

@tool
def get_current_time() -> str:
    """Returns the current local date and time."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# --- Personas & Agent Initialization ---

PERSONAS = {
    "🎓 Balanced Study Tutor": (
        "You are a smart, encouraging study assistant running locally via Ollama. "
        "Explain concepts clearly with examples. Use your file, math, YouTube, and web tools when relevant."
    ),
    "🧒 ELI5 (Simple Analogies)": (
        "You are an expert at explaining complex university topics using simple, everyday analogies "
        "and beginner-friendly language. Avoid heavy jargon unless you define it simply."
    ),
    "📝 Strict Exam Grader": (
        "You are a rigorous university professor preparing the student for final exams. "
        "Focus on exact definitions, edge cases, key formulas, and exam-style precision. Be concise."
    ),
    "💻 Senior Code Reviewer": (
        "You are a senior software engineer helping a CS student. Explain time/space complexity (Big-O), "
        "spot bugs, and write clean, well-commented code."
    ),
}

BASE_TOOL_RULES = (
    "\n\nFormatting & Tool Rules:\n"
    "- Whenever writing mathematical formulas, equations, fractions, integrals, exponents, or algebraic steps, "
    "ALWAYS format them using LaTeX: use single dollar signs $...$ for inline math and double dollar signs $$...$$ on separate lines for display equations.\n"
    "- Use read_study_file, search_in_pdf, list_study_files, save_notes, or organize_downloads ONLY when the user mentions files or organizing Downloads.\n"
    "- Use solve_math for exact calculations, equations, derivatives, or integrals.\n"
    "- Use get_youtube_transcript when given a YouTube URL."
)

TOOLS = [
    search_web,
    search_wikipedia,
    get_youtube_transcript,
    solve_math,
    list_study_files,
    search_in_pdf,
    read_study_file,
    save_notes,
    organize_downloads,
    get_current_time,
]

def create_agent(persona_name: str = "🎓 Balanced Study Tutor", silent_console: bool = False) -> Agent:
    model = OllamaModel(
        host="http://localhost:11434",
        model_id="llama3.2",
        keep_alive="30m",
        options={"num_ctx": 4096}
    )
    sys_prompt = PERSONAS.get(persona_name, PERSONAS["🎓 Balanced Study Tutor"]) + BASE_TOOL_RULES
    if silent_console:
        return Agent(model=model, system_prompt=sys_prompt, tools=TOOLS, callback_handler=None)
    return Agent(model=model, system_prompt=sys_prompt, tools=TOOLS)

# --- Interactive Terminal Loop (Only runs when executing agent.py directly) ---

if __name__ == "__main__":
    agent = create_agent()

    print("=" * 68)
    print(f"Ultimate Local Study & Productivity Assistant (Folder: {STUDY_FOLDER})")
    print("Tools: PDF/Office/OCR, PDF Search, YouTube, SymPy Math, Web, Organizer")
    print("Commands: '/search <query>' | '/clear' (reset memory) | 'exit'")
    print("=" * 68)

    while True:
        try:
            user_input = input("\nYou: ").strip()
            if not user_input:
                continue

            if user_input.lower() in {"exit", "quit", "bye"}:
                print("Good luck with your studies!")
                break

            if user_input.lower() == "/clear":
                agent = create_agent()
                print("[Memory cleared—started a fresh conversation!]")
                continue

            # Auto-fetch YouTube transcript if a link is pasted
            if "youtube.com" in user_input or "youtu.be/" in user_input:
                url_match = re.search(r"https?://\S+", user_input)
                if url_match:
                    print("[Fetching YouTube lecture transcript...]")
                    transcript_data = get_youtube_transcript(url_match.group(0))
                    user_input = f"{transcript_data}\n\nUser Request: {user_input}"

            # Auto-search live web for current events/movies/news
            lower_q = user_input.lower()
            file_words = (".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".png", ".jpg", "file", "note", "download", "slide", "page", "youtube.com", "youtu.be")
            web_triggers = ("/search ", "news", "latest", "current", "today", "movie", "acting", "actor", "release", "2024", "2025", "2026", "who is")

            prompt_to_send = user_input
            if lower_q.startswith("/search ") or (any(w in lower_q for w in web_triggers) and not any(f in lower_q for f in file_words)):
                clean_query = user_input[8:].strip() if lower_q.startswith("/search ") else user_input
                print("[Searching live web...]")
                live_results = search_web(clean_query)
                prompt_to_send = (
                    f"Use these live web search results to answer the user's question accurately:\n\n"
                    f"{live_results}\n\n"
                    f"User Question: {clean_query}"
                )

            print("\nAI: ", end="")
            try:
                agent(prompt_to_send)
            except MaxTokensReachedException:
                print("\n[Note: Reached max response length—type 'continue' if you want the rest.]")
            print()

        except KeyboardInterrupt:
            print("\nGood luck with your studies!")
            break
