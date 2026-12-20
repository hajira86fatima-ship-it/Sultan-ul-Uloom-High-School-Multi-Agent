import os
from pathlib import Path
import streamlit as st
from pypdf import PdfReader
from google import genai

st.set_page_config(
    page_title="Sultan Ul Uloom High School — Multi-Agent AI",
    page_icon="🏫",
    layout="wide",
)

# --- Secrets & Config ---
def get_secret(key: str, default: str = "") -> str:
    try:
        val = st.secrets.get(key, default)
        return str(val).strip() if val is not None else default
    except Exception:
        return os.getenv(key, default).strip()

API_KEY = get_secret("GEMINI_API_KEY")
PRIMARY_MODEL = get_secret("GEMINI_MODEL", "gemini-3.5-flash-lite")
STAFF_PIN = get_secret("STAFF_PIN", "2026")
ESCALATION_PHONE = get_secret("ESCALATION_PHONE", "8919365035")
ESCALATION_EMAIL = get_secret("ESCALATION_EMAIL", "hajira86fatima@gmail.com")

MODEL_FALLBACKS = [
    m for m in [PRIMARY_MODEL, "gemini-3.5-flash-lite", "gemini-3-flash", "gemini-3-pro"]
    if m
]

BASE_DIR = Path(__file__).resolve().parent
SEARCH_DIRS = [
    BASE_DIR,
    BASE_DIR / "assets",
    BASE_DIR / "data",
    BASE_DIR / "Sultan_ul_Uloom_High_School_Multi_Agent",
    BASE_DIR / "Sultan_ul_Uloom_High_School_Multi_Agent" / "assets",
    BASE_DIR / "Sultan_ul_Uloom_High_School_Multi_Agent" / "data",
]

# --- Auto-Load Images / Avatars from Repo ---
@st.cache_data(show_spinner=False)
def index_repo_images() -> dict[str, Path]:
    found: dict[str, Path] = {}
    exts = (".jpeg", ".jpg", ".png", ".webp")
    for d in SEARCH_DIRS:
        if d.exists() and d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file() and p.suffix.lower() in exts:
                    key = p.stem.lower().replace("-", "_").replace(" ", "_")
                    found.setdefault(key, p)
    return found

IMAGES = index_repo_images()

def resolve_agent_image(agent_name: str) -> Path | None:
    slug_map = {
        "Admissions Agent": ["admissions_agent", "admissions", "main_agent", "school_logo", "logo"],
        "Fees & Accounts Agent": ["fees_agent", "accounts_agent", "fees", "finance_agent"],
        "Academics & Syllabus Agent": ["academic_agent", "academics_agent", "syllabus_agent", "academics"],
        "Library & Attendance Agent": ["library_agent", "attendance_agent", "library"],
        "Transport & Events Agent": ["transport_agent", "events_agent", "transport"],
        "Principal & Staff Agent": ["principal_agent", "staff_agent", "principal"],
    }
    for key in slug_map.get(agent_name, []):
        if key in IMAGES:
            return IMAGES[key]
    for fallback_key in ["school_logo", "logo", "main_agent", "banner", "header"]:
        if fallback_key in IMAGES:
            return IMAGES[fallback_key]
    return next(iter(IMAGES.values()), None)

# --- Auto-Load Knowledge Base from Repo (NO UI Uploader) ---
@st.cache_data(show_spinner=False)
def load_school_knowledge_base() -> tuple[str, str]:
    pdf_files = []
    for d in SEARCH_DIRS:
        if d.exists() and d.is_dir():
            pdf_files.extend(sorted(d.glob("*.pdf")))

    chunks = []
    for pdf_path in pdf_files[:5]:
        try:
            reader = PdfReader(str(pdf_path))
            text_parts = []
            for idx, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    text_parts.append(f"[Page {idx}] {txt}")
            if text_parts:
                chunks.append(f"=== {pdf_path.name} ===\n" + "\n".join(text_parts))
        except Exception:
            continue

    for d in SEARCH_DIRS:
        if not d.exists() or not d.is_dir():
            continue
        for ext in ("*.txt", "*.md", "*.csv", "*.json"):
            for f in sorted(d.glob(ext))[:10]:
                try:
                    content = f.read_text(encoding="utf-8", errors="ignore").strip()
                    if content:
                        chunks.append(f"=== {f.name} ===\n{content[:6000]}")
                except Exception:
                    continue

    if not chunks:
        return (
            "School: Sultan Ul Uloom High School. Contact email: "
            f"{ESCALATION_EMAIL}, Phone: {ESCALATION_PHONE}. "
            "No PDF was found inside the repository yet.",
            "Sultan Ul Uloom Knowledge Base",
        )

    return "\n\n".join(chunks)[:60000], "Sultan Ul Uloom Knowledge Base"

KB_TEXT, KB_LABEL = load_school_knowledge_base()

# --- Specialist Agents ---
AGENTS = {
    "Admissions Agent": "Handle admissions, age eligibility, documents, forms, and campus visits.",
    "Fees & Accounts Agent": "Handle tuition fees, fee schedules, concessions, and payment rules.",
    "Academics & Syllabus Agent": "Handle classes, subjects, timetables, exams, and homework rules.",
    "Library & Attendance Agent": "Handle library timings, book issues, attendance policies, and leave.",
    "Transport & Events Agent": "Handle school buses, routes, timings, holidays, and school events.",
    "Principal & Staff Agent": "Handle internal circulars, staff policies, and administrative notices (PIN-protected).",
}

