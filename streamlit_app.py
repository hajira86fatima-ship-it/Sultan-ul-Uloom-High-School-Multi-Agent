import io
import json
import os
import re
import pandas as pd
import streamlit as st
from google import genai

st.set_page_config(
    page_title="Sultan Ul Uloom High School — 1-PDF Multi-Agent AI",
    page_icon="🏫",
    layout="wide",
)

# --- API Client & Model Config ---
api_key = st.secrets.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY")
if not api_key:
    st.error("GEMINI_API_KEY missing hai. Streamlit Cloud Secrets mein set karein.")
    st.stop()

client = genai.Client(api_key=api_key)
PRIMARY_MODEL = (
    st.secrets.get("GEMINI_MODEL")
    or os.getenv("GEMINI_MODEL")
    or "gemini-3.5-flash-lite"
)
FALLBACK_MODELS = [PRIMARY_MODEL, "gemini-3-flash", "gemini-3-pro"]

ESCALATION_PHONE = st.secrets.get("ESCALATION_PHONE", "8919365035")
ESCALATION_EMAIL = st.secrets.get("ESCALATION_EMAIL", "hajira86fatima@gmail.com")
STAFF_PIN_EXPECTED = st.secrets.get("STAFF_PIN", "2026")


def generate_with_fallback(prompt_text: str) -> str:
    last_error = None
    for model_id in dict.fromkeys(FALLBACK_MODELS):
        try:
            resp = client.models.generate_content(
                model=model_id,
                contents=prompt_text,
            )
            if resp and resp.text:
                return resp.text
        except Exception as e:
            last_error = e
            continue
    return f"Model call fail ho gaya ({last_error}). Streamlit Secrets mein GEMINI_MODEL check karein."


# --- Safe Data Loaders ---
def load_json(path: str, fallback: dict) -> dict:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return fallback


def load_library_csv(path: str) -> str:
    if os.path.exists(path):
        df = pd.read_csv(path)
        return df.to_string(index=False)
    return "LIB-101 | Science Class 8 Textbook | Available | N/A"


def extract_pdf_text(uploaded_file) -> str:
    raw_bytes = uploaded_file.getvalue()
    # 1) Try pypdf
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        pages = []
        for idx, page in enumerate(reader.pages, start=1):
            txt = (page.extract_text() or "").strip()
            if txt:
                pages.append(f"[Page {idx}]\n{txt}")
        if pages:
            return "\n\n".join(pages)
    except Exception:
        pass

    # 2) Fallback: plain text decode if needed
    try:
        return raw_bytes.decode("utf-8", errors="ignore").strip()
    except Exception:
        return ""


KEYWORDS_MAP = {
    "ADMISSIONS_AGENT": ["admission", "eligib", "age", "document", "tc", "birth certificate", "campus visit"],
    "ACADEMIC_AGENT": ["syllabus", "subject", "chapter", "quiz", "viva", "homework", "notes"],
    "FINANCE_ADMIN_AGENT": ["fee", "fees", "payment", "upi", "installment", "timing", "uniform", "leave", "re-exam"],
    "SUPPORT_AGENT": ["notice", "holiday", "complaint", "helpdesk", "escalation"],
    "LIBRARY_AGENT": ["library", "book", "catalogue", "issue", "return", "due date", "fine"],
    "PRINCIPAL_STAFF_AGENT": ["principal", "staff", "circular", "agenda", "meeting", "internal", "summary"],
    "ATTENDANCE_AGENT": ["attendance", "absent", "present", "75%", "leave record"],
    "EXAMINATION_AGENT": ["exam", "examination", "timetable", "hall ticket", "result", "grading"],
    "TRANSPORT_AGENT": ["transport", "bus", "route", "pickup", "drop", "driver"],
    "PARENT_COMMUNICATION_AGENT": ["parent", "ptm", "communication", "broadcast", "feedback", "whatsapp"],
    "EVENTS_AGENT": ["event", "sports", "cultural", "annual day", "competition", "club"],
}


def build_pdf_slices(pdf_text: str, max_total_chars: int = 36000) -> dict:
    trimmed = pdf_text[:max_total_chars]
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", trimmed) if p.strip()]
    slices = {}
    for agent_key, words in KEYWORDS_MAP.items():
        matched = [p for p in paragraphs if any(w in p.lower() for w in words)]
        slices[agent_key] = "\n\n".join(matched[:8]) if matched else trimmed[:4500]
    return slices


