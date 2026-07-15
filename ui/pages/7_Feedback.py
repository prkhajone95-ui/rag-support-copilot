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

st.set_page_config(page_title="Feedback", page_icon="👍", layout="wide")
inject_custom_css()

require_agent()
logout_button()

st.title("👍 Flagged feedback")

try:
    items = api_client.get_flagged_feedback()
except api_client.ApiError as err:
    st.error(f"Failed to load feedback: {err.detail}")
    items = []

st.caption(f"{len(items)} response(s) flagged for review.")

if not items:
    st.success("Nothing flagged right now.")

for item in items:
    with st.container(border=True):
        customer_name = item["customerName"] or "Anonymous"
        rating_badge = badge("👍 UP", "green") if item["rating"] == "UP" else badge("👎 DOWN", "red")
        st.markdown(f"**{customer_name}** &nbsp; {rating_badge} &nbsp; <span style='color:#6B7280;'>{item['createdAt']}</span>", unsafe_allow_html=True)
        st.write(item["messageContent"])
        if item.get("comment"):
            st.caption(f'"{item["comment"]}"')
        if st.button("View conversation", key=f"view_fb_{item['id']}"):
            st.session_state["selected_conversation_id"] = item["conversationId"]
            st.switch_page("pages/4_Conversations.py")
