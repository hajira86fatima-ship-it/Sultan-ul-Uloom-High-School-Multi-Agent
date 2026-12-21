import os
import re
import urllib.parse
from pathlib import Path
import streamlit as st
from pypdf import PdfReader
from google import genai

st.set_page_config(
    page_title="Sultan Ul Uloom Public School — Multi-Agent AI",
    page_icon="🏫",
    layout="wide",
)

# --- Elegant Theme CSS (Cream, Emerald Green & Champagne Gold) ---
st.markdown(
    """
    <style>
        .stApp {
            background: linear-gradient(160deg, #faf7f0 0%, #f3efe4 48%, #e9f2ed 100%);
            color: #16261f;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #133b2e 0%, #0d281f 100%);
            border-right: 2px solid #d4af6a;
        }
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] .stMarkdown,
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
            color: #f8f5ee !important;
        }
        [data-testid="stSidebar"] input {
            color: #16261f !important;
            background-color: #ffffff !important;
        }
        .staff-badge-locked {
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid #d4af6a;
            color: #f8f5ee;
            border-radius: 10px;
            padding: 8px 12px;
            font-size: 0.9rem;
            font-weight: 600;
            margin: 6px 0 12px 0;
        }
        .staff-badge-unlocked {
            background: #1f7a5c;
            border: 1px solid #f0d496;
            color: #ffffff;
            border-radius: 10px;
            padding: 8px 12px;
            font-size: 0.9rem;
            font-weight: 600;
            margin: 6px 0 12px 0;
        }
        .school-hero {
            background: linear-gradient(120deg, #ffffff 0%, #fdfaf3 65%, #eef6f1 100%);
            border: 1.5px solid #d4af6a;
            border-left: 7px solid #155e47;
            border-radius: 18px;
            padding: 18px 24px;
            box-shadow: 0 10px 26px rgba(19, 59, 46, 0.08);
            margin-bottom: 14px;
        }
        .school-hero h1 {
            color: #123c2e !important;
            margin: 0 !important;
            font-size: 2rem !important;
            font-weight: 700 !important;
        }
        .school-sub {
            color: #5a6b62;
            font-size: 0.92rem;
            margin-top: 4px;
        }
        .route-banner {
            background: #133b2e;
            color: #fffdf7;
            border: 1px solid #d4af6a;
            border-radius: 12px;
            padding: 10px 14px;
            margin: 10px 0;
            font-weight: 600;
        }
        .whatsapp-box {
            background: #ffffff;
            border: 1px solid #c9ab6b;
            border-left: 5px solid #1f7a5c;
            border-radius: 14px;
            padding: 14px 16px;
            margin-top: 14px;
        }
        .whatsapp-btn {
            display: inline-block;
            background: #1f7a5c;
            color: #ffffff !important;
            text-decoration: none;
            font-weight: 600;
            padding: 10px 16px;
            border-radius: 10px;
            border: 1px solid #d4af6a;
        }
        [data-testid="stFormSubmitButton"] > button[kind="primary"] {
            background: linear-gradient(90deg, #155e47 0%, #1f7a5c 100%) !important;
            color: #fffdf7 !important;
            border: 1px solid #d4af6a !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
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
WHATSAPP_NUMBER = re.sub(r"\D+", "", get_secret("WHATSAPP_NUMBER", f"91{ESCALATION_PHONE}"))

MODEL_FALLBACKS = [m for m in [PRIMARY_MODEL, "gemini-3.5-flash-lite", "gemini-3-flash", "gemini-3-pro"] if m]

BASE_DIR = Path(__file__).resolve().parent
SEARCH_DIRS = [
    BASE_DIR / "Sultan_ul_Uloom_High_School_Multi_Agent",
    BASE_DIR,
    BASE_DIR / "assets",
    BASE_DIR / "data",
    BASE_DIR / "images",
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

def build_fee_text(rows: list[dict]) -> str:
    lines = [
        "Sultan Ul Uloom Public School - Syed Ali Chabutra, Hyd. (Fee Structure 2026-2027):",
        "Admission Policy Note: Admissions start in March (NOT June).",
    ]
    for r in rows:
        lines.append(
            f"- {r['Class']}: {r['Fee (2026-2027)']} "
            f"(Application Form: {r['Application Form']}, Registration Fee: {r['Registration Fee']})"
        )
    return "\n".join(lines)

FEE_STRUCTURE_TEXT = build_fee_text(FEE_STRUCTURE_ROWS)

ROLE_CONFIG = {
    "Main Agent": {"role": "Search the school knowledge base and route every query to the right specialist agent.", "emoji": "🏫", "keys": ["main_router_agent", "main_agent", "multi_agent", "school_logo", "logo"]},
    "Admissions Agent": {"role": "Admissions (starting in March, not June), age eligibility, documents, forms, TC, visits.", "emoji": "🎓", "keys": ["admissions_agent", "admission_agent", "admissions"]},
    "Fees & Accounts Agent": {"role": "Class-wise 2026-2027 fees, concessions, late fees, receipts, payment rules.", "emoji": "💳", "keys": ["finance_admin_agent", "fees_agent", "accounts_agent", "fees"]},
    "Academics & Syllabus Agent": {"role": "Classes, subjects, timetables, exams, homework, labs, grading rules.", "emoji": "📚", "keys": ["academic_agent", "examination_agent", "academics_agent", "academics"]},
    "Library & Attendance Agent": {"role": "Library timings, book issues, fines, attendance %, medical leave, ID cards.", "emoji": "📖", "keys": ["library_agent", "attendance_agent", "library"]},
    "Transport & Events Agent": {"role": "Buses, routes, stops, timings, uniform, holidays, school events.", "emoji": "🚌", "keys": ["events_agent", "parent_communication_agent", "support_agent", "transport_agent"]},
    "Principal & Staff Agent": {"role": "Internal circulars, staff policies, duty rosters, notices (PIN 2026).", "emoji": "👔", "keys": ["principal_staff_agent", "principal_agent", "staff_agent"]},
}

SPECIALIST_AGENTS = [k for k in ROLE_CONFIG.keys() if k != "Main Agent"]

@st.cache_data(show_spinner=False)
def index_repo_images() -> list[tuple[str, Path]]:
    found, seen = [], set()
    for d in SEARCH_DIRS:
        if d.exists() and d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file() and p.suffix.lower() in (".jpeg", ".jpg", ".png", ".webp"):
                    rp = str(p.resolve())
                    if rp not in seen:
                        seen.add(rp)
                        found.append((re.sub(r"[^a-z0-9]+", "_", p.stem.lower()).strip("_"), p))
    return found

REPO_IMAGES = index_repo_images()
IMAGES = {k: p for k, p in REPO_IMAGES}

def get_role_image(role_name: str) -> Path | None:
    for key in ROLE_CONFIG.get(role_name, {}).get("keys", []):
        if key in IMAGES:
            return IMAGES[key]
    return None

def get_role_emoji(role_name: str) -> str:
    return ROLE_CONFIG.get(role_name, {}).get("emoji", "🏫")

def render_role_badge(role_name: str, width: int = 96, caption: str | None = None):
    img = get_role_image(role_name)
    if img:
        st.image(str(img), width=width, caption=caption)
    else:
        st.markdown(f"<div style='font-size:{max(32, width // 2)}px;line-height:1.1;text-align:center;'>{get_role_emoji(role_name)}</div>", unsafe_allow_html=True)
        if caption:
            st.caption(caption)

def normalize_ws(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()

@st.cache_data(show_spinner=False)
def load_full_knowledge_base() -> dict:
    seen, records, sources_used = set(), [], []
    for d in SEARCH_DIRS:
        if d.exists() and d.is_dir():
            for pdf_path in sorted(d.rglob("*.pdf")):
                rp = str(pdf_path.resolve())
                if rp in seen:
                    continue
                seen.add(rp)
                try:
                    reader = PdfReader(str(pdf_path))
                    sources_used.append(f"{pdf_path.name} ({len(reader.pages)}p)")
                    for page_num, page in enumerate(reader.pages, start=1):
                        txt = normalize_ws(page.extract_text() or "")
                        if txt:
                            records.append(f"[{pdf_path.name} | Page {page_num}]\n{txt}")
                except Exception as e:
                    records.append(f"[{pdf_path.name} | Error] {e}")
    chunks = []
    for rec in records:
        if len(rec) <= 1600:
            chunks.append(rec)
        else:
            for start in range(0, len(rec), 1600):
                chunks.append(rec[start:start + 1850])
    return {"sources": sources_used, "chunks": chunks, "count": len(records)}

KB = load_full_knowledge_base()

def retrieve_relevant_context(query: str, max_chunks: int = 18, max_chars: int = 45000) -> str:
    chunks = KB["chunks"]
    if not chunks:
        return ""
    terms = [t for t in re.findall(r"[a-zA-Z0-9]+", query.lower()) if len(t) >= 2]
    scored = sorted(
        [(sum(ch.lower().count(t) * (3 if len(t) >= 4 else 1) for t in terms) + (2 if idx < 3 else 0), idx, ch) for idx, ch in enumerate(chunks)],
        key=lambda x: (-x[0], x[1]),
    )
    selected, used = [], 0
    for score, idx, ch in scored[:max_chunks]:
        if score == 0 and selected:
            break
        if used + len(ch) > max_chars and selected:
            break
        selected.append((idx, ch))
        used += len(ch)
    selected.sort(key=lambda x: x[0])
    return "\n\n---\n\n".join(c for _, c in (selected or [(i, c) for i, c in enumerate(chunks[:8])]))

def route_agent(query: str, staff_unlocked: bool) -> str:
    q = query.lower()
    if any(w in q for w in ["circular", "staff", "principal", "internal", "memo", "faculty", "roster", "duty"]):
        return "Principal & Staff Agent" if staff_unlocked else "Admissions Agent"
    if any(w in q for w in ["fee", "fees", "tuition", "payment", "installment", "scholarship", "structure", "challan", "fine", "concession"]):
        return "Fees & Accounts Agent"
    if any(w in q for w in ["admission", "admissions", "enroll", "enrolment", "age", "eligibility", "document", "documents", "tc", "transfer certificate", "form", "registration", "march", "june", "visit"]):
        return "Admissions Agent"
    if any(w in q for w in ["bus", "transport", "route", "stop", "event", "holiday", "annual day", "uniform", "dress"]):
        return "Transport & Events Agent"
    if any(w in q for w in ["library", "book", "attendance", "absent", "leave", "medical", "id card"]):
        return "Library & Attendance Agent"
    if any(w in q for w in ["syllabus", "exam", "test", "subject", "marks", "timetable", "lab", "homework", "curriculum"]):
        return "Academics & Syllabus Agent"
    return "Admissions Agent"

def generate_answer(prompt_text: str) -> str:
    if not API_KEY:
        return f"GEMINI_API_KEY is not set.\n\nEscalation: Phone {ESCALATION_PHONE} | Email {ESCALATION_EMAIL}"
    client = genai.Client(api_key=API_KEY)
    last_err = ""
    for model_name in MODEL_FALLBACKS:
        try:
            resp = client.models.generate_content(model=model_name, contents=prompt_text)
            if resp and resp.text:
                return resp.text.strip()
        except Exception as e:
            last_err = str(e)
    return f"Unable to fetch response right now ({last_err}).\n\nEscalation: Phone {ESCALATION_PHONE} | Email {ESCALATION_EMAIL}"

# --- Session State ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "active_specialist" not in st.session_state:
    st.session_state.active_specialist = "Admissions Agent"
if "form_nonce" not in st.session_state:
    st.session_state.form_nonce = 0

def submit_question(query_text: str, staff_unlocked: bool):
    cleaned = (query_text or "").strip()
    if not cleaned:
        st.warning("Please type your question in the box above.")
        return

    specialist = route_agent(cleaned, staff_unlocked)
    st.session_state.active_specialist = specialist
    agent_img = get_role_image(specialist)
    avatar_value = str(agent_img) if agent_img else get_role_emoji(specialist)

    if specialist == "Principal & Staff Agent" and not staff_unlocked:
        reply = (
            "🔒 **Principal & Staff Agent** is PIN-protected. Enter the Staff PIN in the sidebar to unlock.\n\n"
            f"Direct contact: {ESCALATION_PHONE} | {ESCALATION_EMAIL}"
        )
    else:
        role_desc = ROLE_CONFIG[specialist]["role"]
        retrieved_kb = retrieve_relevant_context(cleaned)
        system_prompt = (
            f"You are the Main Agent of Sultan Ul Uloom Public School - Syed Ali Chabutra, Hyd., "
            f"connected to the {specialist} for this query.\n"
            f"Specialist Role: {role_desc}\n"
            "IMPORTANT POLICY: Admissions start in MARCH (NOT June). Always state March when mentioning admission start.\n"
            "Use the exact 2026-2027 Fee Structure below for any fee query, and include EVERY small necessary detail "
            f"from the retrieved PDF excerpts. Escalation: Phone {ESCALATION_PHONE}, Email {ESCALATION_EMAIL}.\n\n"
            f"{FEE_STRUCTURE_TEXT}\n\nRETRIEVED PDF / KNOWLEDGE BASE EXCERPTS:\n{retrieved_kb or 'No PDF text extracted yet.'}\n\nQUESTION: {cleaned}"
        )
        with st.spinner(f"Main Agent searching KB & connecting to {specialist}..."):
            reply = generate_answer(system_prompt)

    st.session_state.messages.append({"role": "user", "content": cleaned, "avatar": None})
    st.session_state.messages.append({
        "role": "assistant",
        "content": f"**[Main Agent → {specialist}]**\n\n{reply}",
        "avatar": avatar_value,
    })

# --- Sidebar ---
with st.sidebar:
    st.markdown("### 🏫 School AI Controls")
    st.caption(f"PDF Sections: **{KB['count']}** | Chunks: **{len(KB['chunks'])}**")
    pin_input = st.text_input("Principal / Staff PIN", type="password", placeholder="Enter PIN")
    staff_unlocked = bool(pin_input and pin_input == STAFF_PIN)
    st.markdown(
        '<div class="staff-badge-unlocked">🔓 Staff Mode: Unlocked</div>' if staff_unlocked else '<div class="staff-badge-locked">🔒 Staff Mode: Locked</div>',
        unsafe_allow_html=True,
    )
    st.divider()
    st.caption("Admissions start in **March** (not June).")
    st.caption(f"Phone: {ESCALATION_PHONE}")
    st.caption(f"Email: {ESCALATION_EMAIL}")

# --- Main Header ---
st.markdown('<div class="school-hero">', unsafe_allow_html=True)
col_img, col_title = st.columns([1, 5], vertical_alignment="center")
with col_img:
    render_role_badge("Main Agent", width=110)
with col_title:
    st.markdown("<h1>Sultan Ul Uloom Public School — Multi-Agent AI</h1>", unsafe_allow_html=True)
    st.markdown(
        '<div class="school-sub">Syed Ali Chabutra, Hyd. • Admissions start in <b>March</b> (not June) • Main Agent searches KB & connects to specialist agents</div>',
        unsafe_allow_html=True,
    )
st.markdown("</div>", unsafe_allow_html=True)

# --- Visible Multi-Agent Hub ---
st.markdown("**Connected Multi-Agent Network (Main Agent Hub):**")
row1 = st.columns(3)
row2 = st.columns(3)
for idx, name in enumerate(SPECIALIST_AGENTS):
    target_col = row1[idx] if idx < 3 else row2[idx - 3]
    with target_col:
        with st.container(border=True):
            render_role_badge(name, width=68)
            marker = "✅ " if name == st.session_state.active_specialist else ""
            st.markdown(f"**{marker}Main Agent ↔ {name}**")
            st.caption(ROLE_CONFIG[name]["role"])

# --- Active Connection Banner ---
st.markdown(
    f'<div class="route-banner">🔗 Active Connection: Main Agent ↔ {st.session_state.active_specialist}</div>',
    unsafe_allow_html=True,
)

# --- Empty Question Box + Ask Question + Clear Chat ---
input_key = f"question_input_{st.session_state.form_nonce}"
with st.form("ask_question_form", clear_on_submit=True):
    typed_q = st.text_input(
        "Type your question for Main Agent",
        key=input_key,
        value="",
        placeholder="",
    )
    btn_col1, btn_col2 = st.columns([3, 1])
    with btn_col1:
        ask_clicked = st.form_submit_button("Ask Question", type="primary", use_container_width=True)
    with btn_col2:
        clear_clicked = st.form_submit_button("Clear Chat", use_container_width=True)

if clear_clicked:
    st.session_state.messages = []
    st.session_state.active_specialist = "Admissions Agent"
    st.session_state.form_nonce += 1
    st.rerun()

if ask_clicked:
    submit_question(typed_q, staff_unlocked)
    st.session_state.form_nonce += 1
    st.rerun()

# --- Fee Structure & PDF Coverage Panel ---
with st.expander("💳 Fee Structure (2026-2027) & Loaded Files", expanded=False):
    st.info("Admissions begin in **March** (not June).")
    st.dataframe(FEE_STRUCTURE_ROWS, use_container_width=True, hide_index=True)
    if KB["sources"]:
        st.caption("Loaded Files: " + ", ".join(KB["sources"]))
    st.caption(f"Escalation: {ESCALATION_PHONE} | {ESCALATION_EMAIL}")

# --- Chat History ---
for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar=msg.get("avatar")):
        st.markdown(msg["content"])

# --- WhatsApp Direct Message (English Text Beside Link) ---
default_wa_msg = (
    "Hello Sultan Ul Uloom Public School, I would like to inquire about admissions "
    "(starting in March), the 2026-2027 fee structure, and required documents."
)
wa_url = f"https://wa.me/{WHATSAPP_NUMBER}?text={urllib.parse.quote(default_wa_msg)}"

st.markdown('<div class="whatsapp-box">', unsafe_allow_html=True)
wa_col1, wa_col2 = st.columns([3, 1], vertical_alignment="center")
with wa_col1:
    st.markdown("**WhatsApp Inquiry Message (English):**")
    st.write(default_wa_msg)
with wa_col2:
    st.markdown(f'<a class="whatsapp-btn" href="{wa_url}" target="_blank">💬 Open WhatsApp</a>', unsafe_allow_html=True)
