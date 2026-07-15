"""Streamlit-side auth gate -- the equivalent of proxy.ts's /dashboard/:path* matcher.

Streamlit re-runs the whole page script on every interaction, so calling this
at the top of a dashboard page enforces the gate on every rerender, same as a
per-request middleware check.

The JWT is persisted in a browser cookie (via extra_streamlit_components'
CookieManager) so a page reload doesn't lose the session -- st.session_state
alone resets on every fresh browser connection, which is what caused reload-logout.
"""

from datetime import datetime, timedelta

import extra_streamlit_components as stx
import streamlit as st

from ui import api_client
from ui.theme import hero, inject_custom_css

COOKIE_NAME = "loopline_token"
# Keep in sync with the JWT expiry in app/services/auth.py (TOKEN_EXPIRE_MINUTES).
COOKIE_EXPIRE_MINUTES = 30


def _get_cookie_manager() -> stx.CookieManager:
    return stx.CookieManager(key="loopline_cookie_manager")


def try_restore_session() -> dict | None:
    """Non-blocking session check: returns the user dict if already logged in
    (via session_state or a persisted cookie), or None otherwise. Never renders
    a login form and never st.stop()s -- safe to call from the entrypoint router
    (before deciding which pages belong in the nav menu) on every page, including
    fully public ones.

    Under st.navigation, the router (streamlit_app.py) and the routed page's own
    require_agent() call can both invoke this in the SAME script run -- if the
    first call already queried the cookie component this run, a second call must
    not re-invoke it (same widget key twice in one run raises a duplicate-element
    error). The router clears `_cookie_checked_this_run` at the top of every run,
    so this guard only suppresses the second call within that same run.
    """
    if "access_token" in st.session_state and "user" in st.session_state:
        pending_token = st.session_state.pop("_pending_cookie_token", None)
        if pending_token:
            _get_cookie_manager().set(
                COOKIE_NAME,
                pending_token,
                key="set_token",
                expires_at=datetime.now() + timedelta(minutes=COOKIE_EXPIRE_MINUTES),
            )
        return st.session_state["user"]

    if st.session_state.get("_cookie_checked_this_run"):
        return None
    st.session_state["_cookie_checked_this_run"] = True

    cookie_manager = _get_cookie_manager()

    # Sign-out defers its cookie deletion to here (instead of deleting then
    # immediately calling st.rerun() in logout_button(), which tore down the
    # delete operation before the browser executed it -- the exact same class
    # of bug as the login cookie-write race). Since session_state was already
    # cleared before this run, treat a pending logout as "not logged in"
    # unconditionally rather than racing to check whether the delete landed.
    if st.session_state.pop("_pending_cookie_delete", False):
        cookie_manager.delete(COOKIE_NAME, key="logout_delete_token")
        return None

    # On the very first render the component may not have reported the real
    # browser cookies back yet (returns {} synchronously, then Streamlit
    # auto-reruns once the value arrives) -- so a stale "logged out" read on
    # reload is expected and resolves itself within one automatic rerun.
    token = cookie_manager.get(COOKIE_NAME)
    if token:
        try:
            profile = api_client.validate_token(token)
            st.session_state["access_token"] = token
            st.session_state["user"] = profile
            return profile
        except api_client.ApiError:
            cookie_manager.delete(COOKIE_NAME, key="delete_invalid_token")

    return None


def require_agent() -> dict:
    user = try_restore_session()
    if user is not None:
        return user

    inject_custom_css()
    hero(
        "Agent dashboard",
        "Loopline Support Copilot",
        "Sign in to manage the escalation queue, conversations, docs, and analytics.",
    )

    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        with st.container(border=True):
            with st.form("login_form"):
                st.markdown('<div class="loopline-card-title">🔐 Sign in</div>', unsafe_allow_html=True)
                email = st.text_input("Email", placeholder="agent@loopline.dev")
                password = st.text_input("Password", type="password", placeholder="demo1234")
                submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)

            if submitted:
                try:
                    result = api_client.login(email, password)
                    st.session_state["access_token"] = result["access_token"]
                    st.session_state["user"] = result["user"]
                    st.session_state["_pending_cookie_token"] = result["access_token"]
                    st.rerun()
                except api_client.ApiError:
                    st.error("Invalid email or password.")

            with st.expander("Demo credentials"):
                st.caption("Agent role (escalation queue, conversations)")
                st.code("email: agent@loopline.dev\npassword: demo1234")
                st.caption("Admin role (agent permissions + knowledge-base management)")
                st.code("email: admin@loopline.dev\npassword: admin1234")

    st.stop()


def logout_button() -> None:
    user = st.session_state.get("user")
    if user:
        role_emoji = "🛠️" if user["role"] == "ADMIN" else "🎧"
        st.sidebar.caption(f"{role_emoji} {user['name']} · {user['role']}")
    if st.sidebar.button("Sign out"):
        st.session_state.pop("access_token", None)
        st.session_state.pop("user", None)
        st.session_state["_pending_cookie_delete"] = True
        st.rerun()
