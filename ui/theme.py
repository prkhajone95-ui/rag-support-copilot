"""Shared visual polish for the Streamlit UI: theme CSS, gradient hero banners,
and colored badge/pill helpers. Call `inject_custom_css()` once per page, right
after `st.set_page_config`.
"""

import streamlit as st

PRIMARY = "#6D28D9"       # violet-700
PRIMARY_LIGHT = "#8B5CF6"  # violet-500
ACCENT = "#4F46E5"         # indigo-600
GRADIENT = f"linear-gradient(135deg, {PRIMARY} 0%, {ACCENT} 100%)"

BADGE_COLORS = {
    "gray": ("#F1F5F9", "#334155"),
    "green": ("#DCFCE7", "#15803D"),
    "amber": ("#FEF3C7", "#B45309"),
    "red": ("#FEE2E2", "#B91C1C"),
    "violet": ("#EDE9FE", "#6D28D9"),
    "blue": ("#DBEAFE", "#1D4ED8"),
}

REASON_LABELS = {
    "LOW_CONFIDENCE": "Low confidence",
    "SENTIMENT": "Sentiment",
    "EXPLICIT_REQUEST": "Explicit request",
    "SENSITIVE_CANCELLATION": "Cancellation",
    "SENSITIVE_BILLING_DISPUTE": "Billing dispute",
    "SENSITIVE_LEGAL": "Legal",
}

REASON_COLORS = {
    "LOW_CONFIDENCE": "blue",
    "SENTIMENT": "amber",
    "EXPLICIT_REQUEST": "violet",
    "SENSITIVE_CANCELLATION": "red",
    "SENSITIVE_BILLING_DISPUTE": "red",
    "SENSITIVE_LEGAL": "red",
}

CONV_STATUS_COLORS = {
    "ACTIVE": "blue",
    "BOT_RESOLVED": "green",
    "ESCALATED": "amber",
    "AGENT_RESOLVED": "green",
}

_CSS = f"""
<style>
/* Base typography + spacing polish */
html, body, [class*="css"] {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
}}

/* Bordered containers -> soft card look (falls back gracefully if selector
   doesn't match in a given Streamlit build; layout still works either way). */
div[data-testid="stVerticalBlockBorderWrapper"] > div {{
    border-radius: 14px !important;
    border: 1px solid rgba(109, 40, 217, 0.12) !important;
    box-shadow: 0 1px 3px rgba(30, 27, 46, 0.06);
    transition: box-shadow 0.15s ease;
}}
div[data-testid="stVerticalBlockBorderWrapper"] > div:hover {{
    box-shadow: 0 4px 14px rgba(109, 40, 217, 0.10);
}}

/* Primary buttons -> gradient */
button[kind="primary"] {{
    background: {GRADIENT} !important;
    border: none !important;
    box-shadow: 0 2px 8px rgba(109, 40, 217, 0.25);
}}
button[kind="primary"]:hover {{
    filter: brightness(1.08);
}}

/* Metric tiles -> subtle card */
div[data-testid="stMetric"] {{
    background: linear-gradient(180deg, #FAF9FF 0%, #F5F3FF 100%);
    border: 1px solid rgba(109, 40, 217, 0.10);
    border-radius: 14px;
    padding: 1rem 1.1rem;
}}

/* Sidebar */
section[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, #FAF9FF 0%, #FFFFFF 100%);
}}

/* Chat bubbles: subtle rounding + shadow on the bubble container */
div[data-testid="stChatMessage"] {{
    border-radius: 16px;
    padding: 0.25rem 0.25rem;
}}

.loopline-hero {{
    background: {GRADIENT};
    border-radius: 20px;
    padding: 2.5rem 2.5rem;
    color: white;
    margin-bottom: 1.5rem;
}}
.loopline-hero h1 {{
    color: white !important;
    margin-bottom: 0.4rem;
    font-size: 2.2rem;
}}
.loopline-hero p {{
    color: rgba(255,255,255,0.92);
    font-size: 1.05rem;
    max-width: 640px;
    margin-bottom: 0;
}}
.loopline-eyebrow {{
    text-transform: uppercase;
    letter-spacing: 0.08em;
    font-size: 0.75rem;
    font-weight: 700;
    color: rgba(255,255,255,0.85);
    margin-bottom: 0.5rem;
}}

.loopline-badge {{
    display: inline-block;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    white-space: nowrap;
}}

.loopline-card-title {{
    font-weight: 700;
    font-size: 1.05rem;
    margin-bottom: 0.15rem;
}}
.loopline-feature-icon {{
    font-size: 1.6rem;
    margin-bottom: 0.4rem;
}}
</style>
"""


def inject_custom_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def hero(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="loopline-hero">
            <div class="loopline-eyebrow">{eyebrow}</div>
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def badge(text: str, color: str = "gray") -> str:
    bg, fg = BADGE_COLORS.get(color, BADGE_COLORS["gray"])
    return f'<span class="loopline-badge" style="background:{bg};color:{fg};">{text}</span>'


def render_badge(text: str, color: str = "gray") -> None:
    st.markdown(badge(text, color), unsafe_allow_html=True)
