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
from ui.theme import badge, inject_custom_css

st.set_page_config(page_title="Doc Suggestions", page_icon="💡", layout="wide")
inject_custom_css()

user = require_agent()
logout_button()
is_admin = user["role"] == "ADMIN"

CATEGORY_COLORS = {"BILLING": "violet", "FEATURES": "blue", "TROUBLESHOOTING": "amber", "GENERAL": "gray"}

top_l, top_r = st.columns([3, 1])
top_l.title("💡 Doc suggestions")
with top_r:
    st.write("")
    if is_admin:
        if st.button("🔎 Run gap scan", type="primary", use_container_width=True):
            with st.spinner("Scanning low-confidence escalations and thumbs-down feedback..."):
                try:
                    result = api_client.run_gap_scan()
                    st.success(f"Gap scan created {result['created']} new suggestion(s).")
                except api_client.ApiError as err:
                    st.error(
                        "Gap scan failed to run (this typically means ANTHROPIC_API_KEY isn't configured). "
                        f"Detail: {err.detail}"
                    )
    else:
        st.caption("🔒 Admin only")

if not is_admin:
    st.info("Running gap scans and approving/rejecting suggestions requires the **Admin** role. Sign in as `admin@loopline.dev` to manage the knowledge base.")

try:
    suggestions = api_client.get_doc_suggestions()
except api_client.ApiError as err:
    st.error(f"Failed to load suggestions: {err.detail}")
    suggestions = []

st.caption(f"{len(suggestions)} pending suggestion(s) from the gap scan.")

if not suggestions:
    st.success("No pending suggestions.")

for s in suggestions:
    with st.container(border=True):
        st.markdown(
            f'<span class="loopline-card-title">{s["title"]}</span> &nbsp;'
            + badge(s["category"], CATEGORY_COLORS.get(s["category"], "gray")),
            unsafe_allow_html=True,
        )
        st.write("**Rationale**")
        st.write(s["rationale"])
        with st.expander("Draft body"):
            st.code(s["draftBody"], language="markdown")

        if is_admin:
            col1, col2 = st.columns(2)
            if col1.button("✅ Approve", key=f"approve_{s['id']}", type="primary", use_container_width=True):
                try:
                    api_client.act_on_doc_suggestion(s["id"], "approve")
                    st.success("Approved and ingested.")
                    st.rerun()
                except api_client.ApiError as err:
                    st.error(f"Failed to approve: {err.detail}")
            if col2.button("✕ Reject", key=f"reject_{s['id']}", use_container_width=True):
                try:
                    api_client.act_on_doc_suggestion(s["id"], "reject")
                    st.rerun()
                except api_client.ApiError as err:
                    st.error(f"Failed to reject: {err.detail}")
