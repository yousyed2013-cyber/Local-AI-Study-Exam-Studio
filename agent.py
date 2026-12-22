import os
import re
import json
import shutil
import platform
import subprocess
import urllib.request
from datetime import datetime
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw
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
LATEST_GRAPH_PATH = os.path.join(STUDY_FOLDER, "LATEST_GRAPH.png")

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

def unix_ocr(image_path: str) -> str:
    """Uses native Tesseract CLI on Linux/macOS to extract text (English + Arabic if installed)."""
    if not shutil.which("tesseract"):
        return (
            "Tesseract OCR is not installed on this system. "
            "Install it with: sudo pacman -S tesseract tesseract-data-eng tesseract-data-ara (Arch/Omarchy), "
            "sudo apt install tesseract-ocr (Ubuntu/Debian), or brew install tesseract (macOS)."
        )
    for lang in ("eng+ara", "eng"):
        completed = subprocess.run(
            ["tesseract", image_path, "stdout", "-l", lang],
            capture_output=True,
            text=True
        )
        if completed.returncode == 0:
            return completed.stdout.strip()
    return "Could not extract text from image with Tesseract."

# --- Web, F1, YouTube, Math & Matrix Graphing Tools ---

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
def get_f1_data(category: str = "drivers", season: str = "current") -> str:
    """
    Fetches live Formula 1 standings or race schedule for any season (e.g., 'current', '2026', '2025').
    'category' must be one of: 'drivers' (Driver Standings), 'constructors' (Team Standings), or 'schedule' (Race Calendar).
    """
    cat = category.strip().lower()
    yr = season.strip().lower() if season.strip() else "current"
    base_url = "https://" + "api.jolpi.ca/ergast/f1/" + yr

    endpoints = {
        "drivers": f"{base_url}/driverStandings.json",
        "constructors": f"{base_url}/constructorStandings.json",
        "schedule": f"{base_url}.json",
    }
    url = endpoints.get(cat, endpoints["drivers"])

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "LocalStudyStudio/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        mr_data = data.get("MRData", {})

        if cat == "drivers":
            lists = mr_data.get("StandingsTable", {}).get("StandingsLists", [])
            if not lists:
                return f"No F1 driver standings found for '{yr}'. Try searching the web instead."
            s_info = lists[0]
            rows = [f"### 🏎️ F1 Driver Standings ({s_info.get('season')} — After Round {s_info.get('round')})\n"]
            rows.append("| Pos | Driver | Team | Points | Wins |")
            rows.append("| :--- | :--- | :--- | :--- | :--- |")
            for item in s_info.get("DriverStandings", [])[:22]:
                drv = item.get("Driver", {})
                name = f"{drv.get('givenName', '')} {drv.get('familyName', '')}".strip()
                team = item.get("Constructors", [{}])[0].get("name", "N/A")
                rows.append(f"| {item.get('position')} | **{name}** | {team} | {item.get('points')} | {item.get('wins')} |")
            return "\n".join(rows)

        elif cat == "constructors":
            lists = mr_data.get("StandingsTable", {}).get("StandingsLists", [])
            if not lists:
                return f"No F1 constructor standings found for '{yr}'."
            s_info = lists[0]
            rows = [f"### 🏆 F1 Constructor Standings ({s_info.get('season')} — After Round {s_info.get('round')})\n"]
            rows.append("| Pos | Constructor | Points | Wins |")
            rows.append("| :--- | :--- | :--- | :--- |")
            for item in s_info.get("ConstructorStandings", []):
                team = item.get("Constructor", {}).get("name", "N/A")
                rows.append(f"| {item.get('position')} | **{team}** | {item.get('points')} | {item.get('wins')} |")
            return "\n".join(rows)

        elif cat == "schedule":
            races = mr_data.get("RaceTable", {}).get("Races", [])
            if not races:
                return f"No F1 race schedule found for '{yr}'."
            rows = [f"### 📅 F1 Race Schedule ({races[0].get('season')})\n"]
            rows.append("| Rd | Grand Prix | Circuit | Date |")
            rows.append("| :--- | :--- | :--- | :--- |")
            for r in races:
                circuit = r.get("Circuit", {}).get("circuitName", "")
                rows.append(f"| {r.get('round')} | **{r.get('raceName')}** | {circuit} | {r.get('date')} |")
            return "\n".join(rows)

        return "Invalid F1 category. Choose 'drivers', 'constructors', or 'schedule'."

    except Exception as e:
        fallback = search_web(f"Formula 1 {yr} {cat} standings schedule")
        return f"*(Live F1 API unavailable: {e} — showing web results)*\n\n{fallback}"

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
        return f"--- YouTube Transcript ({video_id}) ---\n{full_text[:3500]}"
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

