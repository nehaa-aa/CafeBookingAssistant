import streamlit as st
import pandas as pd
import sqlite3

# PDF Processing
from PyPDF2 import PdfReader

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:
    from langchain.text_splitter import RecursiveCharacterTextSplitter

from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from tools import save_to_db, send_email_tool, extract_details
import json
import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Café Booking Assistant", layout="wide", page_icon="☕")

# ── Palette ────────────────────────────────────────────────────────────────────
# Kombu   #4C3C19   darkest brown
# Moss    #354024   dark green
# Tan     #889063   mid olive
# Bone    #CFBB99   warm sand
# Linen   #E5D7C4   lightest cream

# ── Global CSS ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── Google Fonts ── */
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@500;700&family=Lato:wght@300;400;600&display=swap');

/* ── Root variables ── */
:root {
    --kombu:  #4C3C19;
    --moss:   #354024;
    --tan:    #889063;
    --bone:   #CFBB99;
    --linen:  #E5D7C4;
}

/* ── App background ── */
.stApp {
    background-color: var(--linen);
    font-family: 'Lato', sans-serif;
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background-color: var(--kombu) !important;
    border-right: 3px solid var(--tan);
}
[data-testid="stSidebar"] * {
    color: var(--bone) !important;
    font-family: 'Lato', sans-serif !important;
}
[data-testid="stSidebar"] .stRadio label {
    font-size: 1rem;
    letter-spacing: 0.04em;
    padding: 6px 0;
}
[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label:hover {
    color: var(--linen) !important;
}

/* ── Sidebar logo / header area ── */
[data-testid="stSidebar"]::before {
    content: "☕  CAFÉ BOOKING";
    display: block;
    font-family: 'Playfair Display', serif;
    font-size: 1.15rem;
    font-weight: 700;
    color: var(--bone);
    letter-spacing: 0.12em;
    text-align: center;
    padding: 28px 16px 20px;
    border-bottom: 1px solid var(--tan);
    margin-bottom: 12px;
}

/* ── Main headings ── */
h1, h2, h3 {
    font-family: 'Playfair Display', serif !important;
    color: var(--kombu) !important;
}
h1 { font-size: 2.2rem !important; letter-spacing: -0.01em; }
h2 { font-size: 1.5rem !important; }

/* ── Chat container background ── */
[data-testid="stChatMessageContent"] {
    background-color: var(--bone) !important;
    border-radius: 12px !important;
    padding: 12px 16px !important;
    color: var(--kombu) !important;
    font-size: 0.97rem;
    line-height: 1.6;
}

/* ── User vs assistant bubble distinction ── */
[data-testid="stChatMessage"][data-testid*="user"] [data-testid="stChatMessageContent"] {
    background-color: var(--moss) !important;
    color: var(--linen) !important;
}

/* ── Chat avatars ── */
[data-testid="stChatMessage"] img,
[data-testid="stChatMessage"] [data-testid="stChatMessageAvatarIcon"] {
    background-color: var(--tan) !important;
    color: var(--linen) !important;
    border-radius: 50%;
}

/* ── Chat input box ── */
[data-testid="stChatInput"] textarea {
    background-color: var(--bone) !important;
    color: var(--kombu) !important;
    border: 1.5px solid var(--tan) !important;
    border-radius: 12px !important;
    font-family: 'Lato', sans-serif !important;
    font-size: 0.96rem;
}
[data-testid="stChatInput"] textarea:focus {
    border-color: var(--moss) !important;
    box-shadow: 0 0 0 2px rgba(53,64,36,0.18) !important;
}
[data-testid="stChatInput"] button {
    background-color: var(--moss) !important;
    color: var(--linen) !important;
    border-radius: 10px !important;
}
[data-testid="stChatInput"] button:hover {
    background-color: var(--kombu) !important;
}

/* ── File uploader ── */
[data-testid="stFileUploader"] {
    background-color: var(--bone) !important;
    border: 1.5px dashed var(--tan) !important;
    border-radius: 12px !important;
    padding: 12px !important;
    color: var(--kombu) !important;
}

/* ── Buttons ── */
.stButton > button {
    background-color: var(--moss) !important;
    color: var(--linen) !important;
    border: none !important;
    border-radius: 8px !important;
    font-family: 'Lato', sans-serif !important;
    font-weight: 600;
    letter-spacing: 0.04em;
    padding: 8px 20px;
    transition: background 0.2s;
}
.stButton > button:hover {
    background-color: var(--kombu) !important;
}

/* ── Dataframe / table ── */
[data-testid="stDataFrame"] {
    border: 1.5px solid var(--tan) !important;
    border-radius: 10px !important;
    overflow: hidden;
}
[data-testid="stDataFrame"] th {
    background-color: var(--kombu) !important;
    color: var(--linen) !important;
    font-family: 'Playfair Display', serif !important;
    font-size: 0.9rem;
}
[data-testid="stDataFrame"] td {
    background-color: var(--bone) !important;
    color: var(--kombu) !important;
}

/* ── Success / warning / error alerts ── */
[data-testid="stAlert"] {
    border-radius: 10px !important;
    font-family: 'Lato', sans-serif !important;
}
div[data-baseweb="notification"][kind="positive"],
.stSuccess {
    background-color: #d6e8c8 !important;
    border-left: 4px solid var(--moss) !important;
    color: var(--moss) !important;
}
.stWarning {
    background-color: #f5ead5 !important;
    border-left: 4px solid var(--tan) !important;
    color: var(--kombu) !important;
}
.stError {
    background-color: #f5d5d5 !important;
    border-left: 4px solid #8b3a3a !important;
}

/* ── Subheader divider style ── */
[data-testid="stSubheader"] {
    color: var(--moss) !important;
    border-bottom: 2px solid var(--bone);
    padding-bottom: 4px;
    margin-top: 24px;
}

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: var(--linen); }
::-webkit-scrollbar-thumb { background: var(--tan); border-radius: 10px; }
::-webkit-scrollbar-thumb:hover { background: var(--kombu); }

