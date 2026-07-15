import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_dir, "pyproject.toml")):
    _dir = os.path.dirname(_dir)
if _dir not in sys.path:
    sys.path.insert(0, _dir)

import pandas as pd
import streamlit as st

from ui import api_client
from ui.auth_guard import logout_button, require_agent
from ui.theme import REASON_LABELS, inject_custom_css

st.set_page_config(page_title="Analytics", page_icon="📊", layout="wide")
inject_custom_css()

require_agent()
logout_button()


def format_seconds(seconds: float) -> str:
    seconds = int(seconds)
    minutes, secs = divmod(seconds, 60)
    if minutes > 0:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


st.title("📊 Analytics")

with st.container(border=True):
    st.markdown('<div class="loopline-card-title">🤖 Ask your metrics</div>', unsafe_allow_html=True)
    question = st.text_input("Question", placeholder="e.g. What's our deflection rate this month?", label_visibility="collapsed")
    if st.button("Ask", disabled=not question.strip(), type="primary"):
        with st.spinner("Asking..."):
            try:
                result = api_client.ask_metrics(question)
                st.info(result["answer"])
            except api_client.ApiError as err:
                st.error(f"Failed to answer: {err.detail}")

st.write("")

try:
    summary = api_client.get_analytics()
except api_client.ApiError as err:
    st.error(f"Failed to load analytics: {err.detail}")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "🎯 Deflection rate",
    f"{summary['deflectionRate'] * 100:.0f}%",
    help=f"{summary['botResolvedCount']} of {summary['totalConversations']} resolved by bot",
)
c2.metric(
    "⚡ Avg. resolution (bot)",
    format_seconds(summary["avgBotResolutionSeconds"]),
    help=f"vs {format_seconds(summary['avgHumanResolutionSeconds'])} human",
)
c3.metric("⏱️ Time saved", format_seconds(summary["timeSavedSeconds"]))
c4.metric("💰 Cost saved", f"${summary['costSaved']:,.0f}")

st.write("")

col1, col2 = st.columns(2)

with col1:
    with st.container(border=True):
        st.markdown('<div class="loopline-card-title">Escalations by reason</div>', unsafe_allow_html=True)
        breakdown = summary["escalationReasonBreakdown"]
        if not breakdown:
            st.info("No escalations yet.")
        else:
            df = pd.DataFrame(
                [{"Reason": REASON_LABELS.get(b["reason"], b["reason"]), "Count": b["count"]} for b in breakdown]
            ).set_index("Reason")
            st.bar_chart(df, color="#6D28D9")

with col2:
    with st.container(border=True):
        st.markdown('<div class="loopline-card-title">Daily trend (last 14 days)</div>', unsafe_allow_html=True)
        trend = summary["dailyTrend"]
        df = pd.DataFrame(trend)
        df["date"] = df["date"].str.slice(5)
        df = df.set_index("date")[["botResolved", "escalated"]]
        df.columns = ["Bot resolved", "Escalated"]
        st.area_chart(df, color=["#15803D", "#F59E0B"])
