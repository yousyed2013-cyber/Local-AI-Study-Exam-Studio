import io
import os
import re
import json
import asyncio
from datetime import datetime
from PIL import Image, ImageDraw
import chess
import streamlit as st
import streamlit.components.v1 as components
from strands.types.exceptions import MaxTokensReachedException
from agent import (
    STUDY_FOLDER,
    LATEST_GRAPH_PATH,
    PERSONAS,
    create_agent,
    search_web,
    get_f1_data,
    get_youtube_transcript,
    organize_downloads,
    list_study_files,
    read_study_file,
    calculate_calligraphy_grid,
    plot_graph,
    plot_data_chart,
)
from chess_engine import (
    evaluate_board,
    choose_best_move,
)

HISTORY_DIR = "chat_history"
os.makedirs(HISTORY_DIR, exist_ok=True)

DEFAULT_GREETING = [
    {"role": "assistant", "content": "> SYSTEM ONLINE. Neural link established. Ready for study, graphs, chess, F1 telemetry, or calligraphy grid operations."}
]

UNICODE_PIECES = {
    "P": "♙", "N": "♘", "B": "♗", "R": "♖", "Q": "♕", "K": "♔",
    "p": "♟", "n": "♞", "b": "♝", "r": "♜", "q": "♛", "k": "♚",
}

def format_latex(text: str) -> str:
    """Converts \\[...\\] and \\(...\\) into $$...$$ and $...$ so Streamlit renders all math cleanly."""
    text = re.sub(r"\\\[(.*?)\\\]", r"$$\1$$", text, flags=re.DOTALL)
    text = re.sub(r"\\\((.*?)\\\)", r"$\1$", text, flags=re.DOTALL)
    return text

def get_session_path(session_id: str) -> str:
    return os.path.join(HISTORY_DIR, f"{session_id}.json")