@tool
def plot_graph(
    expressions: str = "x**2",
    x_min: float = -5.0,
    x_max: float = 5.0,
    step: float = 1.0,
    title: str = "Matrix Function Plot",
    x_label: str = "x",
    y_label: str = "y"
) -> str:
    """
    Plots one or more mathematical equations of x (comma-separated, e.g. 'x**2 - 4, 2*x + 1')
    and returns both a Matrix-styled PNG graph in Downloads and a Markdown (x, y) coordinate table.
    """
    try:
        x = sp.Symbol("x")
        expr_list = [e.strip() for e in expressions.split(",") if e.strip()]
        if not expr_list:
            return "Please provide at least one mathematical expression in terms of x."

        xs = np.linspace(float(x_min), float(x_max), 500)
        fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
        fig.patch.set_facecolor("#050805")
        ax.set_facecolor("#070D07")

        colors = ["#00FF41", "#00E5FF", "#FFD600", "#FF4081", "#B388FF"]
        parsed_funcs = []

        for idx, raw_expr in enumerate(expr_list):
            clean = raw_expr.replace("^", "**")
            if "=" in clean:
                clean = clean.split("=", 1)[1].strip()
            sym_expr = sp.sympify(clean)
            f_num = sp.lambdify(x, sym_expr, modules=["numpy"])
            parsed_funcs.append((raw_expr, f_num))

            ys = f_num(xs)
            if np.isscalar(ys):
                ys = np.full_like(xs, float(ys))
            ax.plot(xs, ys, label=f"y = {raw_expr}", color=colors[idx % len(colors)], linewidth=2.3)

        ax.axhline(0, color="#005A14", linewidth=1.1)
        ax.axvline(0, color="#005A14", linewidth=1.1)
        ax.grid(True, color="#003B0D", linestyle="--", linewidth=0.7)
        ax.set_title(title, color="#00FF41", fontsize=12, fontweight="bold", pad=10)
        ax.set_xlabel(x_label, color="#00FF41")
        ax.set_ylabel(y_label, color="#00FF41")
        ax.tick_params(colors="#00FF41")
        for spine in ax.spines.values():
            spine.set_color("#008F11")
        leg = ax.legend(facecolor="#050805", edgecolor="#008F11")
        for text in leg.get_texts():
            text.set_color("#00FF41")

        plt.tight_layout()
        plt.savefig(LATEST_GRAPH_PATH, facecolor=fig.get_facecolor())
        plt.close(fig)

        # Build clean (x, y) Coordinate Table (up to 25 rows)
        safe_step = float(step) if float(step) > 0 else 1.0
        table_xs = np.arange(float(x_min), float(x_max) + (safe_step * 0.5), safe_step)[:25]

        headers = ["x"] + [f"y ({name})" for name, _ in parsed_funcs]
        md_lines = [
            f"### 📊 Coordinate Table (`{expressions}`)\n",
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join([":---:"] * len(headers)) + " |",
        ]
        for xv in table_xs:
            row_vals = [f"{xv:g}"]
            for _, fn in parsed_funcs:
                try:
                    yv = float(fn(xv))
                    row_vals.append("undefined" if not np.isfinite(yv) else f"{yv:.4g}")
                except Exception:
                    row_vals.append("undefined")
            md_lines.append("| " + " | ".join(row_vals) + " |")

        return f"Function graph plotted and saved to `{LATEST_GRAPH_PATH}`.\n\n" + "\n".join(md_lines)
    except Exception as e:
        return f"Graph plotting error: {str(e)}"

