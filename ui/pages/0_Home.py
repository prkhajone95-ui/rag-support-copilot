import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_dir, "pyproject.toml")):
    _dir = os.path.dirname(_dir)
if _dir not in sys.path:
    sys.path.insert(0, _dir)

import streamlit as st

from ui import api_client
from ui.theme import hero, inject_custom_css

st.set_page_config(page_title="Loopline Support Copilot", page_icon="💬", layout="wide")
inject_custom_css()

hero(
    "AI Support Copilot for B2B SaaS",
    "Loopline Support Copilot",
    "Answers customers instantly from your help docs, knows when it doesn't know, and "
    "hands off gracefully to a human agent — with full context — the moment it matters.",
)

col1, col2 = st.columns(2)
with col1:
    st.page_link("pages/1_Widget.py", label="💬  Try the widget", use_container_width=True)
with col2:
    st.page_link("pages/2_Login.py", label="🔐  Agent dashboard", use_container_width=True)

st.write("")

try:
    summary = api_client.get_analytics()
    m1, m2, m3 = st.columns(3)
    time_saved_hours = summary["timeSavedSeconds"] / 3600
    m1.metric("⏱️ Agent time saved", f"{time_saved_hours:.1f} hrs")
    m2.metric("💰 Cost saved", f"${summary['costSaved']:,.0f}")
    m3.metric("🎯 Deflection rate", f"{summary['deflectionRate'] * 100:.0f}%")
except api_client.ApiError:
    st.info("Impact stats will appear here once the backend has data.")

st.write("")
st.write("")

c1, c2, c3 = st.columns(3)
features = [
    (c1, "🔍", "Retrieval-augmented answers", "Every reply is grounded in your own help docs, retrieved by semantic search and cited inline so customers (and agents) can verify the source."),
    (c2, "🛟", "Confidence-aware escalation", "Low-confidence answers, sensitive topics like cancellations and billing disputes, explicit requests, and rising frustration all trigger a clean handoff to a human agent."),
    (c3, "🧩", "Drop-in widget", "Embed the chat widget on your site in one line, or route conversations from any channel into the same orchestrated agent pipeline."),
]
for col, icon, title, body in features:
    with col:
        with st.container(border=True):
            st.markdown(f'<div class="loopline-feature-icon">{icon}</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="loopline-card-title">{title}</div>', unsafe_allow_html=True)
            st.caption(body)

st.write("")
st.caption("Loopline Support Copilot — a demo RAG support system.")
