import io
import os
import re
import json
import asyncio
from datetime import datetime
from PIL import Image, ImageDraw
import streamlit as st
from strands.types.exceptions import MaxTokensReachedException
from agent import (
    STUDY_FOLDER,
    PERSONAS,
    create_agent,
    search_web,
    get_f1_data,
    get_youtube_transcript,
    organize_downloads,
    list_study_files,
    read_study_file,
    calculate_calligraphy_grid,
)

HISTORY_DIR = "chat_history"
os.makedirs(HISTORY_DIR, exist_ok=True)

DEFAULT_GREETING = [
    {"role": "assistant", "content": "Hello! How can I help with your studies, F1 stats, or calligraphy today?"}
]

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
    st.session_state.session_title = "New conversation"
    st.session_state.messages = list(DEFAULT_GREETING)
    st.session_state.agent = create_agent(persona_name=persona, silent_console=True)

def export_markdown(title: str, messages: list[dict]) -> str:
    lines = [f"# {title}\n"]
    for m in messages:
        role = "**You:**" if m["role"] == "user" else "**Assistant:**"
        lines.append(f"{role}\n{m['content']}\n\n---\n")
    return "\n".join(lines)

def stream_agent_to_ui(agent, prompt: str, placeholder) -> str:
    """Streams Strands async token events live into a Streamlit markdown placeholder with LaTeX formatting."""
    async def _run():
        full_reply = ""
        try:
            async for event in agent.stream_async(prompt):
                if "data" in event:
                    full_reply += event["data"]
                    placeholder.markdown(format_latex(full_reply) + "▌")
                elif "current_tool_use" in event and event["current_tool_use"].get("name"):
                    tool_name = event["current_tool_use"]["name"]
                    placeholder.markdown(format_latex(full_reply) + f"\n\n*Running `{tool_name}`...*")
        except MaxTokensReachedException:
            full_reply += "\n\n*(Reached max response length—type **continue** to keep going.)*"
        formatted = format_latex(full_reply)
        placeholder.markdown(formatted)
        return formatted

    return asyncio.run(_run())

def draw_labeled_grid(image_obj: Image.Image, cols: int, line_color=(217, 119, 87)) -> Image.Image:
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

# --- Page Config & Tuned JetBrains Mono Claude-Inspired CSS ---
st.set_page_config(page_title="Local Study & Calligraphy Studio", page_icon="✨", layout="wide")

