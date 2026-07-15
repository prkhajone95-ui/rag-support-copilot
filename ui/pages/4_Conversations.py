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
from ui.theme import CONV_STATUS_COLORS, REASON_COLORS, REASON_LABELS, badge, inject_custom_css

st.set_page_config(page_title="Conversations", page_icon="💬", layout="wide")
inject_custom_css()

user = require_agent()
logout_button()


def render_detail(conversation_id: str) -> None:
    try:
        conv = api_client.get_conversation(conversation_id)
    except api_client.ApiError as err:
        st.error(f"Failed to load conversation: {err.detail}")
        return

    if st.button("← Back to list"):
        st.session_state.pop("selected_conversation_id", None)
        st.rerun()

    st.subheader(f"Conversation with {conv['customerName']}")
    st.markdown(
        badge(conv["status"], CONV_STATUS_COLORS.get(conv["status"], "gray")) + f"&nbsp;&nbsp;Started {conv['startedAt']}",
        unsafe_allow_html=True,
    )
    st.write("")

    if st.session_state.get("tone_check_conv_id") != conversation_id:
        for key in list(st.session_state.keys()):
            if key.startswith("msg_tone_result_"):
                del st.session_state[key]
        st.session_state.pop("tone_check_result", None)
        st.session_state["tone_check_conv_id"] = conversation_id

    left, right = st.columns([2, 1])

    with left:
        if not conv["messages"]:
            st.write("No messages yet.")
        for m in conv["messages"]:
            role = m["role"]
            chat_role = {"USER": "user", "ASSISTANT": "assistant", "AGENT": "assistant"}.get(role, "assistant")
            if role == "SYSTEM":
                st.caption(m["content"])
                continue
            with st.chat_message(chat_role):
                st.caption(role)
                st.write(m["content"])

                if m["content"].strip():
                    result_key = f"msg_tone_result_{m['id']}"
                    if st.button("🎭 Check tone", key=f"check_tone_{m['id']}"):
                        try:
                            st.session_state[result_key] = api_client.check_tone(conversation_id, m["content"])
                        except api_client.ApiError as err:
                            st.error(f"Tone check failed: {err.detail}")

                    msg_tone_result = st.session_state.get(result_key)
                    if msg_tone_result:
                        if msg_tone_result["tone"] == "appropriate":
                            st.markdown(badge("✅ Appropriate", "green"), unsafe_allow_html=True)
                        else:
                            st.markdown(badge("⚠️ Risky", "amber"), unsafe_allow_html=True)
                        for issue in msg_tone_result.get("issues", []):
                            st.caption(f"- {issue}")
                        if msg_tone_result.get("suggested_rewrite"):
                            st.caption(f"**Suggested rewrite:** {msg_tone_result['suggested_rewrite']}")

    with right:
        escalation = conv.get("escalation")
        if not escalation:
            st.info("This conversation has not been escalated.")
        else:
            with st.container(border=True):
                st.markdown(
                    badge(REASON_LABELS.get(escalation["reason"], escalation["reason"]), REASON_COLORS.get(escalation["reason"], "gray"))
                    + " " + badge(escalation["status"], "violet" if escalation["status"] != "RESOLVED" else "green"),
                    unsafe_allow_html=True,
                )
                st.write(escalation["reasonDetail"])

                if escalation["retrievedSources"]:
                    st.markdown("**📚 Retrieved sources**")
                    for src in escalation["retrievedSources"]:
                        st.caption(f"{src['docTitle']} · {src['section']} ({src['score']:.2f})")

            st.markdown("**✉️ Suggested reply**")
            reply_text = st.text_area(
                "Suggested reply", value=escalation["suggestedReply"], key="suggested_reply", label_visibility="collapsed"
            )

            btn_col1, btn_col2 = st.columns(2)
            if btn_col1.button("🎭 Check tone", use_container_width=True):
                try:
                    result = api_client.check_tone(conversation_id, reply_text)
                    st.session_state["tone_check_result"] = result
                except api_client.ApiError as err:
                    st.session_state["tone_check_result"] = None
                    st.error(f"Tone check failed: {err.detail}")
            if btn_col2.button("Send reply", type="primary", use_container_width=True):
                try:
                    api_client.reply_to_escalation(escalation["id"], reply_text)
                    st.session_state.pop("tone_check_result", None)
                    st.success("Reply sent.")
                    st.rerun()
                except api_client.ApiError as err:
                    st.error(f"Failed to send reply: {err.detail}")

            tone_result = st.session_state.get("tone_check_result")
            if tone_result:
                if tone_result["tone"] == "appropriate":
                    st.markdown(badge("✅ Appropriate", "green"), unsafe_allow_html=True)
                else:
                    st.markdown(badge("⚠️ Risky", "amber"), unsafe_allow_html=True)
                for issue in tone_result.get("issues", []):
                    st.write(f"- {issue}")
                if tone_result.get("suggested_rewrite"):
                    st.markdown("**Suggested rewrite:**")
                    st.info(tone_result["suggested_rewrite"])

            if escalation["status"] != "RESOLVED":
                if st.button("✅ Resolve", type="primary"):
                    try:
                        api_client.resolve_escalation(escalation["id"])
                        st.success("Marked resolved.")
                        st.rerun()
                    except api_client.ApiError as err:
                        st.error(f"Failed to resolve: {err.detail}")


def render_list() -> None:
    st.title("💬 Conversations")

    cols = st.columns(4)
    status = cols[0].selectbox(
        "Status", options=["ALL", "ACTIVE", "BOT_RESOLVED", "ESCALATED", "AGENT_RESOLVED"]
    )
    date_from = cols[1].date_input("From", value=None)
    date_to = cols[2].date_input("To", value=None)
    cols[3].write("")
    if cols[3].button("Reset"):
        st.rerun()

    try:
        conversations = api_client.get_conversations(
            status=status if status != "ALL" else None,
            date_from=date_from.isoformat() if date_from else None,
            date_to=date_to.isoformat() if date_to else None,
        )
    except api_client.ApiError as err:
        st.error(f"Failed to load conversations: {err.detail}")
        conversations = []

    st.caption(f"{len(conversations)} conversation(s) shown.")

    if not conversations:
        st.info("No conversations match these filters.")

    for c in conversations:
        with st.container(border=True):
            row = st.columns([3, 1, 2, 2, 1])
            row[0].write(c["customerName"])
            row[1].write(c["channel"])
            row[2].markdown(badge(c["status"], CONV_STATUS_COLORS.get(c["status"], "gray")), unsafe_allow_html=True)
            row[3].write(c["startedAt"])
            if row[4].button("View", key=f"view_{c['id']}"):
                st.session_state["selected_conversation_id"] = c["id"]
                st.rerun()


if "selected_conversation_id" in st.session_state:
    render_detail(st.session_state["selected_conversation_id"])
else:
    render_list()