FALLBACK_DATA = {
    "admissions": load_json("data/admissions.json", {"session": "2026-27", "docs": ["Birth Certificate", "TC", "Photos"]}),
    "finance": load_json("data/finance_admin.json", {"timings": "8:00 AM - 2:00 PM", "leave_policy": "Written application required"}),
    "notices": load_json("data/notices.json", {"announcements": [{"title": "PTM", "date": "2026-12-26"}]}),
    "staff": load_json("data/staff_summary.json", {"active_admission_enquiries": 14, "pending_staff_leave_requests": 2}),
    "attendance": load_json("data/attendance.json", {"minimum_required": "75%", "absent_alert": "Notify before 8:30 AM"}),
    "exams": load_json("data/examinations.json", {"grading": "A+ to D", "hall_ticket": "Clearance required"}),
    "transport": load_json("data/transport.json", {"routes": "Route-based buses subject to seat availability"}),
    "comms": load_json("data/parent_comms.json", {"channel": "Official noticeboard & PTM desk"}),
    "events": load_json("data/events.json", {"upcoming": "Annual Sports & Cultural Meet"}),
    "library": load_library_csv("data/library_books.csv"),
}


def resolve_avatar(key: str):
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        candidate = os.path.join("assets", f"{key}{ext}")
        if os.path.exists(candidate):
            return candidate
    return "🤖"


SPECIALIST_KEYS = list(KEYWORDS_MAP.keys())
AGENT_NAMES = {
    "MAIN_ROUTER_AGENT": "Main Orchestrator",
    "ADMISSIONS_AGENT": "Admissions Agent",
    "ACADEMIC_AGENT": "Academic & Tutor Agent",
    "FINANCE_ADMIN_AGENT": "Finance & Admin Agent",
    "SUPPORT_AGENT": "Parent Support & Notice Agent",
    "LIBRARY_AGENT": "Library Agent",
    "PRINCIPAL_STAFF_AGENT": "Principal & Staff Agent",
    "ATTENDANCE_AGENT": "Attendance Agent",
    "EXAMINATION_AGENT": "Examination Agent",
    "TRANSPORT_AGENT": "Transport Agent",
    "PARENT_COMMUNICATION_AGENT": "Parent Communication Agent",
    "EVENTS_AGENT": "Events & Activities Agent",
}

# --- Sidebar: 1-PDF Upload + PIN + Escalation ---
with st.sidebar:
    main_avatar = resolve_avatar("MAIN_ROUTER_AGENT")
    if main_avatar != "🤖":
        st.image(main_avatar, width=90)
    st.title("🏫 School AI Controls")

    uploaded_pdf = st.file_uploader(
        "📄 Ek PDF Upload Karein (Sab Agents Ke Liye)",
        type=["pdf"],
        help="Master SRS / School Handbook / Prospectus PDF upload karte hi sab agents usi se jawab denge.",
    )

    if uploaded_pdf is not None:
        pdf_text = extract_pdf_text(uploaded_pdf)
        st.session_state["master_pdf_name"] = uploaded_pdf.name
        st.session_state["master_pdf_text"] = pdf_text
        st.session_state["master_pdf_slices"] = build_pdf_slices(pdf_text)
        st.success(f"Loaded: {uploaded_pdf.name} ({len(pdf_text):,} chars)")

    staff_pin = st.text_input("Principal / Staff PIN", type="password")
    is_staff_verified = staff_pin == STAFF_PIN_EXPECTED
    st.caption("🟢 Staff Mode: Unlocked" if is_staff_verified else "🔒 Staff Mode: Locked")

    routing_mode = st.radio("Routing Mode", ["Auto (Main Agent)", "Force Agent"])
    forced_agent = st.selectbox(
        "Specialist Agent",
        SPECIALIST_KEYS,
        format_func=lambda k: AGENT_NAMES[k],
    )

    st.divider()
    st.markdown(f"**WhatsApp / Call:** `{ESCALATION_PHONE}`")
    st.markdown(f"**Email Alerts:** `{ESCALATION_EMAIL}`")
    st.link_button("💬 Escalate on WhatsApp", f"https://wa.me/91{ESCALATION_PHONE}")


