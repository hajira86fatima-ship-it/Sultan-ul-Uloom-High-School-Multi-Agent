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

# --- Auto-Load Knowledge Base from Repo (NO UI Uploader) ---
@st.cache_data(show_spinner=False)
def load_school_knowledge_base() -> tuple[str, str]:
    base_dir = Path(__file__).resolve().parent
    candidate_dirs = [
        base_dir,
        base_dir / "data",
        base_dir / "Sultan_ul_Uloom_High_School_Multi_Agent",
        base_dir / "Sultan_ul_Uloom_High_School_Multi_Agent" / "data",
    ]

    pdf_files = []
    for d in candidate_dirs:
        if d.exists() and d.is_dir():
            pdf_files.extend(sorted(d.glob("*.pdf")))

    chunks = []
    sources_used = []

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
                sources_used.append(pdf_path.name)
        except Exception:
            continue

    # Also read any text/csv/json fallback files inside repo data dirs
    for d in candidate_dirs:
        if not d.exists() or not d.is_dir():
            continue
        for ext in ("*.txt", "*.md", "*.csv", "*.json"):
            for f in sorted(d.glob(ext))[:10]:
                try:
                    content = f.read_text(encoding="utf-8", errors="ignore").strip()
                    if content:
                        chunks.append(f"=== {f.name} ===\n{content[:6000]}")
                        sources_used.append(f.name)
                except Exception:
                    continue

    if not chunks:
        return (
            "School: Sultan Ul Uloom High School. Contact email: "
            f"{ESCALATION_EMAIL}, Phone: {ESCALATION_PHONE}. "
            "No PDF was found inside the repository yet.",
            "Repo Default (No PDF found)",
        )

    combined = "\n\n".join(chunks)
    return combined[:60000], "Sultan Ul Uloom Knowledge Base"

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
    st.markdown("### 🏫 School AI Controls")
    st.caption(f"Knowledge Base: **{KB_LABEL}**")

    pin_input = st.text_input("Principal / Staff PIN", type="password", placeholder="Enter PIN")
    staff_unlocked = bool(pin_input and pin_input == STAFF_PIN)
    if staff_unlocked:
        st.success("Staff Mode: Unlocked")
    else:
        st.info("Staff Mode: Locked")

    routing_mode = st.radio("Routing Mode", ["Auto (Main Agent)", "Force Agent"], index=0)
    selected_agent = st.selectbox("Specialist Agent", list(AGENTS.keys()), index=0)

    st.divider()
    st.caption(f"Escalation Phone: {ESCALATION_PHONE}")
    st.caption(f"Escalation Email: {ESCALATION_EMAIL}")

# --- Main UI ---
st.title("Sultan Ul Uloom High School — Multi-Agent AI")
st.caption(f"Active Source: {KB_LABEL}")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

user_query = st.chat_input("Admission, fees, syllabus, library, attendance, exams, transport, ya events poochein...")

if user_query:
    st.session_state.messages.append({"role": "user", "content": user_query})
    with st.chat_message("user"):
        st.markdown(user_query)

    agent_name = (
        selected_agent if routing_mode == "Force Agent" else route_agent(user_query, staff_unlocked)
    )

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

    st.session_state.messages.append({"role": "assistant", "content": reply})
    with st.chat_message("assistant"):
        st.markdown(f"**[{agent_name}]**\n\n{reply}")
