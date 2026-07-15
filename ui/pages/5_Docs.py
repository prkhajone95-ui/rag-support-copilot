import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_dir, "pyproject.toml")):
    _dir = os.path.dirname(_dir)
if _dir not in sys.path:
    sys.path.insert(0, _dir)

import streamlit as st

from ui import api_client
from ui.auth_guard import logout_button, require_agent
from ui.theme import badge, hero, inject_custom_css

st.set_page_config(page_title="Docs", page_icon="📄", layout="wide")
inject_custom_css()

user = require_agent()
logout_button()

if user["role"] != "ADMIN":
    hero(
        "Restricted",
        "🔒 Admin access required",
        "The knowledge base (documents, upload, re-ingest) is only visible to the Admin role. "
        "Sign in as `admin@loopline.dev` to manage it.",
    )
    st.stop()

st.title("📄 Knowledge base documents")

DOC_STATUS_COLORS = {"PENDING": "gray", "INGESTING": "blue", "READY": "green", "ERROR": "red"}
CATEGORY_COLORS = {"BILLING": "violet", "FEATURES": "blue", "TROUBLESHOOTING": "amber", "GENERAL": "gray"}

try:
    docs = api_client.get_docs()
except api_client.ApiError as err:
    st.error(f"Failed to load documents: {err.detail}")
    docs = []

st.caption(f"{len(docs)} document(s) indexed.")

if not docs:
    st.info("No documents yet.")

for d in docs:
    with st.container(border=True):
        cols = st.columns([3, 2, 2, 1, 1, 2])
        cols[0].write(f"**{d['title']}**")
        cols[1].markdown(badge(d["category"], CATEGORY_COLORS.get(d["category"], "gray")), unsafe_allow_html=True)
        cols[2].markdown(badge(d["status"], DOC_STATUS_COLORS.get(d["status"], "gray")), unsafe_allow_html=True)
        cols[3].write(f"{d['chunkCount']} chunks")
        cols[4].write(f"v{d['version']}")
        if cols[5].button("🔄 Re-ingest", key=f"reingest_{d['id']}"):
            try:
                api_client.reingest_doc(d["id"])
                st.success("Re-ingested.")
                st.rerun()
            except api_client.ApiError as err:
                st.error(f"Failed to re-ingest: {err.detail}")

st.write("")
st.subheader("➕ Upload new document")

with st.container(border=True):
    with st.form("upload_doc_form", clear_on_submit=True):
        title = st.text_input("Title")
        category = st.selectbox("Category", options=["BILLING", "FEATURES", "TROUBLESHOOTING", "GENERAL"])
        content = st.text_area("Content", height=200)
        submitted = st.form_submit_button("Ingest document", type="primary")

    if submitted:
        if not title or not content:
            st.error("Title and content are required.")
        else:
            try:
                result = api_client.create_doc(title, category, content)
                st.success(f"Ingested {result['chunkCount']} chunk(s).")
                st.rerun()
            except api_client.ApiError as err:
                st.error(f"Failed to ingest: {err.detail}")
