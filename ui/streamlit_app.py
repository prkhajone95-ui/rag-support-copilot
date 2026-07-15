"""Entrypoint / router.

Builds the sidebar navigation menu manually, filtered per session: public
pages always show; dashboard pages only show once signed in; Admin-only pages
(Docs) only show for the Admin role. This is what makes the menu itself
role-aware, not just the pages' internal content -- an Agent never sees
"Docs" in the sidebar at all, rather than seeing it and hitting a lock screen.

st.navigation's own auto-rendered sidebar menu (position="sidebar") does not
reliably respect a role-filtered `pages` argument in the Streamlit build this
project runs on (its built-in menu kept showing every page regardless of the
list passed in) -- so navigation is set to position="hidden" and the menu
below is rendered by hand via st.sidebar.page_link, which is unambiguous.
"""

import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_dir, "pyproject.toml")):
    _dir = os.path.dirname(_dir)
if _dir not in sys.path:
    sys.path.insert(0, _dir)

import streamlit as st

from ui.auth_guard import try_restore_session

# Reset the same-run duplicate-widget guard at the very start of every run (the
# router always executes first, before the routed page) -- see try_restore_session's
# docstring for why this exists.
st.session_state.pop("_cookie_checked_this_run", None)

user = try_restore_session()
role = user["role"] if user else None

home_page = st.Page("pages/0_Home.py", title="Home", icon="🏠", default=True)
widget_page = st.Page("pages/1_Widget.py", title="Widget", icon="💬")
login_page = st.Page("pages/2_Login.py", title=(user["name"] if user else "Login"), icon="🔐")
queue_page = st.Page("pages/3_Queue.py", title="Queue", icon="📥")
conversations_page = st.Page("pages/4_Conversations.py", title="Conversations", icon="💬")
docs_page = st.Page("pages/5_Docs.py", title="Docs", icon="📄")
analytics_page = st.Page("pages/6_Analytics.py", title="Analytics", icon="📊")
feedback_page = st.Page("pages/7_Feedback.py", title="Feedback", icon="👍")
doc_suggestions_page = st.Page("pages/8_Doc_Suggestions.py", title="Doc Suggestions", icon="💡")

all_pages = [home_page, widget_page, login_page]
if user is not None:
    all_pages += [queue_page, conversations_page]
    if role == "ADMIN":
        all_pages.append(docs_page)
    all_pages += [analytics_page, feedback_page, doc_suggestions_page]

nav = st.navigation(all_pages, position="hidden")

st.sidebar.page_link(home_page, label="Home", icon="🏠")
st.sidebar.page_link(widget_page, label="Widget", icon="💬")
st.sidebar.page_link(login_page, label=(user["name"] if user else "Login"), icon="🔐")
if user is not None:
    st.sidebar.divider()
    st.sidebar.page_link(queue_page, label="Queue", icon="📥")
    st.sidebar.page_link(conversations_page, label="Conversations", icon="💬")
    if role == "ADMIN":
        st.sidebar.page_link(docs_page, label="Docs", icon="📄")
    st.sidebar.page_link(analytics_page, label="Analytics", icon="📊")
    st.sidebar.page_link(feedback_page, label="Feedback", icon="👍")
    st.sidebar.page_link(doc_suggestions_page, label="Doc Suggestions", icon="💡")

nav.run()