st.markdown("""
<style>
    @import url('https://googleapis.com');

    /* Clean up default Streamlit chrome & keep top bar transparent */
    #MainMenu {visibility: hidden;}
    header[data-testid="stHeader"] {
        background: transparent !important;
    }
    header [data-testid="stToolbar"] {display: none;}
    footer {visibility: hidden;}

    html, body, [class*="css"], button, input, textarea, select {
        font-family: 'JetBrains Mono', 'Amiri', monospace !important;
        letter-spacing: -0.015em;
    }

    /* Centered reading container with generous top clearance below transparent header */
    .block-container {
        max-width: 880px;
        padding-top: 3.8rem !important;
        padding-bottom: 6rem;
    }

    /* Studio header */
    .claude-header {
        text-align: center;
        margin-bottom: 1.4rem;
    }
    .claude-header h1 {
        font-family: 'JetBrains Mono', monospace;
        font-weight: 600;
        font-size: 1.65rem;
        line-height: 1.3;
        color: #ECEBE4;
        letter-spacing: -0.03em;
        margin-bottom: 0.35rem;
    }
    .claude-header .sparkle {
        color: #D97757;
    }
    .claude-header p {
        color: #9A988E;
        font-size: 0.78rem;
        margin: 0;
    }

    /* Sidebar subtle border & compact text */
    [data-testid="stSidebar"] {
        border-right: 1px solid #302F2B;
    }
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] label {
        font-size: 0.84rem !important;
    }

    /* Chat messages: tuned monospace size & breathing room */
    [data-testid="stChatMessage"] {
        background-color: transparent;
        border: none;
        padding: 0.85rem 0.65rem;
        border-bottom: 1px solid rgba(255, 255, 255, 0.04);
    }
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
        background-color: #2B2A26;
        border: 1px solid #383631;
        border-radius: 14px;
        padding: 0.8rem 1.1rem;
        margin: 0.45rem 0;
    }

    /* Body prose inside chat messages */
    [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li {
        font-size: 0.90rem;
        line-height: 1.65;
        color: #ECEBE4;
    }

    /* Code blocks inside chat */
    [data-testid="stChatMessage"] code {
        font-size: 0.84rem;
    }

    /* Minimalist pill tabs */
    .stTabs [data-baseweb="tab-list"] {
        justify-content: center;
        gap: 6px;
        border-bottom: 1px solid #302F2B;
        padding-bottom: 6px;
        margin-bottom: 1.2rem;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: transparent;
        border-radius: 8px;
        padding: 6px 14px;
        font-size: 0.84rem;
        font-weight: 500;
        color: #9A988E;
    }
    .stTabs [aria-selected="true"] {
        background-color: #2B2A26 !important;
        color: #ECEBE4 !important;
    }

    /* Refined buttons */
    .stButton > button, .stDownloadButton > button {
        border-radius: 8px;
        font-weight: 500;
        font-size: 0.82rem;
        padding: 0.4rem 0.75rem;
        border: 1px solid #3A3832;
        transition: border-color 0.15s ease, background-color 0.15s ease;
    }
    .stButton > button:hover {
        border-color: #D97757;
    }

    /* Center the pinned bottom chat input bar to match the 880px reading column */
    [data-testid="stBottom"] > div {
        max-width: 880px;
        margin: 0 auto;
    }
</style>
<div class="claude-header">
    <h1><span class="sparkle">✦</span> Study & Calligraphy Studio</h1>
    <p>Local Llama 3.2 • Strands Agents • LaTeX Math • F1 Live Hub • Grid Tools</p>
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
    if st.button("✦ New chat", type="primary", use_container_width=True):
        start_new_session(st.session_state.persona)
        st.rerun()

    st.divider()
    st.caption("STYLE & PERSONA")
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
        st.toast(f"Switched to {chosen_persona}")

    st.divider()
    st.caption("RECENTS")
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
            if st.button("Open", use_container_width=True) and chosen_session["id"] != st.session_state.session_id:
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
            if st.button("Delete", use_container_width=True):
                target_path = get_session_path(chosen_session["id"])
                if os.path.exists(target_path):
                    os.remove(target_path)
                if chosen_session["id"] == st.session_state.session_id:
                    start_new_session(st.session_state.persona)
                st.rerun()

    st.download_button(
        label="Export Markdown (.md)",
        data=export_markdown(st.session_state.session_title, st.session_state.messages),
        file_name=f"{re.sub(r'[^a-zA-Z0-9_-]', '_', st.session_state.session_title)}.md",
        mime="text/markdown",
        use_container_width=True,
    )

    st.divider()
    st.caption("ATTACHMENTS & TOOLS")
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
        st.success(f"Attached `{uploaded_file.name}`")

    force_web = st.checkbox("Web search", value=False)
    if st.button("Organize Downloads", use_container_width=True):
        st.toast(organize_downloads())

# --- Main Tabs ---
tab_chat, tab_flash, tab_callig, tab_f1 = st.tabs([
    "Chat",
    "Flashcards",
    "Calligraphy Grid",
    "F1 Live Hub"
])

# ==================== TAB 1: CHAT HISTORY DISPLAY ====================
with tab_chat:
    for msg in st.session_state.messages:
        avatar = "✨" if msg["role"] == "assistant" else None
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(format_latex(msg["content"]))

# ==================== TAB 2: FLASHCARDS ====================
with tab_flash:
    col_src, col_num = st.columns([3, 1])

    with col_src:
        study_files = list_study_files()
        source_mode = st.radio("Source", ["Topic", "File from Downloads"], horizontal=True)
        if source_mode == "Topic":
            topic_input = st.text_input("Topic", placeholder="e.g., Cellular Respiration, Big-O Notation, Quadratic Equations")
        else:
            selected_file = st.selectbox("Select file", study_files if study_files else ["No files found"])
            page_start = st.number_input("Start Page / Slide", min_value=1, value=1)

    with col_num:
        num_cards = st.slider("Cards", min_value=3, max_value=8, value=5)

    if st.button("Generate Flashcards", type="primary"):
        with st.spinner("Generating cards..."):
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
                    f"Material:\n{context_text[:2500]}"
                )
                raw_output = str(flash_agent(prompt))
                pairs = re.findall(r"Q:\s*(.+?)\nA:\s*(.+?)(?=\nQ:|\Z)", raw_output, flags=re.DOTALL)
                if pairs:
                    st.session_state.flashcards = [{"q": format_latex(q.strip()), "a": format_latex(a.strip())} for q, a in pairs]
                    st.session_state.card_idx = 0
                    st.session_state.show_answer = False
                    st.rerun()
                else:
                    st.warning("Could not parse cards cleanly—please try again.")

    if st.session_state.flashcards:
        st.divider()
        cards = st.session_state.flashcards
        idx = st.session_state.card_idx % len(cards)
        current = cards[idx]

        st.caption(f"Card {idx + 1} of {len(cards)}")
        with st.container(border=True):
            st.markdown(f"#### {current['q']}")
            if st.session_state.show_answer:
                st.divider()
                st.markdown(f"**Answer:** {current['a']}")

        b1, b2, b3 = st.columns(3)
        with b1:
            if st.button("Previous", use_container_width=True):
                st.session_state.card_idx = (idx - 1) % len(cards)
                st.session_state.show_answer = False
                st.rerun()
        with b2:
            if st.button("Flip Card", type="primary", use_container_width=True):
                st.session_state.show_answer = not st.session_state.show_answer
                st.rerun()
        with b3:
            if st.button("Next", use_container_width=True):
                st.session_state.card_idx = (idx + 1) % len(cards)
                st.session_state.show_answer = False
                st.rerun()

# ==================== TAB 3: CALLIGRAPHY GRID ====================
with tab_callig:
    input_mode = st.radio(
        "Reference input",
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
            st.caption(f"Resolution: {int(orig_w)} px × {int(orig_h)} px")
    else:
        dim_c1, dim_c2 = st.columns(2)
        with dim_c1:
            orig_w = st.number_input("Original Width (cm or units)", min_value=1.0, value=120.0, step=5.0)
        with dim_c2:
            orig_h = st.number_input("Original Height (cm or units)", min_value=1.0, value=80.0, step=5.0)

    p_c1, p_c2, p_c3, p_c4 = st.columns(4)
    with p_c1:
        target_paper = st.selectbox("Paper", ["A3", "A4", "A2", "A1", "A0", "A5"], index=0)
    with p_c2:
        num_cols = st.slider("Columns", min_value=4, max_value=20, value=8)
    with p_c3:
        margin_val = st.number_input("Margin (mm)", min_value=0.0, max_value=60.0, value=15.0, step=5.0)
    with p_c4:
        grid_color_choice = st.selectbox("Grid Color", ["Terracotta", "Red", "Blue", "Black", "White"])

    color_map = {
        "Terracotta": (217, 119, 87),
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
            st.image(gridded_preview, caption="Labeled Reference Grid (A1, A2, B1...)", use_container_width=True)

            buf = io.BytesIO()
            gridded_preview.save(buf, format="PNG")
            st.download_button(
                label="Download Gridded Reference (PNG)",
                data=buf.getvalue(),
                file_name=f"calligraphy_grid_{target_paper}_{num_cols}cols.png",
                mime="image/png",
                type="primary",
                use_container_width=True,
            )

# ==================== TAB 4: F1 LIVE HUB ====================
with tab_f1:
    f1_c1, f1_c2, f1_c3 = st.columns([2, 2, 1])
    with f1_c1:
        f1_season = st.selectbox("Season", ["current", "2026", "2025", "2024"], index=0)
    with f1_c2:
        auto_refresh = st.toggle("Auto-refresh every 60s", value=False)
    with f1_c3:
        manual_refresh = st.button("Refresh", use_container_width=True)

    refresh_interval = 60 if auto_refresh else None

    @st.fragment(run_every=refresh_interval)
    def render_f1_dashboard(season_choice: str):
        sub_drv, sub_con, sub_sch = st.tabs(["Drivers' Championship", "Constructors", "Race Schedule"])

        with sub_drv:
            st.markdown(get_f1_data(category="drivers", season=season_choice))

        with sub_con:
            st.markdown(get_f1_data(category="constructors", season=season_choice))

        with sub_sch:
            st.markdown(get_f1_data(category="schedule", season=season_choice))

        st.caption(f"Last updated: {datetime.now().strftime('%H:%M:%S')} • Source: Jolpica F1 API")

    if manual_refresh:
        st.toast("Refreshing live F1 standings...")

    render_f1_dashboard(f1_season)

# ==================== PINNED BOTTOM CHAT INPUT (OUTSIDE TABS) ====================
if user_prompt := st.chat_input("Message Studio..."):
    if st.session_state.session_title == "New conversation":
        st.session_state.session_title = user_prompt[:38].strip() + ("..." if len(user_prompt) > 38 else "")

    st.session_state.messages.append({"role": "user", "content": user_prompt})
    auto_save_session(st.session_state.session_id, st.session_state.session_title, st.session_state.messages)

    with tab_chat:
        with st.chat_message("user"):
            st.markdown(user_prompt)

    prompt_to_send = user_prompt
    lower_q = user_prompt.lower()
    file_words = (".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".png", ".jpg", "file", "note", "download", "slide", "page", "grid", "calligraphy", "a0", "a1", "a2", "a3", "a4", "a5", "solve", "integrate", "diff", "x**", "equation")
    web_triggers = (
        "news", "latest", "current", "today", "movie", "acting", "actor",
        "release", "cast", "role", "marvel", "avengers", "doomsday",
        "f1", "formula 1", "grand prix", "qualifying", "podium", "verstappen",
        "hamilton", "leclerc", "norris", "piastri", "ferrari", "red bull", "mclaren", "mercedes",
        "2024", "2025", "2026", "who is", "who plays", "is rdj",
        "is ", "was ", "did ", "does ", "were "
    )

    # 1. Fast direct filename detection (skips slow double LLM tool round-trip)
    explicit_file = re.search(r"([\w\-. ]+\.(?:pdf|docx|pptx|xlsx|txt|md|png|jpg|jpeg))", user_prompt, flags=re.IGNORECASE)
    target_doc = explicit_file.group(1).strip() if explicit_file else (
        st.session_state.active_file if st.session_state.get("active_file") and any(
            k in lower_q for k in ("this file", "this pdf", "this doc", "this slide", "this image", "attached", "summarize it", "read it", "explain it")
        ) else ""
    )

    if target_doc:
        page_nums = [int(n) for n in re.findall(r"\b\d+\b", lower_q)]
        p_start = page_nums[0] if page_nums else 1
        p_end = page_nums[1] if len(page_nums) > 1 else p_start + 1
        with st.status(f"Reading {target_doc}...", expanded=False):
            file_content = read_study_file(target_doc, start=p_start, end=p_end)
            prompt_to_send = (
                f"Use the extracted content from '{target_doc}' below to answer concisely:\n\n"
                f"{file_content}\n\n"
                f"User Request: {user_prompt}"
            )

    # 2. YouTube transcript auto-fetch
    elif "youtube.com" in user_prompt or "youtu.be/" in user_prompt:
        url_match = re.search(r"https?://\S+", user_prompt)
        if url_match:
            with st.status("Reading YouTube transcript...", expanded=False):
                transcript_data = get_youtube_transcript(url_match.group(0))
                prompt_to_send = f"{transcript_data}\n\nUser Request: {user_prompt}"

    # 3. Live F1 data auto-fetch
    elif ("f1" in lower_q or "formula 1" in lower_q) and any(k in lower_q for k in ("standing", "standings", "table", "points", "schedule", "calendar", "races")):
        cat = "schedule" if any(k in lower_q for k in ("schedule", "calendar", "races")) else ("constructors" if any(k in lower_q for k in ("constructor", "team")) else "drivers")
        yr_match = re.search(r"\b(202[0-6])\b", lower_q)
        season_arg = yr_match.group(1) if yr_match else "current"
        with st.status("Fetching live F1 data...", expanded=False):
            f1_table = get_f1_data(category=cat, season=season_arg)
            prompt_to_send = (
                f"Present this live Formula 1 data clearly to the user:\n\n"
                f"{f1_table}\n\n"
                f"User Question: {user_prompt}"
            )

    # 4. Live web search auto-fetch
    elif force_web or (any(w in lower_q for w in web_triggers) and not any(f in lower_q for f in file_words)):
        with st.status("Searching the web...", expanded=False):
            live_results = search_web(user_prompt)
            prompt_to_send = (
                f"Ignore any unrelated earlier topics. Answer ONLY the current question below using these live web search results:\n\n"
                f"{live_results}\n\n"
                f"Current Question: {user_prompt}"
            )

    with tab_chat:
        with st.chat_message("assistant", avatar="✨"):
            stream_placeholder = st.empty()
            reply_text = stream_agent_to_ui(st.session_state.agent, prompt_to_send, stream_placeholder)

    st.session_state.messages.append({"role": "assistant", "content": reply_text})
    auto_save_session(st.session_state.session_id, st.session_state.session_title, st.session_state.messages)