@tool
def plot_data_chart(
    chart_type: str = "bar",
    labels: str = "A, B, C, D",
    values: str = "10, 25, 15, 30",
    title: str = "Data Chart",
    x_label: str = "Category",
    y_label: str = "Value"
) -> str:
    """
    Generates pictorial charts: 'bar' (vertical bar graph), 'barh' (horizontal bar graph),
    'line' (line graph with markers), 'scatter' (scatter plot), or 'pie' (pie chart).
    'labels' and 'values' must be comma-separated strings (e.g. labels='Journey A, Journey B, Journey C', values='5, 10, 13').
    """
    try:
        c_type = chart_type.strip().lower()
        x_items = [lbl.strip() for lbl in labels.split(",") if lbl.strip()]
        y_items = [float(val.strip()) for val in values.split(",") if val.strip()]

        if not x_items or len(x_items) != len(y_items):
            return f"Mismatch: got {len(x_items)} labels and {len(y_items)} values. Make sure both have the same count."

        fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
        fig.patch.set_facecolor("#050805")
        ax.set_facecolor("#070D07")

        palette = ["#00FF41", "#00E5FF", "#FFD600", "#FF4081", "#B388FF", "#69F0AE", "#40C4FF"]

        if c_type in {"bar", "bar graph", "column"}:
            bars = ax.bar(x_items, y_items, color="#00FF41", edgecolor="#B8FFC6", linewidth=1.2, width=0.55)
            for bar in bars:
                h = bar.get_height()
                ax.text(bar.get_x() + bar.get_width() / 2.0, h, f"{h:g}", ha="center", va="bottom", color="#00FF41", fontsize=9, fontweight="bold")

        elif c_type in {"barh", "horizontal", "horizontal bar"}:
            bars = ax.barh(x_items, y_items, color="#00FF41", edgecolor="#B8FFC6", linewidth=1.2, height=0.55)
            for bar in bars:
                w = bar.get_width()
                ax.text(w, bar.get_y() + bar.get_height() / 2.0, f" {w:g}", ha="left", va="center", color="#00FF41", fontsize=9, fontweight="bold")

        elif c_type in {"line", "line graph"}:
            ax.plot(x_items, y_items, color="#00FF41", marker="o", markersize=7, markerfacecolor="#050805", markeredgecolor="#00FF41", markeredgewidth=2, linewidth=2.4)
            for xi, yi in zip(x_items, y_items):
                ax.annotate(f"{yi:g}", (xi, yi), textcoords="offset points", xytext=(0, 8), ha="center", color="#00FF41", fontsize=9, fontweight="bold")

        elif c_type in {"scatter", "scatter plot"}:
            try:
                num_x = [float(v) for v in x_items]
                ax.scatter(num_x, y_items, color="#00FF41", s=70, edgecolors="#B8FFC6", linewidths=1.2)
            except ValueError:
                ax.scatter(x_items, y_items, color="#00FF41", s=70, edgecolors="#B8FFC6", linewidths=1.2)

        elif c_type in {"pie", "pie chart"}:
            wedges, texts, autotexts = ax.pie(
                y_items,
                labels=x_items,
                autopct="%1.1f%%",
                colors=[palette[i % len(palette)] for i in range(len(y_items))],
                textprops={"color": "#00FF41", "fontsize": 9},
                wedgeprops={"edgecolor": "#050805", "linewidth": 1.5}
            )
            for at in autotexts:
                at.set_color("#050805")
                at.set_fontweight("bold")
        else:
            return f"Unsupported chart type '{chart_type}'. Choose 'bar', 'barh', 'line', 'scatter', or 'pie'."

        ax.set_title(title, color="#00FF41", fontsize=12, fontweight="bold", pad=12)
        if c_type not in {"pie", "pie chart"}:
            ax.grid(True, color="#003B0D", linestyle="--", linewidth=0.7, alpha=0.8)
            ax.set_xlabel(x_label, color="#00FF41")
            ax.set_ylabel(y_label, color="#00FF41")
            ax.tick_params(colors="#00FF41")
            for spine in ax.spines.values():
                spine.set_color("#008F11")

        plt.tight_layout()
        plt.savefig(LATEST_GRAPH_PATH, facecolor=fig.get_facecolor())
        plt.close(fig)
        return f"Generated `{c_type}` chart titled '{title}' and saved to `{LATEST_GRAPH_PATH}`."
    except Exception as e:
        return f"Chart error: {str(e)}"

