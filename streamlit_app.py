import json
import os
import re
from pathlib import Path
import streamlit as st
from pypdf import PdfReader
from google import genai

st.set_page_config(
    page_title="Sultan Ul Uloom Public School — Multi-Agent AI",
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

# --- Exact Fee Structure (2026-2027) ---
FEE_STRUCTURE_ROWS = [
    {"Sl. No.": 1, "Class": "Nursery", "Fee (2026-2027)": "700", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 2, "Class": "L.K.G", "Fee (2026-2027)": "1,000", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 3, "Class": "U.K.G", "Fee (2026-2027)": "1,100", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 4, "Class": "I", "Fee (2026-2027)": "1,200", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 5, "Class": "II", "Fee (2026-2027)": "1,300", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 6, "Class": "III & IV", "Fee (2026-2027)": "1,400", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 7, "Class": "V", "Fee (2026-2027)": "1,400", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 8, "Class": "VI", "Fee (2026-2027)": "1,500", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 9, "Class": "VII", "Fee (2026-2027)": "1,500", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 10, "Class": "VIII", "Fee (2026-2027)": "1,700", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 11, "Class": "IX", "Fee (2026-2027)": "1,700", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 12, "Class": "X", "Fee (2026-2027)": "1,700", "Application Form": "200", "Registration Fee": "300"},
    {"Sl. No.": 13, "Class": "ORPHAN", "Fee (2026-2027)": "400", "Application Form": "200", "Registration Fee": "300"},
]

FEE_STRUCTURE_TEXT = (
    "Sultan Ul Uloom Public School - Syed Ali Chabutra, Hyd. (Fee Structure 2026-2027):\n"
    + "\n".join(
        f"- {r['Class']}: {r['Fee (2026-2027)']} "
        f"(Application Form: {r['Application Form']}, Registration Fee: {r['Registration Fee']})"
        for r in FEE_STRUCTURE_ROWS
    )
)

# --- Strict Role -> Image Keys -> Emoji Fallback ---
ROLE_CONFIG = {
    "Main Agent": {
        "role": "Coordinate routing across all school departments and display the school identity.",
        "emoji": "🏫",
        "keys": ["main_agent", "main", "school_logo", "logo", "principal_main", "header", "director_agent"],
    },
    "Admissions Agent": {
        "role": "Handle admissions, age eligibility, documents, forms, TC, and campus visits.",
        "emoji": "🎓",
        "keys": ["admissions_agent", "admission_agent", "admissions", "admission"],
    },
    "Fees & Accounts Agent": {
        "role": "Handle class-wise fees, fee schedules, concessions, late fees, receipts, and payment rules.",
        "emoji": "💳",
        "keys": ["fees_agent", "accounts_agent", "finance_agent", "fees", "accounts"],
    },
    "Academics & Syllabus Agent": {
        "role": "Handle classes, subjects, timetables, exams, homework, labs, and grading rules.",
        "emoji": "📚",
        "keys": ["academic_agent", "academics_agent", "syllabus_agent", "academics", "exam_agent"],
    },
    "Library & Attendance Agent": {
        "role": "Handle library timings, book issues, late fines, attendance %, medical leave, and ID cards.",
        "emoji": "📖",
        "keys": ["library_agent", "attendance_agent", "library", "attendance"],
    },
    "Transport & Events Agent": {
        "role": "Handle school buses, routes, stops, timings, uniform, holidays, and school events.",
        "emoji": "🚌",
        "keys": ["transport_agent", "events_agent", "transport", "events"],
    },
    "Principal & Staff Agent": {
        "role": "Handle internal circulars, staff policies, duty rosters, and administrative notices (PIN-protected).",
        "emoji": "👔",
        "keys": ["principal_agent", "staff_agent", "admin_agent", "principal", "staff"],
    },
}

SPECIALIST_AGENTS = [k for k in ROLE_CONFIG.keys() if k != "Main Agent"]

QUICK_QUESTIONS = [
    "fee structure class wise batao",
    "Admission age eligibility, TC aur required documents kya hain?",
    "Timings, uniform, library fines, attendance % aur exam rules bataiye.",
    "Transport routes, holidays, events aur staff circulars bataiye.",
]

# --- Index Images Strictly by Normalized Filename ---
@st.cache_data(show_spinner=False)
def index_repo_images() -> dict[str, Path]:
    found: dict[str, Path] = {}
    exts = (".jpeg", ".jpg", ".png", ".webp")
    for d in SEARCH_DIRS:
        if d.exists() and d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file() and p.suffix.lower() in exts:
                    key = re.sub(r"[^a-z0-9]+", "_", p.stem.lower()).strip("_")
                    found.setdefault(key, p)
    return found

IMAGES = index_repo_images()

def get_role_image(role_name: str, allow_any_fallback: bool = False) -> Path | None:
    cfg = ROLE_CONFIG.get(role_name, {})
    for key in cfg.get("keys", []):
        if key in IMAGES:
            return IMAGES[key]
    if allow_any_fallback and IMAGES:
        return next(iter(IMAGES.values()))
    return None

def get_role_emoji(role_name: str) -> str:
    return ROLE_CONFIG.get(role_name, {}).get("emoji", "🏫")

def render_role_badge(role_name: str, width: int = 110, caption: str | None = None, allow_any_fallback: bool = False):
    img = get_role_image(role_name, allow_any_fallback=allow_any_fallback)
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

# --- Full PDF & Repo Knowledge Base Loader (NO Truncation Loss, NO UI Uploader) ---
def normalize_ws(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

@st.cache_data(show_spinner=False)
def load_full_knowledge_base() -> dict:
    seen_resolved = set()
    records = []
    sources_used = []

    for d in SEARCH_DIRS:
        if d.exists() and d.is_dir():
            for pdf_path in sorted(d.rglob("*.pdf")):
                rp = str(pdf_path.resolve())
                if rp in seen_resolved:
                    continue
                seen_resolved.add(rp)
                try:
                    reader = PdfReader(str(pdf_path))
                    sources_used.append(f"{pdf_path.name} ({len(reader.pages)}p)")
                    for page_num, page in enumerate(reader.pages, start=1):
                        txt = normalize_ws(page.extract_text() or "")
                        if txt:
                            records.append(f"[{pdf_path.name} | Page {page_num}]\n{txt}")
                except Exception as e:
                    records.append(f"[{pdf_path.name} | Error] {e}")

    for d in SEARCH_DIRS:
        if not d.exists() or not d.is_dir():
            continue
        for ext in ("*.txt", "*.md", "*.csv", "*.json"):
            for f in sorted(d.glob(ext)):
                rp = str(f.resolve())
                if rp in seen_resolved:
                    continue
                seen_resolved.add(rp)
                try:
                    raw = f.read_text(encoding="utf-8", errors="ignore")
                    if f.suffix.lower() == ".json":
                        txt = normalize_ws(json.dumps(json.loads(raw), indent=2))
                    else:
                        txt = normalize_ws(raw)
                    if txt:
                        records.append(f"[{f.name}]\n{txt}")
                        sources_used.append(f.name)
                except Exception:
                    continue

    chunks = []
    step = 1600
    overlap = 250
    for rec in records:
        if len(rec) <= step:
            chunks.append(rec)
        else:
            start = 0
            while start < len(rec):
                chunks.append(rec[start:start + step + overlap])
                start += step

    return {
        "sources": sources_used,
        "chunks": chunks,
        "count": len(records),
    }

KB = load_full_knowledge_base()

def retrieve_relevant_context(query: str, max_chunks: int = 18, max_chars: int = 45000) -> str:
    chunks = KB["chunks"]
    if not chunks:
        return ""
    terms = [t for t in re.findall(r"[a-zA-Z0-9]+", query.lower()) if len(t) >= 2]
    scored = []
    for idx, ch in enumerate(chunks):
        low = ch.lower()
        score = sum(low.count(t) * (3 if len(t) >= 4 else 1) for t in terms)
        if idx < 3:
            score += 2
        scored.append((score, idx, ch))
    scored.sort(key=lambda x: (-x[0], x[1]))

    selected = []
    used = 0
    for score, idx, ch in scored[:max_chunks]:
        if score == 0 and selected:
            break
        if used + len(ch) > max_chars and selected:
            break
        selected.append((idx, ch))
        used += len(ch)

    selected.sort(key=lambda x: x[0])
    if not selected:
        selected = [(i, c) for i, c in enumerate(chunks[:min(8, len(chunks))])]
    return "\n\n---\n\n".join(c for _, c in selected)

def route_agent(query: str, staff_unlocked: bool) -> str:
    q = query.lower()
    if any(w in q for w in ["circular", "staff", "principal", "internal", "memo", "faculty", "roster", "duty"]):
        return "Principal & Staff Agent" if staff_unlocked else "Admissions Agent"
    if any(w in q for w in ["fee", "fees", "tuition", "payment", "installment", "scholarship", "structure", "challan", "fine", "concession"]):
        return "Fees & Accounts Agent"
    if any(w in q for w in ["bus", "transport", "route", "stop", "event", "holiday", "annual day", "uniform", "dress"]):
        return "Transport & Events Agent"
    if any(w in q for w in ["library", "book", "attendance", "absent", "leave", "medical", "id card"]):
        return "Library & Attendance Agent"
    if any(w in q for w in ["syllabus", "exam", "test", "subject", "class", "marks", "timetable", "lab", "homework"]):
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

    agent_name = (
        selected_agent if routing_mode == "Force Agent" else route_agent(cleaned, staff_unlocked)
    )
    agent_img = get_role_image(agent_name, allow_any_fallback=False)
    avatar_value = str(agent_img) if agent_img else get_role_emoji(agent_name)

    if agent_name == "Principal & Staff Agent" and not staff_unlocked:
        reply = (
            "🔒 **Principal & Staff Agent** PIN-protected hai. Sidebar mein valid Staff PIN daal kar unlock karein.\n\n"
            f"Direct contact: {ESCALATION_PHONE} | {ESCALATION_EMAIL}"
        )
    else:
        role_desc = ROLE_CONFIG[agent_name]["role"]
        retrieved_kb = retrieve_relevant_context(cleaned)
        system_prompt = (
            f"You are the {agent_name} for Sultan Ul Uloom Public School - Syed Ali Chabutra, Hyd.\n"
            f"Role: {role_desc}\n"
            "Use the exact 2026-2027 Fee Structure below for any fee query, and include EVERY small "
            "necessary detail found in the retrieved PDF excerpts (dates, numbers, rules, exceptions, "
            "documents, page numbers) without skipping minor items. "
            f"If something is missing, share escalation contact: Phone {ESCALATION_PHONE}, Email {ESCALATION_EMAIL}.\n\n"
            f"{FEE_STRUCTURE_TEXT}\n\n"
            f"RETRIEVED PDF / KNOWLEDGE BASE EXCERPTS:\n{retrieved_kb or 'No PDF text extracted yet.'}\n\n"
            f"QUESTION: {cleaned}"
        )
        with st.spinner(f"{agent_name} poori detail nikaal raha hai..."):
            reply = generate_answer(system_prompt)

    st.session_state.messages.append({"role": "user", "content": cleaned, "avatar": None})
    st.session_state.messages.append({
        "role": "assistant",
        "content": f"**[{agent_name}]**\n\n{reply}",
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
    st.caption(f"PDF Sections: **{KB['count']}** | Chunks: **{len(KB['chunks'])}**")

    pin_input = st.text_input("Principal / Staff PIN", type="password", placeholder="Enter PIN")
    staff_unlocked = bool(pin_input and pin_input == STAFF_PIN)
    if staff_unlocked:
        st.success("Staff Mode: Unlocked")
    else:
        st.info("Staff Mode: Locked")

    routing_mode = st.radio("Routing Mode", ["Auto (Main Agent)", "Force Agent"], index=0)
    selected_agent = st.selectbox("Specialist Agent", SPECIALIST_AGENTS, index=0)

    # Dropdown badalte hi turant usi Specialist Agent ki image/avatar dikhegi
    render_role_badge(selected_agent, width=120, caption=f"Selected: {selected_agent}", allow_any_fallback=False)

    st.divider()
    st.caption(f"Escalation Phone: {ESCALATION_PHONE}")
    st.caption(f"Escalation Email: {ESCALATION_EMAIL}")

# --- Main Header (Main Agent Image Always Next to School Name) ---
col_img, col_title = st.columns([1, 5], vertical_alignment="center")
with col_img:
    render_role_badge("Main Agent", width=115, allow_any_fallback=True)
with col_title:
    st.title("Sultan Ul Uloom Public School — Multi-Agent AI")
    st.caption("Active Source: Sultan Ul Uloom Knowledge Base")

# --- Fee Structure & PDF Coverage Panel ---
with st.expander("💳 Fee Structure (2026-2027) & Loaded Files", expanded=False):
    st.dataframe(FEE_STRUCTURE_ROWS, use_container_width=True, hide_index=True)
    if KB["sources"]:
        st.caption("Loaded Files: " + ", ".join(KB["sources"]))
    st.caption(f"Escalation: {ESCALATION_PHONE} | {ESCALATION_EMAIL}")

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

# --- Chat History (Strictly Chronological: Q1, A1, Q2, A2) ---
for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar=msg.get("avatar")):
        st.markdown(msg["content"])
