"""Session tracking for the public chat widget, backed by URL query params.

Query params (unlike the CookieManager component used for auth) are read and
written synchronously with no browser round-trip -- there's no "hasn't reported
back yet" ambiguity to fight, which a cookie-based version of this ran into:
every reload's first render sees the component's pre-report default and would
end up creating (and clobbering) a fresh session id before the real cookie value
ever arrived. Query params don't have that problem, at the cost of the session
id being visible in the URL -- an acceptable, non-sensitive tradeoff here (this
never leaves the current /Widget page, unlike the multipage auth token).
"""

import uuid

import streamlit as st

MAX_HISTORY = 8


def _parse_history(raw: str) -> list[str]:
    return [h for h in raw.split(",") if h]


def init_session() -> tuple[str, list[str]]:
    if "widget_session_id" in st.session_state:
        return st.session_state["widget_session_id"], st.session_state.get("widget_history_ids", [])

    current = st.query_params.get("sid")
    history = _parse_history(st.query_params.get("hist", ""))

    if not current:
        current = str(uuid.uuid4())
        st.query_params["sid"] = current

    st.session_state["widget_session_id"] = current
    st.session_state["widget_history_ids"] = history
    return current, history


def _switch(new_current: str) -> None:
    current = st.session_state["widget_session_id"]
    history = st.session_state.get("widget_history_ids", [])
    new_history = [h for h in history if h != new_current]
    if current != new_current and current not in new_history:
        new_history = [current] + new_history
    new_history = new_history[:MAX_HISTORY]

    st.query_params["sid"] = new_current
    st.query_params["hist"] = ",".join(new_history)
    st.session_state["widget_session_id"] = new_current
    st.session_state["widget_history_ids"] = new_history
    st.rerun()


def start_new_session() -> None:
    _switch(str(uuid.uuid4()))


def resume_session(session_id: str) -> None:
    _switch(session_id)
