import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_dir, "pyproject.toml")):
    _dir = os.path.dirname(_dir)
if _dir not in sys.path:
    sys.path.insert(0, _dir)

import streamlit as st

from ui.auth_guard import logout_button, require_agent
from ui.theme import hero, inject_custom_css

st.set_page_config(page_title="Loopline Support Copilot", page_icon="🔐")
inject_custom_css()

user = require_agent()

logout_button()

hero("Welcome back", f"Hi, {user['name'].split(' ')[0]} 👋", f"Signed in as {user['email']}")

st.subheader("Agent dashboard")
c1, c2, c3 = st.columns(3)
with c1:
    st.page_link("pages/3_Queue.py", label="📥  Escalation queue", use_container_width=True)
    st.page_link("pages/6_Analytics.py", label="📊  Analytics", use_container_width=True)
with c2:
    st.page_link("pages/4_Conversations.py", label="💬  Conversations", use_container_width=True)
    st.page_link("pages/7_Feedback.py", label="👍  Feedback", use_container_width=True)
with c3:
    if user["role"] == "ADMIN":
        st.page_link("pages/5_Docs.py", label="📄  Docs", use_container_width=True)
    st.page_link("pages/8_Doc_Suggestions.py", label="💡  Doc Suggestions", use_container_width=True)
