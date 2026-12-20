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
        [data-testid="stSidebar"] div[data-baseweb="select"] > div {
            background-color: #ffffff !important;
            color: #16261f !important;
        }
        [data-testid="stSidebar"] div[data-baseweb="select"] span {
            color: #16261f !important;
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
        [data-testid="stExpander"] {
            background: rgba(255, 255, 255, 0.88);
            border: 1px solid #dcc28d;
            border-radius: 14px;
        }
        [data-testid="stChatMessage"] {
            background: rgba(255, 255, 255, 0.92);
            border: 1px solid #e6dcc6;
            border-radius: 16px;
            padding: 12px 16px;
            box-shadow: 0 4px 14px rgba(19, 59, 46, 0.05);
            margin-bottom: 10px;
        }
        div.stButton > button,
        div[data-testid="stFormSubmitButton"] > button {
            background: #ffffff;
            color: #123c2e;
            border: 1px solid #c9ab6b;
            border-radius: 12px;
            font-weight: 600;
            min-height: 44px;
            opacity: 1 !important;
            visibility: visible !important;
            transition: all 0.2s ease;
        }
        div.stButton > button:hover,
        div[data-testid="stFormSubmitButton"] > button:hover {
            background: #edf5f0;
            border-color: #155e47;
        }
        div[data-testid="stFormSubmitButton"] > button[kind="primary"] {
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

MODEL_FALLBACKS = [
    m for m in [PRIMARY_MODEL, "gemini-3.5-flash-lite", "gemini-3-flash", "gemini-3-pro"]
    if m
]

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
    {"Sl. No