/* ── Sidebar nav label ── */
[data-testid="stSidebar"] .stRadio > label {
    font-family: 'Playfair Display', serif !important;
    font-size: 0.85rem !important;
    letter-spacing: 0.1em !important;
    text-transform: uppercase !important;
    color: var(--tan) !important;
}
</style>
""", unsafe_allow_html=True)


# ── Session state ──────────────────────────────────────────────────────────────
if "booking_data" not in st.session_state:
    st.session_state.booking_data = {
        "name": None,
        "email": None,
        "phone": None,
        "service": None,
        "confirmed": False,
        "date": "TBD",
        "time": "TBD"
    }

def get_chat_history():
    history = []
    for msg in st.session_state.messages[-20:]:
        if msg["role"] == "user":
            history.append(HumanMessage(content=msg["content"]))
        else:
            history.append(AIMessage(content=msg["content"]))
    return history


# ── Sidebar ────────────────────────────────────────────────────────────────────
page = st.sidebar.radio("Navigation", ["Chatbot", "Admin Dashboard"])


# ══════════════════════════════════════════════════════════════════════════════
# CHATBOT PAGE
# ══════════════════════════════════════════════════════════════════════════════
if page == "Chatbot":

    # Hero header
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #4C3C19 0%, #354024 100%);
        border-radius: 16px;
        padding: 32px 36px 28px;
        margin-bottom: 28px;
        box-shadow: 0 4px 24px rgba(76,60,25,0.18);
    ">
        <div style="font-family:'Playfair Display',serif; font-size:2rem; color:#E5D7C4; font-weight:700; letter-spacing:-0.01em;">
            ☕ Café Booking Assistant
        </div>
        <div style="font-family:'Lato',sans-serif; font-size:0.97rem; color:#CFBB99; margin-top:8px; font-weight:300; letter-spacing:0.03em;">
            Reserve your table, order ahead, or ask us anything — we're here to help.
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Booking status card ─────────────────────────────────────────────────
    bd = st.session_state.booking_data
    filled = sum(1 for k in ["name", "email", "phone", "service"] if bd.get(k))
    pct = int(filled / 4 * 100)

    bar_color = "#354024" if pct == 100 else "#889063"
    st.markdown(f"""
    <div style="
        background: #CFBB99;
        border-radius: 12px;
        padding: 16px 20px;
        margin-bottom: 20px;
        border: 1px solid #889063;
    ">
        <div style="font-family:'Playfair Display',serif; font-size:0.95rem; color:#4C3C19; margin-bottom:10px; font-weight:600;">
            Booking Progress
        </div>
        <div style="display:flex; gap:20px; flex-wrap:wrap; margin-bottom:12px;">
            {''.join([
                f'<span style="font-family:Lato,sans-serif; font-size:0.82rem; color:#354024; background:#E5D7C4; padding:3px 10px; border-radius:20px; border:1px solid #889063;">✓ {k.capitalize()}: {v}</span>'
                if v and v not in ['TBD', False, None] else
                f'<span style="font-family:Lato,sans-serif; font-size:0.82rem; color:#889063; background:#E5D7C4; padding:3px 10px; border-radius:20px; border:1px dashed #CFBB99;">○ {k.capitalize()}</span>'
                for k, v in bd.items() if k in ["name","email","phone","service"]
            ])}
        </div>
        <div style="background:#E5D7C4; border-radius:20px; height:6px; overflow:hidden;">
            <div style="width:{pct}%; background:{bar_color}; height:100%; border-radius:20px; transition:width 0.4s ease;"></div>
        </div>
        <div style="font-family:Lato,sans-serif; font-size:0.78rem; color:#889063; margin-top:5px;">{pct}% complete</div>
    </div>
    """, unsafe_allow_html=True)

    # ── PDF uploader ────────────────────────────────────────────────────────
    with st.expander("📄 Upload Knowledge Base (PDFs)", expanded=False):
        uploaded_files = st.file_uploader(
            "Drop PDFs here", type="pdf", accept_multiple_files=True, label_visibility="collapsed"
        )
        if uploaded_files:
            if st.button("Process PDFs"):
                with st.spinner("Reading PDFs..."):
                    vs = process_pdfs(uploaded_files)
                    st.session_state.vector_store = vs
                    st.success(f"✓ {len(uploaded_files)} PDF(s) loaded into knowledge base.")

    # ── Chat messages ────────────────────────────────────────────────────────
    if "messages" not in st.session_state:
        st.session_state.messages = []

    if not st.session_state.messages:
        st.markdown("""
        <div style="text-align:center; padding:48px 0 32px; color:#889063; font-family:'Playfair Display',serif; font-size:1.05rem;">
            ☕ &nbsp; Start by saying hello or telling us what you'd like to book.
        </div>
        """, unsafe_allow_html=True)

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            # Strip internal UPDATE_DATA from displayed messages
            display_content = message["content"]
            if "UPDATE_DATA:" in display_content:
                display_content = display_content.split("UPDATE_DATA:")[0].strip()
            st.markdown(display_content)

    # ── Chat input ───────────────────────────────────────────────────────────
    if prompt := st.chat_input("How can I help you today?"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        st.session_state.booking_data = extract_details(prompt, st.session_state.booking_data)

        context = ""
        if "vector_store" in st.session_state:
            docs = st.session_state.vector_store.similarity_search(prompt, k=3)
            context = "\n".join([d.page_content for d in docs])

        llm = ChatGroq(api_key=api_key, model_name="llama-3.1-8b-instant")

        system_msg = SystemMessage(content=f"""
        You are a warm, friendly AI Booking Assistant for a café.
        Context from PDFs: {context}

        Current internal data state: {st.session_state.booking_data}

        Rules:
        1. If the user provides a detail (Name, Email, Phone, or Service), update your internal knowledge.
        2. Ask for missing info one by one.
        3. When you have all 4 details, summarize them and ask for confirmation.
        4. If the user confirms, your response MUST contain the word "CONFIRMED".

        CRITICAL: At the end of EVERY response, provide the current data in this exact JSON format.
        If a value is unknown, use null (no quotes).
        Example: UPDATE_DATA: {{"name": "Raunak", "email": "test@gmail.com", "phone": null, "service": null}}

        UPDATE_DATA:
        """)

        with st.chat_message("assistant"):
            with st.spinner(""):
                messages_to_send = [system_msg] + get_chat_history()
                response = llm.invoke(messages_to_send)

            # Clean display — hide UPDATE_DATA line
            display_text = response.content
            if "UPDATE_DATA:" in display_text:
                display_text = display_text.split("UPDATE_DATA:")[0].strip()
            st.markdown(display_text)
            st.session_state.messages.append({"role": "assistant", "content": response.content})

            # Parse UPDATE_DATA
            if "UPDATE_DATA:" in response.content:
                try:
                    parts = response.content.split("UPDATE_DATA:")
                    json_str = parts[-1].strip()
                    json_str = json_str.split('}')[0] + '}'
                    new_data = json.loads(json_str)
                    for key in ["name", "email", "phone", "service", "date", "time"]:
                        val = new_data.get(key)
                        if val and val not in ["null", "None", f"extracted_{key}"]:
                            st.session_state.booking_data[key] = val
                except Exception as e:
                    st.error(f"Data Sync Error: {e}")

            # Confirmed → save
            if "CONFIRMED" in response.content.upper():
                success, b_id = save_to_db(st.session_state.booking_data)
                if success:
                    email_status = send_email_tool(
                        st.session_state.booking_data['email'], b_id, st.session_state.booking_data
                    )
                    st.success(f"✅ Booking confirmed! Your ID is **{b_id}**. See you at the café!")
                    if not email_status:
                        st.warning("Booking saved, but confirmation email couldn't be sent.")
                    st.session_state.booking_data = {k: None for k in st.session_state.booking_data}
                else:
                    st.error(f"Something went wrong saving your booking: {b_id}")


# ══════════════════════════════════════════════════════════════════════════════
# ADMIN DASHBOARD PAGE
# ══════════════════════════════════════════════════════════════════════════════
elif page == "Admin Dashboard":

    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #354024 0%, #4C3C19 100%);
        border-radius: 16px;
        padding: 28px 36px 24px;
        margin-bottom: 28px;
        box-shadow: 0 4px 24px rgba(76,60,25,0.15);
    ">
        <div style="font-family:'Playfair Display',serif; font-size:1.8rem; color:#E5D7C4; font-weight:700;">
            📊 Admin Dashboard
        </div>
        <div style="font-family:'Lato',sans-serif; font-size:0.9rem; color:#CFBB99; margin-top:6px;">
            Live view of customers and bookings from the database.
        </div>
    </div>
    """, unsafe_allow_html=True)

    conn = sqlite3.connect('bookings.db')

    # ── Metrics row ──────────────────────────────────────────────────────────
    try:
        df_cust = pd.read_sql_query("SELECT * FROM customers", conn)
        df_book = pd.read_sql_query("SELECT * FROM bookings", conn)

        col1, col2, col3 = st.columns(3)
        metric_style = """
        <div style="
            background:#CFBB99; border-radius:12px; padding:20px 24px;
            border:1px solid #889063; text-align:center;
        ">
            <div style="font-family:'Playfair Display',serif; font-size:2rem; color:#4C3C19; font-weight:700;">{val}</div>
            <div style="font-family:'Lato',sans-serif; font-size:0.82rem; color:#889063; letter-spacing:0.06em; text-transform:uppercase; margin-top:4px;">{label}</div>
        </div>
        """
        with col1:
            st.markdown(metric_style.format(val=len(df_cust), label="Total Customers"), unsafe_allow_html=True)
        with col2:
            st.markdown(metric_style.format(val=len(df_book), label="Total Bookings"), unsafe_allow_html=True)
        with col3:
            confirmed = len(df_book[df_book['status'] == 'Confirmed']) if 'status' in df_book.columns else "—"
            st.markdown(metric_style.format(val=confirmed, label="Confirmed"), unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        st.subheader("Customers")
        st.dataframe(df_cust, use_container_width=True)

        st.subheader("Bookings")
        st.dataframe(df_book, use_container_width=True)

    except Exception as e:
        st.error(f"Could not load data: {e}. Make sure bookings.db exists and init_db.py has been run.")
    finally:
        conn.close()


# ── PDF processor (kept at bottom, called from chatbot section) ───────────────
def process_pdfs(pdf_docs):
    text = ""
    for pdf in pdf_docs:
        pdf_reader = PdfReader(pdf)
        for page in pdf_reader.pages:
            text += page.extract_text()
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = text_splitter.split_text(text)
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    vectorstore = FAISS.from_texts(texts=chunks, embedding=embeddings)
    return vectorstore