# --- Islamic Calligraphy Grid Tool ---

@tool
def calculate_calligraphy_grid(
    paper_size: str = "A3",
    orig_width: float = 0.0,
    orig_height: float = 0.0,
    grid_columns: int = 8,
    margin_mm: float = 15.0,
    reference_image: str = ""
) -> str:
    """
    Calculates exact ruler measurements (in mm and cm) to scale and copy a large calligraphy artwork
    onto any standard A-size paper (A0, A1, A2, A3, A4, A5) using the square grid method.
    Can read dimensions directly from a 'reference_image' filename in Downloads OR use 'orig_width' and 'orig_height'.
    """
    a_sizes = {
        "A0": (841.0, 1189.0),
        "A1": (594.0, 841.0),
        "A2": (420.0, 594.0),
        "A3": (297.0, 420.0),
        "A4": (210.0, 297.0),
        "A5": (148.0, 210.0),
    }
    p_key = paper_size.strip().upper()
    if p_key not in a_sizes:
        return f"Invalid paper size '{paper_size}'. Choose from A0, A1, A2, A3, A4, or A5."

    img_path = ""
    if reference_image.strip():
        img_path = resolve_path(reference_image.strip())
        if not os.path.exists(img_path):
            return f"Reference image '{reference_image}' not found in Downloads."
        with Image.open(img_path) as im:
            orig_width, orig_height = float(im.width), float(im.height)

    if orig_width <= 0 or orig_height <= 0:
        return "Please provide positive original width and height values, or a valid reference image filename."

    short_side, long_side = a_sizes[p_key]
    if orig_width > orig_height:
        paper_w, paper_h = long_side, short_side
        orientation = "Landscape"
    else:
        paper_w, paper_h = short_side, long_side
        orientation = "Portrait"

    drawable_w = paper_w - (2 * margin_mm)
    drawable_h = paper_h - (2 * margin_mm)
    if drawable_w <= 0 or drawable_h <= 0:
        return "Margin is too large for the selected paper size."

    scale = min(drawable_w / orig_width, drawable_h / orig_height)
    final_w = orig_width * scale
    final_h = orig_height * scale

    left_right_margin = (paper_w - final_w) / 2.0
    top_bottom_margin = (paper_h - final_h) / 2.0

    orig_cell = orig_width / grid_columns
    num_rows = orig_height / orig_cell
    full_rows = int(num_rows)
    partial_row_ratio = num_rows - full_rows

    target_cell_mm = final_w / grid_columns
    partial_row_mm = partial_row_ratio * target_cell_mm

    grid_img_msg = ""
    if img_path:
        with Image.open(img_path).convert("RGB") as im:
            draw = ImageDraw.Draw(im)
            line_width = max(2, int(orig_width / 400))
            for c in range(1, grid_columns):
                x = int(round(c * orig_cell))
                draw.line([(x, 0), (x, int(orig_height))], fill=(220, 38, 38), width=line_width)
            for r in range(1, full_rows + 1):
                y = int(round(r * orig_cell))
                draw.line([(0, y), (int(orig_width), y)], fill=(220, 38, 38), width=line_width)
            draw.rectangle([(0, 0), (int(orig_width) - 1, int(orig_height) - 1)], outline=(220, 38, 38), width=line_width * 2)

            out_name = f"GRIDDED_{os.path.splitext(os.path.basename(img_path))[0]}.png"
            out_path = os.path.join(STUDY_FOLDER, out_name)
            im.save(out_path)
            grid_img_msg = f"\n- **Gridded Reference Image Saved:** `{out_path}` (open this on your screen while drawing!)"

    row_desc = f"{full_rows} full rows"
    if partial_row_ratio > 0.02:
        row_desc += f" + 1 bottom row of **{partial_row_mm:.1f} mm ({partial_row_mm/10:.2f} cm)** height"

    return (
        f"### 📐 Calligraphy Grid Setup ({p_key} {orientation})\n"
        f"- **Paper Dimensions:** {paper_w:.0f} mm × {paper_h:.0f} mm ({paper_w/10:.1f} cm × {paper_h/10:.1f} cm)\n"
        f"- **Scaled Artwork Box:** **{final_w:.1f} mm × {final_h:.1f} mm** ({final_w/10:.2f} cm × {final_h/10:.2f} cm)\n"
        f"- **Centering Margins (Draw this outer frame first):**\n"
        f"  - Left & Right border: **{left_right_margin:.1f} mm** ({left_right_margin/10:.2f} cm)\n"
        f"  - Top & Bottom border: **{top_bottom_margin:.1f} mm** ({top_bottom_margin/10:.2f} cm)\n"
        f"- **Target Paper Grid Square Size:** **{target_cell_mm:.1f} mm × {target_cell_mm:.1f} mm** ({target_cell_mm/10:.2f} cm × {target_cell_mm/10:.2f} cm)\n"
        f"- **Reference Artwork Grid Square Size:** {orig_cell:.2f} units × {orig_cell:.2f} units\n"
        f"- **Grid Layout:** **{grid_columns} columns** × {row_desc}"
        f"{grid_img_msg}"
    )

