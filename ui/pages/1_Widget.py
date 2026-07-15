import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_dir, "pyproject.toml")):
    _dir = os.path.dirname(_dir)
if _dir not in sys.path:
    sys.path.insert(0, _dir)

import streamlit as st

from ui import api_client
from ui.theme import badge, inject_custom_css
from ui.widget_session import init_session, resume_session, start_new_session

st.set_page_config(page_title="Loopline Support", page_icon="💬")
inject_custom_css()

st.markdown(
    """
    <div style="display:flex;align-items:center;gap:0.6rem;margin-bottom:0.2rem;">
        <div style="width:34px;height:34px;border-radius:10px;
                    background:linear-gradient(135deg,#6D28D9,#4F46E5);
                    display:flex;align-items:center;justify-content:center;font-size:1.1rem;">💬</div>
        <div>
            <div style="font-weight:700;font-size:1.15rem;line-height:1.1;">Loopline Support</div>
            <div style="color:#6B7280;font-size:0.85rem;">Ask us anything</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

session_id, history_ids = init_session()

top = st.columns([2, 1, 1])
with top[0]:
    customer_key = st.selectbox(
        "Chat as", options=["guest", "jane", "bob"],
        format_func=lambda k: {"guest": "Guest", "jane": "Jane (Team plan)", "bob": "Bob (Enterprise, past due)"}[k],
    )
with top[1]:
    debug = st.checkbox("Debug mode")
with top[2]:
    if st.button("New session"):
        start_new_session()

if history_ids:
    with st.expander(f"📜 Previous sessions ({len(history_ids)})"):
        for past_id in history_ids:
            try:
                past_history = api_client.get_chat_history(past_id)
            except api_client.ApiError:
                continue

            past_messages = past_history.get("messages", [])
            if not past_messages:
                continue

            first_user_msg = next((m["content"] for m in past_messages if m["role"] == "USER"), "(no message)")
            last_msg = past_messages[-1]
            preview = first_user_msg[:80] + ("…" if len(first_user_msg) > 80 else "")
            status = past_history.get("status")

            row = st.columns([5, 2, 1])
            row[0].write(f"**{preview}**")
            status_color = {"ESCALATED": "amber", "BOT_RESOLVED": "green", "AGENT_RESOLVED": "green"}.get(status, "gray")
            row[1].markdown(badge(f"{status or 'ACTIVE'} · {len(past_messages)} msgs", status_color), unsafe_allow_html=True)
            if row[2].button("Resume", key=f"resume_{past_id}"):
                resume_session(past_id)
            st.caption(f"Last activity: {last_msg['createdAt']}")

try:
    history = api_client.get_chat_history(session_id)
except api_client.ApiError as err:
    st.error(f"Failed to load conversation: {err.detail}")
    history = {"messages": [], "status": None}

if history.get("status") == "ESCALATED":
    st.markdown(
        badge("🤝 Escalated to a human agent — someone will follow up shortly", "amber"),
        unsafe_allow_html=True,
    )
    st.write("")

for message in history.get("messages", []):
    role = message["role"]
    if role == "SYSTEM":
        st.caption(message["content"])
        continue

    chat_role = "user" if role == "USER" else "assistant"
    with st.chat_message(chat_role):
        st.write(message["content"])

        if role != "USER" and message.get("citations"):
            pills = " ".join(
                badge(f"📄 {c['docTitle']}" + (f" · {c['section']}" if c.get("section") else ""), "violet")
                for c in message["citations"]
            )
            st.markdown(pills, unsafe_allow_html=True)

        if role != "USER":
            fb_key = f"fb_{message['id']}"
            fcol1, fcol2 = st.columns([1, 10])
            with fcol1:
                if st.button("👍", key=f"{fb_key}_up"):
                    try:
                        api_client.submit_feedback(message["id"], "UP")
                        st.toast("Thanks for the feedback!")
                    except api_client.ApiError:
                        st.toast("Couldn't submit feedback, please try again.")
            with fcol2:
                if st.button("👎", key=f"{fb_key}_down"):
                    try:
                        api_client.submit_feedback(message["id"], "DOWN")
                        st.toast("Thanks, we'll review this.")
                    except api_client.ApiError:
                        st.toast("Couldn't submit feedback, please try again.")

        if role != "USER" and debug:
            with st.expander("Debug info"):
                st.write(f"Confidence: {message.get('confidence')}")
                st.write(f"Sentiment: {message.get('sentiment')} (frustration: {message.get('frustrationScore')})")
                tool_calls = message.get("toolCalls") or []
                tool_names = ", ".join(t["tool"] for t in tool_calls) if tool_calls else "none"
                st.write(f"Tool calls: {tool_names}")

user_input = st.chat_input("Type your message…")
if user_input:
    with st.chat_message("user"):
        st.write(user_input)
    with st.chat_message("assistant"):
        with st.spinner("Assistant is typing…"):
            try:
                api_client.send_chat_message(session_id, customer_key, user_input)
            except api_client.ApiError as err:
                st.error("Sorry, something went wrong sending that message. Please try again in a moment.")
    st.rerun()