def get_agent_context(agent_key: str) -> str:
    slices = st.session_state.get("master_pdf_slices")
    if slices and st.session_state.get("master_pdf_text"):
        pdf_name = st.session_state.get("master_pdf_name", "uploaded.pdf")
        return f"[Source PDF: {pdf_name}]\n{slices.get(agent_key, '')}"

    fallback_map = {
        "ADMISSIONS_AGENT": json.dumps(FALLBACK_DATA["admissions"]),
        "ACADEMIC_AGENT": "Use syllabus notes if provided; otherwise clearly state missing syllabus info.",
        "FINANCE_ADMIN_AGENT": json.dumps(FALLBACK_DATA["finance"]),
        "SUPPORT_AGENT": json.dumps(FALLBACK_DATA["notices"]),
        "LIBRARY_AGENT": FALLBACK_DATA["library"],
        "PRINCIPAL_STAFF_AGENT": json.dumps(FALLBACK_DATA["staff"]),
        "ATTENDANCE_AGENT": json.dumps(FALLBACK_DATA["attendance"]),
        "EXAMINATION_AGENT": json.dumps(FALLBACK_DATA["exams"]),
        "TRANSPORT_AGENT": json.dumps(FALLBACK_DATA["transport"]),
        "PARENT_COMMUNICATION_AGENT": json.dumps(FALLBACK_DATA["comms"]),
        "EVENTS_AGENT": json.dumps(FALLBACK_DATA["events"]),
    }
    return f"[Fallback Data]\n{fallback_map.get(agent_key, '')}"


def route_query(user_msg: str) -> str:
    router_prompt = f"""
Classify the user's message into EXACTLY ONE key from:
{", ".join(SPECIALIST_KEYS)}

Message: {user_msg}
Reply with only the exact key.
"""
    key = generate_with_fallback(router_prompt).strip().upper()
    return key if key in SPECIALIST_KEYS else "SUPPORT_AGENT"


def run_specialist(agent_key: str, user_msg: str) -> str:
    if agent_key == "PRINCIPAL_STAFF_AGENT" and not is_staff_verified:
        return (
            "🔒 Principal & Staff Agent ke internal reports/circulars ke liye sidebar mein valid PIN dalein. "
            f"Urgent escalation: WhatsApp/Call {ESCALATION_PHONE} ya Email {ESCALATION_EMAIL}."
        )

    context = get_agent_context(agent_key)
    prompt = (
        f"You are {AGENT_NAMES[agent_key]} for Sultan Ul Uloom High School.\n"
        "Ground your answer strictly in the provided context below. If exact details are missing, say so clearly "
        f"and mention WhatsApp/Call {ESCALATION_PHONE} or Email {ESCALATION_EMAIL} for verification.\n\n"
        f"CONTEXT:\n{context}\n\n"
        f"USER QUERY: {user_msg}"
    )
    return generate_with_fallback(prompt)


# --- Header & Chat UI ---
col1, col2 = st.columns([1, 9])
with col1:
    if main_avatar != "🤖":
        st.image(main_avatar, width=70)
with col2:
    st.title("Sultan Ul Uloom High School — 1-PDF Multi-Agent AI")
    active_doc = st.session_state.get("master_pdf_name")
    st.caption(
        f"Active Master PDF: **{active_doc}**"
        if active_doc
        else "Active Source: Fallback `data/` files (Sidebar se 1 PDF upload karte hi sab agents usi se kaam karenge)"
    )

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    if msg["role"] == "assistant":
        agent_key = msg.get("agent", "MAIN_ROUTER_AGENT")
        with st.chat_message("assistant", avatar=resolve_avatar(agent_key)):
            st.markdown(f"**{AGENT_NAMES[agent_key]}** (`{agent_key}`)")
            st.markdown(msg["content"])
    else:
        with st.chat_message("user"):
            st.markdown(msg["content"])

prompt = st.chat_input(
    "Admission, fees, syllabus, library, attendance, exams, transport, events, ya staff circular poochein..."
)
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    selected_agent = forced_agent if routing_mode == "Force Agent" else route_query(prompt)
    answer = run_specialist(selected_agent, prompt)

    st.session_state.messages.append({"role": "assistant", "content": answer, "agent": selected_agent})
    with st.chat_message("assistant", avatar=resolve_avatar(selected_agent)):
        st.markdown(f"**{AGENT_NAMES[selected_agent]}** (`{selected_agent}`)")
        st.markdown(answer)
