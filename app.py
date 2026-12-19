import os
import re
import json
import asyncio
from datetime import datetime
import streamlit as st
from strands.types.exceptions import MaxTokensReachedException
from agent import (
    STUDY_FOLDER,
    PERSONAS,
    create_agent,
    search_web,
    get_youtube_transcript,
    organize_downloads,
    list_study_files,
    read_study_file,
)

HISTORY_DIR = "chat_history"
os.makedirs(HISTORY_DIR, exist_ok=True)

DEFAULT_GREETING = [
    {"role": "assistant", "content": "Hi! Pick a Study Persona on the left, upload a file, or try the **Flashcard & Quiz Studio** tab above!"}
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
    st.session_state.session_title = "New Study Session"
    st.session_state.messages = list(DEFAULT_GREETING)
    st.session_state.agent = create_agent(persona_name=persona, silent_console=True)

def export_markdown(title: str, messages: list[dict]) -> str:
    lines = [f"# {title}\n"]
    for m in messages:
        role = "**You:**" if m["role"] == "user" else "**AI Tutor:**"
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
                    placeholder.markdown(format_latex(full_reply) + f"\n\n*⚙️ Running tool: `{tool_name}`...*")
        except MaxTokensReachedException:
            full_reply += "\n\n*(Reached max response length—type **continue** if you want the rest.)*"
        formatted = format_latex(full_reply)
        placeholder.markdown(formatted)
        return formatted

    return asyncio.run(_run())

# --- Page Config ---
st.set_page_config(page_title="Local AI Study Studio", page_icon="🎓", layout="wide")
st.title("🎓 Local AI Study & Exam Studio")
st.caption("Live Streaming • LaTeX Math • Study Personas • Flashcard Studio • 100% Local Ollama")

# --- Initialize Session State ---
if "persona" not in st.session_state:
    st.session_state.persona = "🎓 Balanced Study Tutor"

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
    if st.button("➕ New Chat", type="primary", use_container_width=True):
        start_new_session(st.session_state.persona)
        st.rerun()

    st.divider()
    st.subheader("🎭 Teaching Persona")
    chosen_persona = st.selectbox(
        "Switch AI style anytime",
        list(PERSONAS.keys()),
        index=list(PERSONAS.keys()).index(st.session_state.persona),
    )
    if chosen_persona != st.session_state.persona:
        st.session_state.persona = chosen_persona
        old_msgs = list(st.session_state.agent.messages)
        st.session_state.agent = create_agent(persona_name=chosen_persona, silent_console=True)
        st.session_state.agent.messages = old_msgs
        st.toast(f"Switched to {chosen_persona}")

    st.divider()
    st.subheader("💬 Recent Chats (Auto-Saved)")
    new_title = st.text_input("Current chat title", value=st.session_state.session_title)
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
        chosen_label = st.selectbox("Switch conversation", labels, index=labels.index(current_label))
        chosen_session = session_map[chosen_label]

        col1, col2 = st.columns(2)
        with col1:
            if st.button("📂 Open", use_container_width=True) and chosen_session["id"] != st.session_state.session_id:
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
            if st.button("🗑️ Delete", use_container_width=True):
                target_path = get_session_path(chosen_session["id"])
                if os.path.exists(target_path):
                    os.remove(target_path)
                if chosen_session["id"] == st.session_state.session_id:
                    start_new_session(st.session_state.persona)
                st.rerun()

    st.download_button(
        label="⬇️ Export Chat as Notes (.md)",
        data=export_markdown(st.session_state.session_title, st.session_state.messages),
        file_name=f"{re.sub(r'[^a-zA-Z0-9_-]', '_', st.session_state.session_title)}.md",
        mime="text/markdown",
        use_container_width=True,
    )

    st.divider()
    st.subheader("📂 Upload Study File")
    uploaded_file = st.file_uploader(
        "PDF, Word, PPTX, Excel, or Image",
        type=["pdf", "docx", "pptx", "xlsx", "txt", "md", "png", "jpg", "jpeg"]
    )
    if uploaded_file is not None:
        save_path = os.path.join(STUDY_FOLDER, uploaded_file.name)
        with open(save_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        st.success(f"Ready: `{uploaded_file.name}`")

    st.divider()
    force_web = st.checkbox("🌐 Force Live Web Search", value=False)
    if st.button("🗂️ Organize Downloads Folder", use_container_width=True):
        st.toast(organize_downloads())

# --- Main Tabs: Live Streaming Chat vs. Flashcard & Quiz Studio ---
tab_chat, tab_flash = st.tabs(["💬 Live Study Chat", "🃏 Flashcard & Quiz Studio"])

# ==================== TAB 1: LIVE STREAMING CHAT ====================
with tab_chat:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(format_latex(msg["content"]))

    if user_prompt := st.chat_input("Ask a question, paste a YouTube link, or ask about a file..."):
        if st.session_state.session_title == "New Study Session":
            st.session_state.session_title = user_prompt[:38].strip() + ("..." if len(user_prompt) > 38 else "")

        st.session_state.messages.append({"role": "user", "content": user_prompt})
        auto_save_session(st.session_state.session_id, st.session_state.session_title, st.session_state.messages)

        with st.chat_message("user"):
            st.markdown(user_prompt)

        prompt_to_send = user_prompt
        lower_q = user_prompt.lower()
        file_words = (".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".png", ".jpg", "file", "note", "download", "slide", "page")
        web_triggers = ("news", "latest", "current", "today", "movie", "acting", "actor", "release", "2024", "2025", "2026", "who is")

        if "youtube.com" in user_prompt or "youtu.be/" in user_prompt:
            url_match = re.search(r"https?://\S+", user_prompt)
            if url_match:
                with st.status("Fetching YouTube transcript...", expanded=False):
                    transcript_data = get_youtube_transcript(url_match.group(0))
                    prompt_to_send = f"{transcript_data}\n\nUser Request: {user_prompt}"

        elif force_web or (any(w in lower_q for w in web_triggers) and not any(f in lower_q for f in file_words)):
            with st.status("Searching live web via DuckDuckGo...", expanded=False):
                live_results = search_web(user_prompt)
                prompt_to_send = (
                    f"Use these live web search results to answer accurately:\n\n"
                    f"{live_results}\n\n"
                    f"User Question: {user_prompt}"
                )

        with st.chat_message("assistant"):
            stream_placeholder = st.empty()
            reply_text = stream_agent_to_ui(st.session_state.agent, prompt_to_send, stream_placeholder)

        st.session_state.messages.append({"role": "assistant", "content": reply_text})
        auto_save_session(st.session_state.session_id, st.session_state.session_title, st.session_state.messages)

# ==================== TAB 2: FLASHCARD & QUIZ STUDIO ====================
with tab_flash:
    st.subheader("🃏 Generate Flip-Cards from Any Topic or Study File")
    col_src, col_num = st.columns([3, 1])

    with col_src:
        study_files = list_study_files()
        source_mode = st.radio("Source", ["Enter a Topic", "Use a File from Downloads"], horizontal=True)
        if source_mode == "Enter a Topic":
            topic_input = st.text_input("Topic", placeholder="e.g., Cellular Respiration, Big-O Notation, Quadratic Equations")
        else:
            selected_file = st.selectbox("Select study file", study_files if study_files else ["No files found"])
            page_start = st.number_input("Start Page / Slide", min_value=1, value=1)

    with col_num:
        num_cards = st.slider("Number of cards", min_value=3, max_value=8, value=5)

    if st.button("✨ Generate Flashcards", type="primary"):
        with st.spinner("Creating study flashcards locally..."):
            if source_mode == "Enter a Topic" and topic_input.strip():
                context_text = f"Topic: {topic_input.strip()}"
            elif source_mode == "Use a File from Downloads" and study_files:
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
                    f"Material:\n{context_text[:3000]}"
                )
                raw_output = str(flash_agent(prompt))
                pairs = re.findall(r"Q:\s*(.+?)\nA:\s*(.+?)(?=\nQ:|\Z)", raw_output, flags=re.DOTALL)
                if pairs:
                    st.session_state.flashcards = [{"q": format_latex(q.strip()), "a": format_latex(a.strip())} for q, a in pairs]
                    st.session_state.card_idx = 0
                    st.session_state.show_answer = False
                    st.success(f"Generated {len(st.session_state.flashcards)} flashcards!")
                else:
                    st.warning("Could not parse cards cleanly—try again!")

    if st.session_state.flashcards:
        st.divider()
        cards = st.session_state.flashcards
        idx = st.session_state.card_idx % len(cards)
        current = cards[idx]

        st.markdown(f"**Card {idx + 1} of {len(cards)}**")
        with st.container(border=True):
            st.markdown(f"### ❓ {current['q']}")
            if st.session_state.show_answer:
                st.success(f"**💡 Answer:** {current['a']}")

        b1, b2, b3 = st.columns(3)
        with b1:
            if st.button("⬅️ Previous", use_container_width=True):
                st.session_state.card_idx = (idx - 1) % len(cards)
                st.session_state.show_answer = False
                st.rerun()
        with b2:
            if st.button("🔄 Flip Card", type="primary", use_container_width=True):
                st.session_state.show_answer = not st.session_state.show_answer
                st.rerun()
        with b3:
            if st.button("Next ➡️", use_container_width=True):
                st.session_state.card_idx = (idx + 1) % len(cards)
                st.session_state.show_answer = False
                st.rerun()