def route_agent(query: str, staff_unlocked: bool) -> str:
    q = query.lower()
    if any(w in q for w in ["circular", "staff", "principal", "internal", "memo", "faculty"]):
        return "Principal & Staff Agent" if staff_unlocked else "Admissions Agent"
    if any(w in q for w in ["fee", "fees", "tuition", "payment", "installment", "scholarship"]):
        return "Fees & Accounts Agent"
    if any(w in q for w in ["bus", "transport", "route", "event", "holiday", "annual day"]):
        return "Transport & Events Agent"
    if any(w in q for w in ["library", "book", "attendance", "absent", "leave"]):
        return "Library & Attendance Agent"
    if any(w in q for w in ["syllabus", "exam", "test", "subject", "class", "marks", "timetable"]):
        return "Academics & Syllabus Agent"
    return "Admissions Agent"

def generate_answer(prompt_text: str) -> str:
    if not API_KEY:
        return (
            "GEMINI_API_KEY set nahi hai. Streamlit Cloud -> Settings -> Secrets mein key add karein.\n\n"
            f"Escalation: Phone {ESCALATION_PHONE} | Email {ESCALATION_EMAIL}"
        )
    client = genai.Client(api_key=API_KEY)
    last_err = ""
    for model_name in MODEL_FALLBACKS:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt_text,
            )
            if resp and resp.text:
                return resp.text.strip()
        except Exception as e:
            last_err = str(e)
            continue
    return (
        f"Abhi model se jawab nahi aa paya ({last_err}).\n\n"
        f"Please contact school office: Phone {ESCALATION_PHONE} | Email {ESCALATION_EMAIL}"
    )

# --- Sidebar (NO Uploader) ---
with st.sidebar:
    logo_img = resolve_agent_image("Admissions Agent")
    if logo_img:
        st.image(str(logo_img), width=140)

    st.markdown("### 🏫 School AI Controls")
    st.caption(f"Knowledge Base: **{KB_LABEL}**")
    st.caption(f"Images Loaded: **{len(IMAGES)}**")

    pin_input = st.text_input("Principal / Staff PIN", type="password", placeholder="Enter PIN")
    staff_unlocked = bool(pin_input and pin_input == STAFF_PIN)
    if staff_unlocked:
        st.success("Staff Mode: Unlocked")
    else:
        st.info("Staff Mode: Locked")

    routing_mode = st.radio("Routing Mode", ["Auto (Main Agent)", "Force Agent"], index=0)
    selected_agent = st.selectbox("Specialist Agent", list(AGENTS.keys()), index=0)

    active_preview_img = resolve_agent_image(
        selected_agent if routing_mode == "Force Agent" else "Admissions Agent"
    )
    if active_preview_img:
        st.image(str(active_preview_img), caption="Agent Avatar", width=120)

    st.divider()
    st.caption(f"Escalation Phone: {ESCALATION_PHONE}")
    st.caption(f"Escalation Email: {ESCALATION_EMAIL}")

# --- Main Header (With Image) ---
col_img, col_title = st.columns([1, 5], vertical_alignment="center")
with col_img:
    header_img = resolve_agent_image("Admissions Agent")
    if header_img:
        st.image(str(header_img), width=110)
    else:
        st.markdown("## 🏫")
with col_title:
    st.title("Sultan Ul Uloom High School — Multi-Agent AI")
    st.caption(f"Active Source: {KB_LABEL}")

# --- Gallery Strip (Show All Repo Images If Present) ---
if IMAGES:
    with st.expander("Agent & School Gallery", expanded=False):
        img_items = list(IMAGES.items())
        cols = st.columns(min(4, len(img_items)))
        for idx, (name, path) in enumerate(img_items):
            with cols[idx % len(cols)]:
                st.image(str(path), caption=name, use_container_width=True)

# --- Chat History ---
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    avatar_path = msg.get("avatar")
    with st.chat_message(msg["role"], avatar=avatar_path if avatar_path else None):
        st.markdown(msg["content"])

user_query = st.chat_input("Admission, fees, syllabus, library, attendance, exams, transport, ya events poochein...")

if user_query:
    st.session_state.messages.append({"role": "user", "content": user_query, "avatar": None})
    with st.chat_message("user"):
        st.markdown(user_query)

    agent_name = (
        selected_agent if routing_mode == "Force Agent" else route_agent(user_query, staff_unlocked)
    )
    agent_img = resolve_agent_image(agent_name)
    avatar_str = str(agent_img) if agent_img else "🏫"

    if agent_name == "Principal & Staff Agent" and not staff_unlocked:
        reply = (
            "🔒 **Principal & Staff Agent** PIN-protected hai. Sidebar mein valid Staff PIN daal kar unlock karein.\n\n"
            f"Direct contact: {ESCALATION_PHONE} | {ESCALATION_EMAIL}"
        )
    else:
        system_prompt = (
            f"You are the {agent_name} for Sultan Ul Uloom High School. "
            f"Role: {AGENTS[agent_name]}\n"
            "Answer strictly using the school knowledge base below. "
            "If exact information is missing, say clearly it is not in the provided records and share "
            f"escalation contact: Phone {ESCALATION_PHONE}, Email {ESCALATION_EMAIL}.\n\n"
            f"KNOWLEDGE BASE:\n{KB_TEXT}\n\n"
            f"QUESTION: {user_query}"
        )
        with st.spinner(f"{agent_name} jawab taiyar kar raha hai..."):
            reply = generate_answer(system_prompt)

    formatted_reply = f"**[{agent_name}]**\n\n{reply}"
    st.session_state.messages.append({
        "role": "assistant",
        "content": formatted_reply,
        "avatar": avatar_str,
    })
    with st.chat_message("assistant", avatar=avatar_str):
        st.markdown(formatted_reply)
