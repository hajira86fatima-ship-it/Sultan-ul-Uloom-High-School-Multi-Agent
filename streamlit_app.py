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

# --- Strict Role -> Image Keys -> Emoji Fallback ---
ROLE_CONFIG = {
    "Main Agent": {
        "role": "Coordinate routing across all school departments and display the school identity.",
        "emoji": "🏫",
        "keys": ["main_agent", "school_logo", "logo", "principal_main", "header"],
    },
    "Admissions Agent": {
        "role": "Handle admissions, age eligibility, documents, forms, and campus visits.",
        "emoji": "🎓",
        "keys": ["admissions_agent", "admission_agent", "admissions", "admission"],
    },
    "Fees & Accounts Agent": {
        "role": "Handle tuition fees, fee schedules, concessions, and payment rules.",
        "emoji": "💳",
        "keys": ["fees_agent", "accounts_agent", "finance_agent", "fees", "accounts"],
    },
    "Academics & Syllabus Agent": {
        "role": "Handle classes, subjects, timetables, exams, and homework rules.",
        "emoji": "📚",
        "keys": ["academic_agent", "academics_agent", "syllabus_agent", "academics", "exam_agent"],
    },
    "Library & Attendance Agent": {
        "role": "Handle library timings, book issues, attendance policies, and leave.",
        "emoji": "📖",
        "keys": ["library_agent", "attendance_agent", "library", "attendance"],
    },
    "Transport & Events Agent": {
        "role": "Handle school buses, routes, timings, holidays, and school events.",
        "emoji": "🚌",
        "keys": ["transport_agent", "events_agent", "transport", "events"],
    },
    "Principal & Staff Agent": {
        "role": "Handle internal circulars, staff policies, and administrative notices (PIN-protected).",
        "emoji": "👔",
        "keys": ["principal_agent", "staff_agent", "admin_agent", "principal", "staff"],
    },
}

SPECIALIST_AGENTS = [k for k in ROLE_CONFIG.keys() if k != "Main Agent"]

QUICK_QUESTIONS = [
    "Admission age eligibility aur required documents kya hain?",
    "Class-wise tuition fees aur payment schedule bataiye.",
    "Exam timetable, syllabus aur library timings kya hain?",
    "School bus routes aur staff circular ki detail bataiye.",
]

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

def get_role_image(role_name: str) -> Path | None:
    cfg = ROLE_CONFIG.get(role_name, {})
    for key in cfg.get("keys", []):
        if key in IMAGES:
            return IMAGES[key]
    return None

def get_role_emoji(role_name: str) -> str:
    return ROLE_CONFIG.get(role_name, {}).get("emoji", "🏫")

def render_role_badge(role_name: str, width: int = 110, caption: str | None = None):
    img = get_role_image(role_name)
    if img:
        st.image(str(img), width=width, caption=caption)
    else:
        st.markdown(
            f"<div style='font-size:{max(36, width // 2)}px;line-height:1.1;text-align:center;'>"
            f"{get_role_emoji(role_name)}</div>",
            unsafe_allow_html=True,
        )
        if caption:
            st.caption(caption)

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

