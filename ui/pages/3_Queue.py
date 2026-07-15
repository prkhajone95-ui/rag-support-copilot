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
from ui.theme import REASON_COLORS, REASON_LABELS, badge, hero, inject_custom_css

st.set_page_config(page_title="Escalation queue", page_icon="📥", layout="wide")
inject_custom_css()

user = require_agent()
logout_button()

try:
    escalations = api_client.get_queue()
except api_client.ApiError as err:
    st.error(f"Failed to load queue: {err.detail}")
    escalations = []

hero("Agent workspace", "📥 Escalation queue", f"{len(escalations)} conversation(s) awaiting an agent.")

if not escalations:
    st.success("🎉 Queue is empty. Nice work.")

for e in escalations:
    with st.container(border=True):
        cols = st.columns([4, 2, 2, 1])
        cols[0].write(e["customerMessageSnippet"])
        cols[1].markdown(badge(REASON_LABELS.get(e["reason"], e["reason"]), REASON_COLORS.get(e["reason"], "gray")), unsafe_allow_html=True)
        if e["status"] == "CLAIMED":
            cols[2].markdown(badge(f"Claimed by {e['claimedByAgentName']}", "violet"), unsafe_allow_html=True)
        else:
            cols[2].markdown(badge("Pending", "gray"), unsafe_allow_html=True)
        if e["status"] == "PENDING":
            if cols[3].button("Claim", key=f"claim_{e['id']}", type="primary"):
                try:
                    api_client.claim_escalation(e["id"], user["id"])
                    st.rerun()
                except api_client.ApiError as err:
                    st.error(f"Failed to claim: {err.detail}")
        else:
            if cols[3].button("Open", key=f"open_{e['id']}"):
                st.session_state["selected_conversation_id"] = e["conversationId"]
                st.switch_page("pages/4_Conversations.py")