def auto_save_session(session_id: str, title: str, messages: list[dict]) -> None:
    data = {
        "id": session_id,
        "title": title,
        "updated_at": datetime.now().isoformat(),
        "messages": messages,
    }
    with open(get_session_path(session_id), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def list_all_sessions() -> list[dict]:
    sessions = []
    for fname in os.listdir(HISTORY_DIR):
        if fname.endswith(".json"):
            fpath = os.path.join(HISTORY_DIR, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    sessions.append({"id": fname[:-5], "title": fname[:-5], "messages": data, "mtime": os.path.getmtime(fpath)})
                else:
                    sessions.append({
                        "id": data.get("id", fname[:-5]),
                        "title": data.get("title", fname[:-5]),
                        "messages": data.get("messages", DEFAULT_GREETING),
                        "mtime": os.path.getmtime(fpath),
                    })
            except Exception:
                continue
    sessions.sort(key=lambda x: x["mtime"], reverse=True)
    return sessions

def start_new_session(persona: str) -> None:
    st.session_state.session_id = datetime.now().strftime("chat_%Y%m%d_%H%M%S")
    st.session_state.session_title = "session_init"
    st.session_state.messages = list(DEFAULT_GREETING)
    st.session_state.agent = create_agent(persona_name=persona, silent_console=True)

def export_markdown(title: str, messages: list[dict]) -> str:
    lines = [f"# {title}\n"]
    for m in messages:
        role = "**USER >**" if m["role"] == "user" else "**MAINFRAME >**"
        lines.append(f"{role}\n{m['content']}\n\n---\n")
    return "\n".join(lines)

def stream_agent_to_ui(agent, prompt: str, placeholder) -> tuple[str, list[str]]:
    """Streams Strands async token events live into a Streamlit markdown placeholder and tracks executed tools."""
    async def _run():
        full_reply = ""
        used_tools = []
        try:
            async for event in agent.stream_async(prompt):
                if "data" in event:
                    full_reply += event["data"]
                    placeholder.markdown(format_latex(full_reply) + "█")
                elif "current_tool_use" in event and event["current_tool_use"].get("name"):
                    tool_name = event["current_tool_use"]["name"]
                    if tool_name not in used_tools:
                        used_tools.append(tool_name)
                    placeholder.markdown(format_latex(full_reply) + f"\n\n*[EXECUTING MODULE: `{tool_name}`...]*")
        except MaxTokensReachedException:
            full_reply += "\n\n*[BUFFER LIMIT REACHED — TYPE `continue` TO RESUME]*"
        formatted = format_latex(full_reply)
        placeholder.markdown(formatted)
        return formatted, used_tools

    return asyncio.run(_run())

def draw_labeled_grid(image_obj: Image.Image, cols: int, line_color=(0, 255, 65)) -> Image.Image:
    """Draws square grid lines plus column numbers (1, 2...) and row letters (A, B...) onto an image."""
    im = image_obj.convert("RGB").copy()
    w, h = im.size
    cell = w / cols
    rows = int(h / cell)
    draw = ImageDraw.Draw(im)
    lw = max(2, int(w / 400))

    for c in range(1, cols):
        x = int(round(c * cell))
        draw.line([(x, 0), (x, h)], fill=line_color, width=lw)
    for r in range(1, rows + 1):
        y = int(round(r * cell))
        draw.line([(0, y), (w, y)], fill=line_color, width=lw)

    draw.rectangle([(0, 0), (w - 1, h - 1)], outline=line_color, width=lw * 2)

    for r in range(rows + 1):
        row_label = chr(65 + (r % 26)) if r < 26 else f"A{r-25}"
        for c in range(cols):
            x = int(c * cell) + lw * 3
            y = int(r * cell) + lw * 3
            if x < w - 15 and y < h - 15:
                draw.text((x, y), f"{row_label}{c+1}", fill=line_color)
    return im

def format_chess_pgn(board: chess.Board) -> str:
    """Formats the move stack into clean numbered chess notation (1. e4 e5 2. Nf3...)."""
    temp = chess.Board()
    tokens = []
    for idx, mv in enumerate(board.move_stack):
        if idx % 2 == 0:
            tokens.append(f"{idx // 2 + 1}. {temp.san(mv)}")
        else:
            tokens.append(temp.san(mv))
        temp.push(mv)
    return " ".join(tokens) if tokens else "*No moves played yet*"

# --- Page Config & Matrix Green Phosphor Terminal CSS ---
st.set_page_config(
    page_title="MATRIX // Local Study Terminal",
    page_icon="🟩",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject animated falling Matrix digital rain canvas into parent document background
components.html("""
<script>
(function() {
    const parentDoc = window.parent.document;
    if (parentDoc.getElementById('matrix-rain-canvas')) return;

    const canvas = parentDoc.createElement('canvas');
    canvas.id = 'matrix-rain-canvas';
    canvas.style.position = 'fixed';
    canvas.style.top = '0';
    canvas.style.left = '0';
    canvas.style.width = '100vw';
    canvas.style.height = '100vh';
    canvas.style.zIndex = '0';
    canvas.style.pointerEvents = 'none';
    canvas.style.opacity = '0.18';
    parentDoc.body.prepend(canvas);

    const ctx = canvas.getContext('2d');
    const chars = 'アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZابتثجحخدذرزسشصضطظعغفقكلمنهوي';
    const fontSize = 15;
    let columns = 0;
    let drops = [];

    function resize() {
        canvas.width = window.parent.innerWidth;
        canvas.height = window.parent.innerHeight;
        columns = Math.floor(canvas.width / fontSize);
        drops = Array(columns).fill(1).map(() => Math.floor(Math.random() * -50));
    }
    resize();
    window.parent.addEventListener('resize', resize);

    function draw() {
        ctx.fillStyle = 'rgba(5, 8, 5, 0.08)';
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        ctx.fillStyle = '#00FF41';
        ctx.font = fontSize + 'px monospace';

        for (let i = 0; i < drops.length; i++) {
            const text = chars.charAt(Math.floor(Math.random() * chars.length));
            ctx.fillText(text, i * fontSize, drops[i] * fontSize);

            if (drops[i] * fontSize > canvas.height && Math.random() > 0.975) {
                drops[i] = 0;
            }
            drops[i]++;
        }
    }
    setInterval(draw, 50);
})();
</script>
""", height=0, width=0)

st.markdown("""
<style>
    @import url('https://googleapis.com');

    /* Make main app containers transparent so falling rain shows behind them */
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
        background: transparent !important;
    }

    /* Hide only Deploy button & footer while keeping sidebar toggle button visible & clickable */
    #MainMenu {visibility: hidden;}
    [data-testid="stAppDeployButton"] {display: none;}
    header[data-testid="stHeader"] {
        background: transparent !important;
        z-index: 9998 !important;
    }
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapseButton"] {
        visibility: visible !important;
        display: flex !important;
        color: #00FF41 !important;
        z-index: 10000 !important;
    }
    footer {visibility: hidden;}

    /* Subtle CRT scanline overlay across the screen */
    .stApp::before {
        content: " ";
        display: block;
        position: fixed;
        top: 0; left: 0; bottom: 0; right: 0;
        background: linear-gradient(rgba(18, 16, 16, 0) 50%, rgba(0, 255, 65, 0.025) 50%);
        background-size: 100% 4px;
        z-index: 9999;
        pointer-events: none;
    }

    html, body, [class*="css"], button, input, textarea, select {
        font-family: 'JetBrains Mono', 'Amiri', monospace !important;
        letter-spacing: -0.01em;
    }

    /* Centered terminal viewport with generous top clearance */
    .block-container {
        max-width: 980px;
        padding-top: 3.8rem !important;
        padding-bottom: 6rem;
        position: relative;
        z-index: 1;
    }

    /* Matrix Terminal Header Box */
    .matrix-header {
        border: 1px solid #00FF41;
        background-color: rgba(5, 8, 5, 0.85);
        box-shadow: 0 0 18px rgba(0, 255, 65, 0.18);
        border-radius: 4px;
        padding: 14px 20px;
        text-align: center;
        margin-bottom: 1.4rem;
        backdrop-filter: blur(2px);
    }
    .matrix-header h1 {
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 1.55rem;
        line-height: 1.3;
        color: #00FF41;
        text-shadow: 0 0 10px rgba(0, 255, 65, 0.65);
        letter-spacing: 0.04em;
        margin-bottom: 0.3rem;
        text-transform: uppercase;
    }
    .matrix-header p {
        color: #008F11;
        font-size: 0.78rem;
        margin: 0;
        letter-spacing: 0.05em;
    }

    /* Sidebar terminal border & phosphor styling */
    [data-testid="stSidebar"] {
        background-color: rgba(7, 13, 7, 0.94) !important;
        border-right: 1px solid #005A14;
        z-index: 9997 !important;
    }
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] label, [data-testid="stSidebar"] span {
        color: #00FF41 !important;
        font-size: 0.83rem !important;
    }

    /* Chat messages: dark translucent cards so text stays crisp over rain */
    [data-testid="stChatMessage"] {
        background-color: rgba(5, 10, 5, 0.84);
        border-left: 2px solid #008F11;
        border-radius: 2px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
    }
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
        background-color: rgba(10, 26, 12, 0.88);
        border: 1px solid #008F11;
        border-left: 3px solid #00FF41;
        border-radius: 4px;
        padding: 0.85rem 1.1rem;
        margin: 0.5rem 0;
    }

    /* Body prose & tables inside chat */
    [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li, [data-testid="stMarkdownContainer"] p {
        font-size: 0.90rem;
        line-height: 1.65;
        color: #B8FFC6;
    }
    [data-testid="stChatMessage"] strong, [data-testid="stMarkdownContainer"] strong {
        color: #00FF41;
        text-shadow: 0 0 6px rgba(0, 255, 65, 0.35);
    }

    /* Code blocks inside chat */
    [data-testid="stChatMessage"] code, pre {
        background-color: #030603 !important;
        border: 1px solid #005A14 !important;
        color: #00FF41 !important;
        font-size: 0.84rem;
    }

    /* Terminal Tabs */
    .stTabs [data-baseweb="tab-list"] {
        justify-content: center;
        gap: 6px;
        border-bottom: 1px solid #005A14;
        padding-bottom: 6px;
        margin-bottom: 1.2rem;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: rgba(7, 13, 7, 0.85);
        border: 1px solid #00440F;
        border-radius: 3px;
        padding: 6px 10px;
        font-size: 0.78rem;
        font-weight: 600;
        color: #008F11;
        text-transform: uppercase;
    }
    .stTabs [aria-selected="true"] {
        background-color: rgba(0, 255, 65, 0.16) !important;
        border-color: #00FF41 !important;
        color: #00FF41 !important;
        box-shadow: 0 0 10px rgba(0, 255, 65, 0.25);
    }

    /* Sharp Glowing Terminal Buttons */
    .stButton > button, .stDownloadButton > button {
        background-color: rgba(7, 13, 7, 0.9) !important;
        color: #00FF41 !important;
        border-radius: 3px !important;
        font-weight: 600;
        font-size: 0.82rem;
        padding: 0.45rem 0.8rem;
        border: 1px solid #008F11 !important;
        text-transform: uppercase;
        transition: all 0.15s ease;
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
        border-color: #00FF41 !important;
        background-color: rgba(0, 255, 65, 0.18) !important;
        box-shadow: 0 0 12px rgba(0, 255, 65, 0.35);
    }

    /* Native 8x8 Chessboard Square Styling */
    .chess-grid [data-testid="stHorizontalBlock"] {
        gap: 2px !important;
        margin-bottom: 2px !important;
    }
    .chess-grid [data-testid="column"] {
        padding: 0 !important;
    }
    .chess-grid .stButton > button {
        width: 100% !important;
        height: 48px !important;
        min-height: 48px !important;
        padding: 0 !important;
        font-size: 1.55rem !important;
        line-height: 1 !important;
        border-radius: 2px !important;
        text-transform: none !important;
    }
    /* Primary buttons on chess grid = highlighted selected/legal target squares */
    .chess-grid .stButton > button[kind="primary"] {
        background-color: rgba(0, 255, 65, 0.28) !important;
        border: 2px solid #00FF41 !important;
        box-shadow: 0 0 10px rgba(0, 255, 65, 0.45) !important;
    }

    /* Inputs & Selectboxes */
    input, textarea, [data-baseweb="select"] > div {
        background-color: rgba(7, 13, 7, 0.92) !important;
        border-color: #005A14 !important;
        color: #00FF41 !important;
        border-radius: 3px !important;
    }

    /* Center & style the pinned bottom chat input bar */
    [data-testid="stBottom"] {
        background: transparent !important;
    }
    [data-testid="stBottom"] > div {
        max-width: 980px;
        margin: 0 auto;
    }
    [data-testid="stChatInput"] {
        border: 1px solid #00FF41 !important;
        box-shadow: 0 0 14px rgba(0, 255, 65, 0.25);
        border-radius: 4px !important;
        background-color: rgba(5, 8, 5, 0.94) !important;
    }
</style>
<div class="matrix-header">
    <h1>[ STUDY & CALLIGRAPHY MAINFRAME // v3.3 ]</h1>
    <p>NODE: OLLAMA-LOCAL // CTX: 8192 // CHESS-ENGINE // GRAPH-PLOTTER // F1-TELEMETRY</p>
</div>
""", unsafe_allow_html=True)

# --- Initialize Session State ---
if "persona" not in st.session_state:
    st.session_state.persona = "🎓 Balanced Study Tutor"

if "active_file" not in st.session_state:
    st.session_state.active_file = ""

if "flashcards" not in st.session_state:
    st.session_state.flashcards = []
    st.session_state.card_idx = 0
    st.session_state.show_answer = False

if "chess_board" not in st.session_state:
    st.session_state.chess_board = chess.Board()
    st.session_state.chess_color = "white"
    st.session_state.chess_depth = 2
    st.session_state.chess_selected_sq = None
    st.session_state.chess_ai_analysis = ""

if "session_id" not in st.session_state:
    existing = list_all_sessions()
    if existing:
        latest = existing[0]
        st.session_state.session_id = latest["id"]
        st.session_state.session_title = latest["title"]
        st.session_state.messages = latest["messages"]
        st.session_state.agent = create_agent(persona_name=st.session_state.persona, silent_console=True)
        if len(latest["messages"]) > 1:
            recent = "\n".join(f"{m['role']}: {m['content']}" for m in latest["messages"][-6:])
            st.session_state.agent.messages.append({
                "role": "user",
                "content": [{"text": f"Previous conversation context:\n{recent}"}]
            })
    else:
        start_new_session(st.session_state.persona)

# --- Sidebar ---
with st.sidebar:
    if st.button("[ + NEW SESSION ]", use_container_width=True):
        start_new_session(st.session_state.persona)
        st.rerun()

    st.divider()
    st.caption("// ACTIVE PERSONA")
    chosen_persona = st.selectbox(
        "Persona",
        list(PERSONAS.keys()),
        index=list(PERSONAS.keys()).index(st.session_state.persona),
        label_visibility="collapsed",
    )
    if chosen_persona != st.session_state.persona:
        st.session_state.persona = chosen_persona
        old_msgs = list(st.session_state.agent.messages)
        st.session_state.agent = create_agent(persona_name=chosen_persona, silent_console=True)
        st.session_state.agent.messages = old_msgs
        st.toast(f"Loaded module: {chosen_persona}")

    st.divider()
    st.caption("// MEMORY LOGS")
    new_title = st.text_input("Chat title", value=st.session_state.session_title, label_visibility="collapsed")
    if new_title.strip() and new_title != st.session_state.session_title:
        st.session_state.session_title = new_title.strip()
        if len(st.session_state.messages) > 1:
            auto_save_session(st.session_state.session_id, st.session_state.session_title, st.session_state.messages)

    saved_sessions = list_all_sessions()
    if saved_sessions:
        session_map = {f"{s['title']} ({s['id'][-6:]})": s for s in saved_sessions}
        labels = list(session_map.keys())
        current_label = next(
            (lbl for lbl, s in session_map.items() if s["id"] == st.session_state.session_id),
            labels[0]
        )
        chosen_label = st.selectbox("History", labels, index=labels.index(current_label), label_visibility="collapsed")
        chosen_session = session_map[chosen_label]

        col1, col2 = st.columns(2)
        with col1:
            if st.button("LOAD", use_container_width=True) and chosen_session["id"] != st.session_state.session_id:
                st.session_state.session_id = chosen_session["id"]
                st.session_state.session_title = chosen_session["title"]
                st.session_state.messages = chosen_session["messages"]
                st.session_state.agent = create_agent(persona_name=st.session_state.persona, silent_console=True)
                if len(chosen_session["messages"]) > 1:
                    recent = "\n".join(f"{m['role']}: {m['content']}" for m in chosen_session["messages"][-6:])
                    st.session_state.agent.messages.append({
                        "role": "user",
                        "content": [{"text": f"Previous conversation context:\n{recent}"}]
                    })
                st.rerun()
        with col2:
            if st.button("PURGE", use_container_width=True):
                target_path = get_session_path(chosen_session["id"])
                if os.path.exists(target_path):
                    os.remove(target_path)
                if chosen_session["id"] == st.session_state.session_id:
                    start_new_session(st.session_state.persona)
                st.rerun()

    st.download_button(
        label="DUMP LOG (.MD)",
        data=export_markdown(st.session_state.session_title, st.session_state.messages),
        file_name=f"{re.sub(r'[^a-zA-Z0-9_-]', '_', st.session_state.session_title)}.md",
        mime="text/markdown",
        use_container_width=True,
    )

    st.divider()
    st.caption("// DATA INGESTION & SYS")
    uploaded_file = st.file_uploader(
        "Upload document or image",
        type=["pdf", "docx", "pptx", "xlsx", "txt", "md", "png", "jpg", "jpeg"],
        label_visibility="collapsed",
    )
    if uploaded_file is not None:
        save_path = os.path.join(STUDY_FOLDER, uploaded_file.name)
        with open(save_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        st.session_state.active_file = uploaded_file.name
        st.success(f"MOUNTED: `{uploaded_file.name}`")

    force_web = st.checkbox("FORCE NET UPLINK", value=False)
    if st.button("SORT DOWNLOADS", use_container_width=True):
        st.toast(organize_downloads())

# --- Main Tabs ---
tab_chat, tab_flash, tab_callig, tab_f1, tab_graph, tab_chess = st.tabs([
    "01_TERMINAL",
    "02_FLASHCARDS",
    "03_CALLIGRAPHY_GRID",
    "04_F1_TELEMETRY",
    "05_GRAPH_PLOTTER",
    "06_CHESS_MAINFRAME"
])

# ==================== TAB 1: CHAT HISTORY DISPLAY ====================
with tab_chat:
    available_files = list_study_files()
    pinned_file = st.selectbox(
        "MOUNTED FILE CONTEXT (AUTO-DETECT OR PICK FILE)",
        ["Auto-detect from prompt"] + available_files,
        index=0,
    )

    for msg in st.session_state.messages:
        avatar = "🟩" if msg["role"] == "assistant" else "👤"
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(format_latex(msg["content"]))

# ==================== TAB 2: FLASHCARDS ====================
with tab_flash:
    col_src, col_num = st.columns([3, 1])

    with col_src:
        study_files = list_study_files()
        source_mode = st.radio("DATA SOURCE", ["Topic", "File from Downloads"], horizontal=True)
        if source_mode == "Topic":
            topic_input = st.text_input("TOPIC", placeholder="e.g., Cellular Respiration, Big-O Notation, Quadratic Equations")
        else:
            selected_file = st.selectbox("SELECT FILE", study_files if study_files else ["No files found"])
            page_start = st.number_input("START PAGE / SLIDE", min_value=1, value=1)

    with col_num:
        num_cards = st.slider("CARDS", min_value=3, max_value=8, value=5)

    if st.button("COMPILE FLASHCARDS", use_container_width=True):
        with st.spinner("COMPILING MEMORY DECK..."):
            if source_mode == "Topic" and topic_input.strip():
                context_text = f"Topic: {topic_input.strip()}"
            elif source_mode == "File from Downloads" and study_files:
                context_text = read_study_file(selected_file, start=int(page_start), end=int(page_start) + 1)
            else:
                context_text = ""

            if context_text:
                flash_agent = create_agent(persona_name="📝 Strict Exam Grader", silent_console=True)
                prompt = (
                    f"Create {num_cards} concise study flashcards based on the material below.\n"
                    f"Format EVERY card strictly as:\n"
                    f"Q: <question>\n"
                    f"A: <short clear answer>\n\n"
                    f"Material:\n{context_text[:3500]}"
                )
                raw_output = str(flash_agent(prompt))
                pairs = re.findall(r"Q:\s*(.+?)\nA:\s*(.+?)(?=\nQ:|\Z)", raw_output, flags=re.DOTALL)
                if pairs:
                    st.session_state.flashcards = [{"q": format_latex(q.strip()), "a": format_latex(a.strip())} for q, a in pairs]
                    st.session_state.card_idx = 0
                    st.session_state.show_answer = False
                    st.rerun()
                else:
                    st.warning("PARSE ERROR — RETRY COMPILATION.")

    if st.session_state.flashcards:
        st.divider()
        cards = st.session_state.flashcards
        idx = st.session_state.card_idx % len(cards)
        current = cards[idx]

        st.caption(f"// RECORD {idx + 1} OF {len(cards)}")
        with st.container(border=True):
            st.markdown(f"#### > {current['q']}")
            if st.session_state.show_answer:
                st.divider()
                st.markdown(f"**OUTPUT:** {current['a']}")

        b1, b2, b3 = st.columns(3)
        with b1:
            if st.button("<< PREV", use_container_width=True):
                st.session_state.card_idx = (idx - 1) % len(cards)
                st.session_state.show_answer = False
                st.rerun()
        with b2:
            if st.button("[ DECRYPT ANSWER ]", use_container_width=True):
                st.session_state.show_answer = not st.session_state.show_answer
                st.rerun()
        with b3:
            if st.button("NEXT >>", use_container_width=True):
                st.session_state.card_idx = (idx + 1) % len(cards)
                st.session_state.show_answer = False
                st.rerun()

# ==================== TAB 3: CALLIGRAPHY GRID ====================
with tab_callig:
    input_mode = st.radio(
        "OPTICAL INPUT",
        ["Upload Calligraphy Image", "Enter Dimensions Manually"],
        horizontal=True
    )

    cal_image = None
    orig_w, orig_h = 100.0, 70.0

    if input_mode == "Upload Calligraphy Image":
        cal_upload = st.file_uploader("Upload reference image", type=["png", "jpg", "jpeg"], key="cal_uploader")
        if cal_upload is not None:
            cal_image = Image.open(cal_upload)
            orig_w, orig_h = float(cal_image.width), float(cal_image.height)
            st.caption(f"MATRIX RESOLUTION: {int(orig_w)} px × {int(orig_h)} px")
    else:
        dim_c1, dim_c2 = st.columns(2)
        with dim_c1:
            orig_w = st.number_input("ORIGINAL WIDTH (cm or units)", min_value=1.0, value=120.0, step=5.0)
        with dim_c2:
            orig_h = st.number_input("ORIGINAL HEIGHT (cm or units)", min_value=1.0, value=80.0, step=5.0)

    p_c1, p_c2, p_c3, p_c4 = st.columns(4)
    with p_c1:
        target_paper = st.selectbox("PAPER", ["A3", "A4", "A2", "A1", "A0", "A5"], index=0)
    with p_c2:
        num_cols = st.slider("COLUMNS", min_value=4, max_value=20, value=8)
    with p_c3:
        margin_val = st.number_input("MARGIN (mm)", min_value=0.0, max_value=60.0, value=15.0, step=5.0)
    with p_c4:
        grid_color_choice = st.selectbox("GRID COLOR", ["Matrix Green", "Red", "Blue", "Black", "White"])

    color_map = {
        "Matrix Green": (0, 255, 65),
        "Red": (220, 38, 38),
        "Blue": (37, 99, 235),
        "Black": (20, 20, 20),
        "White": (245, 245, 245),
    }

    if orig_w > 0 and orig_h > 0:
        st.divider()
        report = calculate_calligraphy_grid(
            paper_size=target_paper,
            orig_width=orig_w,
            orig_height=orig_h,
            grid_columns=int(num_cols),
            margin_mm=float(margin_val),
        )
        st.markdown(report)

        if cal_image is not None:
            gridded_preview = draw_labeled_grid(cal_image, int(num_cols), line_color=color_map[grid_color_choice])
            st.image(gridded_preview, caption="LABELED REFERENCE GRID (A1, A2, B1...)", use_container_width=True)

            buf = io.BytesIO()
            gridded_preview.save(buf, format="PNG")
            st.download_button(
                label="DOWNLOAD GRIDDED MATRIX (.PNG)",
                data=buf.getvalue(),
                file_name=f"calligraphy_grid_{target_paper}_{num_cols}cols.png",
                mime="image/png",
                use_container_width=True,
            )

# ==================== TAB 4: F1 LIVE HUB ====================
with tab_f1:
    f1_c1, f1_c2, f1_c3 = st.columns([2, 2, 1])
    with f1_c1:
        f1_season = st.selectbox("SEASON", ["current", "2026", "2025", "2024"], index=0)
    with f1_c2:
        auto_refresh = st.toggle("AUTO-SYNC (60s)", value=False)
    with f1_c3:
        manual_refresh = st.button("SYNC", use_container_width=True)

    refresh_interval = 60 if auto_refresh else None

    @st.fragment(run_every=refresh_interval)
    def render_f1_dashboard(season_choice: str):
        sub_drv, sub_con, sub_sch = st.tabs(["DRIVERS", "CONSTRUCTORS", "SCHEDULE"])

        with sub_drv:
            st.markdown(get_f1_data(category="drivers", season=season_choice))

        with sub_con:
            st.markdown(get_f1_data(category="constructors", season=season_choice))

        with sub_sch:
            st.markdown(get_f1_data(category="schedule", season=season_choice))

        st.caption(f"// TELEMETRY SYNCED: {datetime.now().strftime('%H:%M:%S')} // SOURCE: JOLPICA-F1")

    if manual_refresh:
        st.toast("SYNCING F1 TELEMETRY...")

    render_f1_dashboard(f1_season)

# ==================== TAB 5: MATRIX GRAPH & CHART PLOTTER ====================
with tab_graph:
    plot_mode = st.radio(
        "GRAPH ENGINE MODE",
        ["Math Equation Plotter (f(x) + Coordinate Table)", "Pictorial Charts (Bar / Line / Pie / Scatter)"],
        horizontal=True
    )

    if plot_mode == "Math Equation Plotter (f(x) + Coordinate Table)":
        eq_input = st.text_input(
            "EQUATION(S) IN TERMS OF x (COMMA-SEPARATED FOR MULTIPLE CURVES)",
            value="x**2 - 4, 2*x + 1"
        )
        r_c1, r_c2, r_c3, r_c4 = st.columns([1, 1, 1, 2])
        with r_c1:
            x_min_val = st.number_input("X MIN", value=-5.0, step=1.0)
        with r_c2:
            x_max_val = st.number_input("X MAX", value=5.0, step=1.0)
        with r_c3:
            step_val = st.number_input("TABLE STEP", min_value=0.1, value=1.0, step=0.5)
        with r_c4:
            fn_title = st.text_input("GRAPH TITLE", value="Quadratic & Linear Intersection")

        if st.button("PLOT EQUATION & COORDINATE TABLE", use_container_width=True):
            status_msg = plot_graph(
                expressions=eq_input,
                x_min=float(x_min_val),
                x_max=float(x_max_val),
                step=float(step_val),
                title=fn_title
            )
            if os.path.exists(LATEST_GRAPH_PATH) and "plotted" in status_msg:
                st.image(LATEST_GRAPH_PATH, use_container_width=True)
                st.markdown(status_msg)
                with open(LATEST_GRAPH_PATH, "rb") as img_f:
                    st.download_button(
                        label="DOWNLOAD FUNCTION GRAPH (.PNG)",
                        data=img_f.read(),
                        file_name="matrix_function_plot.png",
                        mime="image/png",
                        use_container_width=True
                    )
            else:
                st.warning(status_msg)

    else:
        g_c1, g_c2 = st.columns([1, 2])
        with g_c1:
            chart_choice = st.selectbox(
                "CHART TYPE",
                ["bar", "barh", "line", "scatter", "pie"],
                format_func=lambda k: {
                    "bar": "Bar Graph (Vertical)",
                    "barh": "Horizontal Bar Graph",
                    "line": "Line Graph",
                    "scatter": "Scatter Plot",
                    "pie": "Pie Chart"
                }[k]
            )
        with g_c2:
            chart_title = st.text_input("CHART TITLE", value="Distance vs Displacement by Journey")

        d_c1, d_c2 = st.columns(2)
        with d_c1:
            labels_str = st.text_input("LABELS / CATEGORIES (COMMA-SEPARATED)", value="Journey A, Journey B, Journey C, Journey D")
            x_axis_lbl = st.text_input("X-AXIS LABEL", value="Journey")
        with d_c2:
            values_str = st.text_input("NUMERIC VALUES (COMMA-SEPARATED)", value="5, 10, 13, 10")
            y_axis_lbl = st.text_input("Y-AXIS LABEL", value="Distance (m)")

        if st.button("RENDER PICTORIAL GRAPH", use_container_width=True):
            status_msg = plot_data_chart(
                chart_type=chart_choice,
                labels=labels_str,
                values=values_str,
                title=chart_title,
                x_label=x_axis_lbl,
                y_label=y_axis_lbl
            )
            if os.path.exists(LATEST_GRAPH_PATH) and "Generated" in status_msg:
                st.image(LATEST_GRAPH_PATH, use_container_width=True)
                with open(LATEST_GRAPH_PATH, "rb") as img_f:
                    st.download_button(
                        label="DOWNLOAD CHART (.PNG)",
                        data=img_f.read(),
                        file_name="matrix_chart.png",
                        mime="image/png",
                        use_container_width=True
                    )
            else:
                st.warning(status_msg)

# ==================== TAB 6: NATIVE CURSOR-CLICKABLE CHESS MAINFRAME ====================
def handle_chess_square_click(sq: int):
    b = st.session_state.chess_board
    p_bool = chess.WHITE if st.session_state.chess_color == "white" else chess.BLACK
    if b.is_game_over() or b.turn != p_bool:
        return

    sel = st.session_state.chess_selected_sq
    if sel is not None:
        chosen_move = None
        for mv in b.legal_moves:
            if mv.from_square == sel and mv.to_square == sq:
                chosen_move = mv
                if mv.promotion == chess.QUEEN:
                    break
        if chosen_move is not None:
            b.push(chosen_move)
            st.session_state.chess_selected_sq = None
            st.session_state.chess_ai_analysis = ""
            if not b.is_game_over():
                ai_mv, _ = choose_best_move(b, depth=st.session_state.chess_depth)
                if ai_mv:
                    b.push(ai_mv)
            return

    if sel == sq:
        st.session_state.chess_selected_sq = None
    else:
        piece = b.piece_at(sq)
        if piece is not None and piece.color == p_bool:
            st.session_state.chess_selected_sq = sq
        else:
            st.session_state.chess_selected_sq = None

with tab_chess:
    c_top1, c_top2, c_top3, c_top4 = st.columns([1.4, 1.4, 1, 1])
    with c_top1:
        chosen_side = st.selectbox(
            "PLAY AS",
            ["white", "black"],
            index=0 if st.session_state.chess_color == "white" else 1,
            format_func=lambda s: "Play as White" if s == "white" else "Play as Black"
        )
    with c_top2:
        diff_map = {"Novice (Depth 1)": 1, "Tactical (Depth 2)": 2, "Master (Depth 3)": 3}
        inv_diff = {1: "Novice (Depth 1)", 2: "Tactical (Depth 2)", 3: "Master (Depth 3)"}
        chosen_diff = st.selectbox(
            "ENGINE DEPTH",
            list(diff_map.keys()),
            index=list(diff_map.keys()).index(inv_diff[st.session_state.chess_depth])
        )
        st.session_state.chess_depth = diff_map[chosen_diff]
    with c_top3:
        st.write("")
        if st.button("NEW GAME", use_container_width=True):
            st.session_state.chess_board = chess.Board()
            st.session_state.chess_color = chosen_side
            st.session_state.chess_selected_sq = None
            st.session_state.chess_ai_analysis = ""
            if chosen_side == "black":
                ai_mv, _ = choose_best_move(st.session_state.chess_board, depth=st.session_state.chess_depth)
                if ai_mv:
                    st.session_state.chess_board.push(ai_mv)
            st.rerun()
    with c_top4:
        st.write("")
        if st.button("UNDO MOVE", use_container_width=True):
            b = st.session_state.chess_board
            if len(b.move_stack) >= 2:
                b.pop()
                b.pop()
            elif len(b.move_stack) == 1:
                b.pop()
            st.session_state.chess_selected_sq = None
            st.session_state.chess_ai_analysis = ""
            st.rerun()

    if chosen_side != st.session_state.chess_color:
        st.session_state.chess_color = chosen_side
        st.session_state.chess_board = chess.Board()
        st.session_state.chess_selected_sq = None
        st.session_state.chess_ai_analysis = ""
        if chosen_side == "black":
            ai_mv, _ = choose_best_move(st.session_state.chess_board, depth=st.session_state.chess_depth)
            if ai_mv:
                st.session_state.chess_board.push(ai_mv)
        st.rerun()

    board = st.session_state.chess_board
    sel_sq = st.session_state.chess_selected_sq
    legal_dests = {mv.to_square for mv in board.legal_moves if mv.from_square == sel_sq} if sel_sq is not None else set()
    last_mv = board.peek() if board.move_stack else None

    col_board, col_info = st.columns([1.3, 1])

    with col_board:
        st.caption("// CLICK YOUR PIECE -> CLICK A GLOWING TARGET SQUARE")
        st.markdown('<div class="chess-grid">', unsafe_allow_html=True)

        ranks_order = [7, 6, 5, 4, 3, 2, 1, 0] if st.session_state.chess_color == "white" else [0, 1, 2, 3, 4, 5, 6, 7]
        files_order = [0, 1, 2, 3, 4, 5, 6, 7] if st.session_state.chess_color == "white" else [7, 6, 5, 4, 3, 2, 1, 0]

        for r in ranks_order:
            cols = st.columns(8)
            for idx_c, f in enumerate(files_order):
                sq = chess.square(f, r)
                piece = board.piece_at(sq)
                is_light = (f + r) % 2 == 1

                if piece:
                    glyph = UNICODE_PIECES[piece.symbol()]
                elif sq in legal_dests:
                    glyph = "•"
                else:
                    glyph = "·" if is_light else " "

                is_highlighted = (
                    sq == sel_sq
                    or sq in legal_dests
                    or (last_mv is not None and sq in (last_mv.from_square, last_mv.to_square))
                )
                btn_type = "primary" if is_highlighted else "secondary"

                with cols[idx_c]:
                    st.button(
                        glyph,
                        key=f"sq_{sq}",
                        type=btn_type,
                        use_container_width=True,
                        on_click=handle_chess_square_click,
                        args=(sq,)
                    )

        st.markdown("</div>", unsafe_allow_html=True)

    with col_info:
        eval_cp = evaluate_board(board) / 100.0
        eval_str = f"+{eval_cp:.2f}" if eval_cp >= 0 else f"{eval_cp:.2f}"

        if board.is_checkmate():
            winner = "BLACK" if board.turn == chess.WHITE else "WHITE"
            status_banner = f"CHECKMATE — {winner} WINS"
        elif board.is_stalemate():
            status_banner = "DRAW — STALEMATE"
        elif board.is_insufficient_material():
            status_banner = "DRAW — INSUFFICIENT MATERIAL"
        elif board.is_check():
            turn_name = "WHITE" if board.turn == chess.WHITE else "BLACK"
            status_banner = f"CHECK! ({turn_name} TO MOVE)"
        else:
            turn_name = "WHITE" if board.turn == chess.WHITE else "BLACK"
            status_banner = f"{turn_name} TO MOVE"

        st.markdown(f"**STATUS:** `{status_banner}`")
        st.markdown(f"**ENGINE EVAL:** `{eval_str}` *(+ favors White, - favors Black)*")
        st.divider()

        st.caption("// PGN MOVE LOG")
        st.code(format_chess_pgn(board), language="text")

        if st.button("ANALYZE POSITION WITH AI TUTOR", use_container_width=True):
            with st.spinner("ANALYZING TACTICS..."):
                coach_agent = create_agent(persona_name="🎓 Balanced Study Tutor", silent_console=True)
                best_mv, _ = choose_best_move(board, depth=2)
                best_san = board.san(best_mv) if best_mv else "None"
                coach_prompt = (
                    f"Analyze this chess position concisely in 3 bullet points (key threats, piece activity, and plan):\n"
                    f"- FEN: {board.fen()}\n"
                    f"- Moves played: {format_chess_pgn(board)}\n"
                    f"- Engine Eval: {eval_str}\n"
                    f"- Engine Top Move: {best_san}"
                )
                st.session_state.chess_ai_analysis = format_latex(str(coach_agent(coach_prompt)))

        if st.session_state.chess_ai_analysis:
            st.markdown(st.session_state.chess_ai_analysis)

# ==================== PINNED BOTTOM CHAT INPUT (OUTSIDE TABS) ====================
if user_prompt := st.chat_input("> Enter command or query..."):
    if st.session_state.session_title == "session_init":
        st.session_state.session_title = user_prompt[:38].strip() + ("..." if len(user_prompt) > 38 else "")

    st.session_state.messages.append({"role": "user", "content": user_prompt})
    auto_save_session(st.session_state.session_id, st.session_state.session_title, st.session_state.messages)

    with tab_chat:
        with st.chat_message("user", avatar="👤"):
            st.markdown(user_prompt)

    prompt_to_send = user_prompt
    lower_q = user_prompt.lower()
    file_words = (".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".png", ".jpg", "file", "note", "download", "slide", "page", "grid", "calligraphy", "a0", "a1", "a2", "a3", "a4", "a5", "solve", "integrate", "diff", "x**", "equation", "plot", "graph", "chart")
    web_triggers = (
        "news", "latest", "current", "today", "movie", "acting", "actor",
        "release", "cast", "role", "marvel", "avengers", "doomsday",
        "f1", "formula 1", "grand prix", "qualifying", "podium", "verstappen",
        "hamilton", "leclerc", "norris", "piastri", "ferrari", "red bull", "mclaren", "mercedes",
        "2024", "2025", "2026", "who is", "who plays", "is rdj",
        "is ", "was ", "did ", "does ", "were "
    )

    target_doc = ""
    if pinned_file != "Auto-detect from prompt":
        target_doc = pinned_file

    if not target_doc:
        for fname in available_files:
            base_no_ext = os.path.splitext(fname)[0].lower()
            if fname.lower() in lower_q or (len(base_no_ext) > 5 and base_no_ext in lower_q):
                target_doc = fname
                break

    if not target_doc:
        stop_words = {"answer", "questions", "question", "file", "from", "downloads", "study", "docs", "read", "summarize", "explain", "what", "this", "help", "with"}
        prompt_tokens = set(re.findall(r"[a-z0-9]{4,}", lower_q)) - stop_words
        best_score = 0
        for fname in available_files:
            file_tokens = set(re.findall(r"[a-z0-9]{4,}", fname.lower()))
            overlap = len(prompt_tokens & file_tokens)
            if overlap >= 2 and overlap > best_score:
                best_score = overlap
                target_doc = fname

    if not target_doc and st.session_state.get("active_file") and any(
        k in lower_q for k in ("this file", "this pdf", "this doc", "this slide", "this image", "attached", "worksheet", "summarize", "read", "explain", "answer", "questions")
    ):
        target_doc = st.session_state.active_file

    if target_doc:
        page_nums = [int(n) for n in re.findall(r"\b\d+\b", lower_q)]
        p_start = page_nums[0] if page_nums else 1
        p_end = page_nums[1] if len(page_nums) > 1 else p_start + 1
        with st.status(f"READING FILE: {target_doc}...", expanded=False):
            file_content = read_study_file(target_doc, start=p_start, end=p_end)
            prompt_to_send = (
                f"Here is the full text of '{target_doc}'. Do NOT ask 'What is the first question?'—immediately answer EVERY question, table, and blank inside the document below:\n\n"
                f"=== EXTRACTED TEXT FROM '{target_doc}' ===\n"
                f"{file_content}\n"
                f"=== END OF DOCUMENT ===\n\n"
                f"User Request: {user_prompt}"
            )

    elif "youtube.com" in user_prompt or "youtu.be/" in user_prompt:
        url_match = re.search(r"https?://\S+", user_prompt)
        if url_match:
            with st.status("EXTRACTING YOUTUBE STREAM...", expanded=False):
                transcript_data = get_youtube_transcript(url_match.group(0))
                prompt_to_send = f"{transcript_data}\n\nUser Request: {user_prompt}"

    elif ("f1" in lower_q or "formula 1" in lower_q) and any(k in lower_q for k in ("standing", "standings", "table", "points", "schedule", "calendar", "races")):
        cat = "schedule" if any(k in lower_q for k in ("schedule", "calendar", "races")) else ("constructors" if any(k in lower_q for k in ("constructor", "team")) else "drivers")
        yr_match = re.search(r"\b(202[0-6])\b", lower_q)
        season_arg = yr_match.group(1) if yr_match else "current"
        with st.status("FETCHING F1 TELEMETRY...", expanded=False):
            f1_table = get_f1_data(category=cat, season=season_arg)
            prompt_to_send = (
                f"Present this live Formula 1 data clearly to the user:\n\n"
                f"{f1_table}\n\n"
                f"User Question: {user_prompt}"
            )

    elif force_web or (any(w in lower_q for w in web_triggers) and not any(f in lower_q for f in file_words)):
        with st.status("QUERYING LIVE NETWORK...", expanded=False):
            live_results = search_web(user_prompt)
            prompt_to_send = (
                f"Ignore any unrelated earlier topics. Answer ONLY the current question below using these live web search results:\n\n"
                f"{live_results}\n\n"
                f"Current Question: {user_prompt}"
            )

    if len(st.session_state.agent.messages) > 12:
        st.session_state.agent.messages = st.session_state.agent.messages[-12:]

    with tab_chat:
        with st.chat_message("assistant", avatar="🟩"):
            stream_placeholder = st.empty()
            reply_text, used_tools = stream_agent_to_ui(st.session_state.agent, prompt_to_send, stream_placeholder)
            if any(t in used_tools for t in ("plot_graph", "plot_data_chart")) and os.path.exists(LATEST_GRAPH_PATH):
                st.image(LATEST_GRAPH_PATH, use_container_width=True)

    st.session_state.messages.append({"role": "assistant", "content": reply_text})
    auto_save_session(st.session_state.session_id, st.session_state.session_title, st.session_state.messages)