def submit_question(query_text: str, routing_mode: str, selected_agent: str, staff_unlocked: bool):
    cleaned = (query_text or "").strip()
    if not cleaned:
        st.warning("Pehle koi sawaal likhein ya upar diye gaye topic button par click karein.")
        return

    st.session_state.messages.append({"role": "user", "content": cleaned, "avatar": None})

    agent_name = (
        selected_agent if routing_mode == "Force Agent" else route_agent(cleaned, staff_unlocked)
    )
    agent_img = get_role_image(agent_name)
    avatar_value = str(agent_img) if agent_img else get_role_emoji(agent_name)

    if agent_name == "Principal & Staff Agent" and not staff_unlocked:
        reply = (
            "🔒 **Principal & Staff Agent** PIN-protected hai. Sidebar mein valid Staff PIN daal kar unlock karein.\n\n"
            f"Direct contact: {ESCALATION_PHONE} | {ESCALATION_EMAIL}"
        )
    else:
        role_desc = ROLE_CONFIG[agent_name]["role"]
        system_prompt = (
            f"You are the {agent_name} for Sultan Ul Uloom High School. "
            f"Role: {role_desc}\n"
            "Answer strictly using the school knowledge base below. "
            "If exact information is missing, say clearly it is not in the provided records and share "
            f"escalation contact: Phone {ESCALATION_PHONE}, Email {ESCALATION_EMAIL}.\n\n"
            f"KNOWLEDGE BASE:\n{KB_TEXT}\n\n"
            f"QUESTION: {cleaned}"
        )
        with st.spinner(f"{agent_name} jawab taiyar kar raha hai..."):
            reply = generate_answer(system_prompt)

    formatted_reply = f"**[{agent_name}]**\n\n{reply}"
    st.session_state.messages.append({
        "role": "assistant",
        "content": formatted_reply,
        "avatar": avatar_value,
    })

# --- Session State ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "question_input" not in st.session_state:
    st.session_state.question_input = ""

# --- Sidebar (NO Uploader, Live Dropdown Avatar) ---
with st.sidebar:
    st.markdown("### 🏫 School AI Controls")
    st.caption(f"Knowledge Base: **{KB_LABEL}**")

    pin_input = st.text_input("Principal / Staff PIN", type="password", placeholder="Enter PIN")
    staff_unlocked = bool(pin_input and pin_input == STAFF_PIN)
    if staff_unlocked:
        st.success("Staff Mode: Unlocked")
    else:
        st.info("Staff Mode: Locked")

    routing_mode = st.radio("Routing Mode", ["Auto (Main Agent)", "Force Agent"], index=0)
    selected_agent = st.selectbox("Specialist Agent", SPECIALIST_AGENTS, index=0)

    render_role_badge(selected_agent, width=120, caption=f"Selected: {selected_agent}")

    st.divider()
    st.caption(f"Escalation Phone: {ESCALATION_PHONE}")
    st.caption(f"Escalation Email: {ESCALATION_EMAIL}")

# --- Main Header (Always Main Agent Image Next to School Name) ---
col_img, col_title = st.columns([1, 5], vertical_alignment="center")
with col_img:
    render_role_badge("Main Agent", width=110)
with col_title:
    st.title("Sultan Ul Uloom High School — Multi-Agent AI")
    st.caption(f"Active Source: {KB_LABEL}")

# --- Quick Question Chips ---
st.markdown("**Quick Topics:**")
chip_cols = st.columns(2)
for idx, sample_q in enumerate(QUICK_QUESTIONS):
    with chip_cols[idx % 2]:
        if st.button(sample_q, key=f"quick_q_{idx}", use_container_width=True):
            st.session_state.question_input = sample_q
            submit_question(sample_q, routing_mode, selected_agent, staff_unlocked)
            st.rerun()

# --- Ask Question Box + Button ---
with st.form("ask_question_form", clear_on_submit=False):
    typed_q = st.text_input(
        "Apna sawaal likhein",
        key="question_input",
        placeholder="Admission, fees, syllabus, library, attendance, exams, transport, ya events poochein...",
    )
    btn_col1, btn_col2 = st.columns([2, 1])
    with btn_col1:
        ask_clicked = st.form_submit_button("Ask Question", type="primary", use_container_width=True)
    with btn_col2:
        clear_clicked = st.form_submit_button("Clear Chat", use_container_width=True)

if clear_clicked:
    st.session_state.messages = []
    st.session_state.question_input = ""
    st.rerun()

if ask_clicked:
    submit_question(typed_q, routing_mode, selected_agent, staff_unlocked)
    st.rerun()

# --- Chat History ---
for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar=msg.get("avatar")):
        st.markdown(msg["content"])