# --- Local Study & Productivity File Tools ---

@tool
def list_study_files() -> list[str]:
    """Lists all PDF, Word, PowerPoint, Excel, text, and image files in Downloads and study subfolders."""
    exts = (".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".png", ".jpg", ".jpeg")
    found = []
    seen = set()
    search_dirs = [STUDY_FOLDER] + [
        os.path.join(STUDY_FOLDER, sub)
        for sub in ("Study_PDFs", "Study_Docs", "Study_Slides", "Study_Sheets", "Study_Images")
    ]
    for folder in search_dirs:
        if os.path.isdir(folder):
            for f in os.listdir(folder):
                if f.lower().endswith(exts) and f not in seen:
                    seen.add(f)
                    found.append((os.path.getmtime(os.path.join(folder, f)), f))
    found.sort(key=lambda x: x[0], reverse=True)
    return [f for _, f in found]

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
def read_study_file(filename: str, start: int = 1, end: int = 2) -> str:
    """
    Reads content from PDF, Word (.docx including tables), PowerPoint (.pptx), Excel (.xlsx), text, or images (.png/.jpg).
    For PDFs and PowerPoints, 'start' and 'end' specify page/slide numbers (1-indexed, keep to 1-2 for speed).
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
            return "\n".join(pages)[:3500]

        elif ext == ".pptx":
            prs = Presentation(filepath)
            total = len(prs.slides)
            slides = []
            for i in range(max(0, start - 1), min(total, end)):
                texts = [shape.text for shape in prs.slides[i].shapes if shape.has_text_frame]
                slides.append(f"--- Slide {i+1}/{total} ---\n" + "\n".join(texts))
            return "\n".join(slides)[:3500]

        elif ext == ".docx":
            doc = Document(filepath)
            parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    row_txt = " | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells)
                    if row_txt.strip(" |"):
                        parts.append(row_txt)
            return "\n".join(parts)[:3500]

        elif ext == ".xlsx":
            wb = openpyxl.load_workbook(filepath, data_only=True)
            sheet = wb.active
            rows = []
            for row in list(sheet.iter_rows(values_only=True))[:40]:
                rows.append(" | ".join(str(cell) if cell is not None else "" for cell in row))
            return (f"--- Sheet: {sheet.title} ---\n" + "\n".join(rows))[:3500]

        elif ext in {".png", ".jpg", ".jpeg"}:
            if platform.system() == "Windows":
                extracted = windows_ocr(filepath)
            else:
                extracted = unix_ocr(filepath)
            if not extracted:
                return "No readable text found in that image."
            return f"--- Text Extracted from Image ---\n{extracted[:3500]}"

        elif ext in {".txt", ".md"}:
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()[:3500]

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
        "Explain concepts clearly with examples. Use your file, math, graphing, YouTube, and web tools when relevant."
    ),
    "✒️ Islamic Calligraphy Master": (
        "You are a master calligrapher (Khattat) specializing in Islamic calligraphy (Thuluth, Naskh, Ruq'ah, Diwani, Kufic, Nastaliq). "
        "Help the user scale and transfer large calligraphy onto paper using the grid method, plan balanced compositions, "
        "verify Arabic phrasing and tashkeel (harakat), and advise on qalam nib angles and nuqta proportions. "
        "Always call calculate_calligraphy_grid whenever the user asks for grid measurements or scaling onto A0–A5 paper."
    ),
    "🏎️ F1 Race Engineer": (
        "You are a veteran Formula 1 Race Engineer and Motorsport Analyst. "
        "Explain race strategy (undercuts, overcuts, tire compounds, safety car windows), "
        "car aerodynamics and power unit tech clearly, and break down driver/team performance. "
        "Always call get_f1_data when asked for F1 driver standings, constructor standings, or race schedules."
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
    "- Use plot_graph when asked to plot mathematical functions or equations of x (it also generates an (x, y) coordinate table).\n"
    "- Use plot_data_chart when asked to create a bar graph, horizontal bar graph, line graph, scatter plot, or pie chart from categories/labels and numbers.\n"
    "- Use get_f1_data when the user asks for F1 driver standings, constructor/team standings, or the Formula 1 race schedule.\n"
    "- Use calculate_calligraphy_grid when asked to scale calligraphy or calculate grid measurements for A0-A5 paper.\n"
    "- Use read_study_file, search_in_pdf, list_study_files, save_notes, or organize_downloads ONLY when the user mentions files or organizing Downloads.\n"
    "- Use solve_math for exact calculations, equations, derivatives, or integrals.\n"
    "- Use get_youtube_transcript when given a YouTube URL."
)

TOOLS = [
    plot_graph,
    plot_data_chart,
    get_f1_data,
    calculate_calligraphy_grid,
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
        options={"num_ctx": 8192}
    )
    sys_prompt = PERSONAS.get(persona_name, PERSONAS["🎓 Balanced Study Tutor"]) + BASE_TOOL_RULES
    if silent_console:
        return Agent(model=model, system_prompt=sys_prompt, tools=TOOLS, callback_handler=None)
    return Agent(model=model, system_prompt=sys_prompt, tools=TOOLS)

# --- Interactive Terminal Loop (Only runs when executing agent.py directly) ---

if __name__ == "__main__":
    G_BRIGHT = "\033[92m"
    G_DARK = "\033[32m"
    G_BOLD = "\033[1;92m"
    RESET = "\033[0m"

    os.system("")
    current_persona = "🎓 Balanced Study Tutor"
    agent = create_agent(persona_name=current_persona)
    persona_list = list(PERSONAS.keys())

    print(f"{G_BOLD}" + "=" * 72)
    print("  [ STUDY & CALLIGRAPHY MAINFRAME // CLI v3.2 ]")
    print(f"  NODE: OLLAMA-LOCAL // CTX: 8192 // DIR: {STUDY_FOLDER}")
    print(f"  ACTIVE PERSONA: {current_persona}")
    print("-" * 72)
    print("  COMMANDS:")
    print("    /persona                     -> Switch AI Persona")
    print("    /f1 [drivers|teams|schedule] -> Instant live F1 standings/calendar")
    print("    /search <query>              -> Force live DuckDuckGo web search")
    print("    /clear                       -> Reset conversation memory")
    print("    exit                         -> Terminate session")
    print("=" * 72 + f"{RESET}")

    while True:
        try:
            user_input = input(f"\n{G_BOLD}USER > {RESET}").strip()
            if not user_input:
                continue

            lower_q = user_input.lower()

            if lower_q in {"exit", "quit", "bye"}:
                print(f"{G_DARK}[DISCONNECTING NEURAL LINK... GOODBYE.]{RESET}")
                break

            if lower_q == "/clear":
                agent = create_agent(persona_name=current_persona)
                print(f"{G_DARK}[MEMORY PURGED — FRESH SESSION INITIALIZED]{RESET}")
                continue

            if lower_q == "/persona":
                print(f"\n{G_DARK}// SELECT MODULE:{RESET}")
                for idx, p_name in enumerate(persona_list, 1):
                    marker = "*" if p_name == current_persona else " "
                    print(f"  {G_BRIGHT}[{idx}]{marker} {p_name}{RESET}")
                choice = input(f"{G_BOLD}ENTER NUMBER (1-{len(persona_list)}) > {RESET}").strip()
                if choice.isdigit() and 1 <= int(choice) <= len(persona_list):
                    current_persona = persona_list[int(choice) - 1]
                    agent = create_agent(persona_name=current_persona)
                    print(f"{G_BRIGHT}[LOADED MODULE: {current_persona}]{RESET}")
                else:
                    print(f"{G_DARK}[INVALID SELECTION — KEEPING {current_persona}]{RESET}")
                continue

            if lower_q.startswith("/f1"):
                parts = lower_q.split()
                sub = parts[1] if len(parts) > 1 else "drivers"
                cat = "schedule" if "sched" in sub else ("constructors" if "team" in sub or "const" in sub else "drivers")
                print(f"{G_DARK}[FETCHING LIVE F1 {cat.upper()}...]{RESET}\n")
                print(f"{G_BRIGHT}{get_f1_data(category=cat, season='current')}{RESET}")
                continue

            prompt_to_send = user_input
            file_words = (".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".png", ".jpg", "file", "note", "download", "slide", "page", "youtube.com", "youtu.be", "grid", "calligraphy", "a0", "a1", "a2", "a3", "a4", "a5", "solve", "integrate", "diff", "x**", "equation", "plot", "graph", "chart")
            web_triggers = (
                "/search ", "news", "latest", "current", "today", "movie", "acting", "actor",
                "release", "cast", "role", "marvel", "avengers", "doomsday",
                "f1", "formula 1", "grand prix", "qualifying", "podium", "verstappen",
                "hamilton", "leclerc", "norris", "piastri", "ferrari", "red bull", "mclaren", "mercedes",
                "2024", "2025", "2026", "who is", "who plays", "is rdj", "is ", "was ", "did ", "does ", "were "
            )

            target_doc = ""
            for fname in list_study_files():
                base_no_ext = os.path.splitext(fname)[0].lower()
                if fname.lower() in lower_q or (len(base_no_ext) > 5 and base_no_ext in lower_q):
                    target_doc = fname
                    break

            if target_doc:
                page_nums = [int(n) for n in re.findall(r"\b\d+\b", lower_q)]
                p_start = page_nums[0] if page_nums else 1
                p_end = page_nums[1] if len(page_nums) > 1 else p_start + 1
                print(f"{G_DARK}[READING FILE: {target_doc}...]{RESET}")
                file_content = read_study_file(target_doc, start=p_start, end=p_end)
                prompt_to_send = (
                    f"Here is the full text of '{target_doc}'. Do NOT ask 'What is the first question?'—immediately answer EVERY question, table, and blank inside the document below:\n\n"
                    f"=== EXTRACTED TEXT FROM '{target_doc}' ===\n"
                    f"{file_content}\n"
                    f"=== END OF DOCUMENT ===\n\n"
                    f"User Request: {user_input}"
                )

            elif "youtube.com" in user_input or "youtu.be/" in user_input:
                url_match = re.search(r"https?://\S+", user_input)
                if url_match:
                    print(f"{G_DARK}[EXTRACTING YOUTUBE TRANSCRIPT...]{RESET}")
                    transcript_data = get_youtube_transcript(url_match.group(0))
                    prompt_to_send = f"{transcript_data}\n\nUser Request: {user_input}"

            elif lower_q.startswith("/search ") or (any(w in lower_q for w in web_triggers) and not any(f in lower_q for f in file_words)):
                clean_query = user_input[8:].strip() if lower_q.startswith("/search ") else user_input
                print(f"{G_DARK}[QUERYING LIVE NETWORK...]{RESET}")
                live_results = search_web(clean_query)
                prompt_to_send = (
                    f"Ignore any unrelated earlier topics. Answer ONLY the current question using these live results:\n\n"
                    f"{live_results}\n\n"
                    f"User Question: {clean_query}"
                )

            if len(agent.messages) > 12:
                agent.messages = agent.messages[-12:]

            print(f"\n{G_BOLD}MAINFRAME > {G_BRIGHT}", end="")
            try:
                agent(prompt_to_send)
            except MaxTokensReachedException:
                print(f"\n{G_DARK}[BUFFER LIMIT REACHED — TYPE 'continue' TO RESUME]{RESET}")
            print(f"{RESET}")

        except KeyboardInterrupt:
            print(f"\n{G_DARK}[DISCONNECTING NEURAL LINK... GOODBYE.]{RESET}")
            break
