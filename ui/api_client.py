"""Thin requests wrapper for the Streamlit UI to call the FastAPI backend.

Streamlit talks to FastAPI over HTTP only (never imports app/ directly) so the
orchestrator's asyncio.gather concurrency stays intact and the UI/backend
boundary mirrors the original browser-fetch-to-Next-API-route shape.
"""

import os

import requests
import streamlit as st


def _resolve_api_base_url() -> str:
    try:
        if "API_BASE_URL" in st.secrets:
            return st.secrets["API_BASE_URL"]
    except Exception:
        pass
    return os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")


API_BASE_URL = _resolve_api_base_url()


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"{status_code}: {detail}")


def _headers() -> dict:
    token = st.session_state.get("access_token")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def _handle_response(res: requests.Response):
    if res.status_code == 401:
        st.session_state.pop("access_token", None)
        st.session_state.pop("user", None)
        raise ApiError(401, "Session expired, please log in again")
    if res.status_code >= 400:
        try:
            detail = res.json().get("detail", res.text)
        except Exception:
            detail = res.text
        raise ApiError(res.status_code, detail)
    return res.json()


def get(path: str, params: dict | None = None):
    res = requests.get(f"{API_BASE_URL}{path}", headers=_headers(), params=params, timeout=60)
    return _handle_response(res)


def post(path: str, json: dict | None = None):
    res = requests.post(f"{API_BASE_URL}{path}", headers=_headers(), json=json or {}, timeout=120)
    return _handle_response(res)


def patch(path: str, json: dict | None = None):
    res = requests.patch(f"{API_BASE_URL}{path}", headers=_headers(), json=json or {}, timeout=60)
    return _handle_response(res)


# --- Auth ---


def login(email: str, password: str) -> dict:
    res = requests.post(f"{API_BASE_URL}/auth/login", json={"email": email, "password": password}, timeout=30)
    return _handle_response(res)


def validate_token(token: str) -> dict:
    """Checks a token independently of st.session_state -- used to restore a
    session from a cookie-persisted token before we know it's valid."""
    res = requests.get(f"{API_BASE_URL}/auth/me", headers={"Authorization": f"Bearer {token}"}, timeout=15)
    if res.status_code >= 400:
        try:
            detail = res.json().get("detail", res.text)
        except Exception:
            detail = res.text
        raise ApiError(res.status_code, detail)
    return res.json()


# --- Chat (public, no auth) ---


def send_chat_message(session_id: str, customer_key: str, message: str) -> dict:
    return post("/api/chat", {"sessionId": session_id, "customerKey": customer_key, "message": message})


def get_chat_history(session_id: str) -> dict:
    return get("/api/chat", {"sessionId": session_id})


def submit_feedback(message_id: str, rating: str) -> dict:
    return post("/api/feedback", {"messageId": message_id, "rating": rating})


# --- Dashboard (auth required) ---


def get_queue() -> list:
    return get("/api/queue")


def get_conversations(status: str | None = None, date_from: str | None = None, date_to: str | None = None) -> list:
    params = {}
    if status:
        params["status"] = status
    if date_from:
        params["date_from"] = date_from
    if date_to:
        params["date_to"] = date_to
    return get("/api/conversations", params)


def get_conversation(conversation_id: str) -> dict:
    return get(f"/api/conversations/{conversation_id}")


def claim_escalation(escalation_id: str, agent_id: str) -> dict:
    return patch(f"/api/escalations/{escalation_id}", {"status": "CLAIMED", "claimedByAgentId": agent_id})


def resolve_escalation(escalation_id: str) -> dict:
    return patch(f"/api/escalations/{escalation_id}", {"status": "RESOLVED"})


def reply_to_escalation(escalation_id: str, content: str) -> dict:
    return post(f"/api/escalations/{escalation_id}/reply", {"content": content})


def get_docs() -> list:
    return get("/api/docs")


def create_doc(title: str, category: str, content: str) -> dict:
    return post("/api/docs", {"title": title, "category": category, "content": content})


def reingest_doc(doc_id: str) -> dict:
    return post(f"/api/docs/{doc_id}/reingest")


def get_analytics() -> dict:
    return get("/api/analytics")


def ask_metrics(question: str) -> dict:
    return post("/api/dashboard/ask-metrics", {"question": question})


def check_tone(conversation_id: str, draft_reply: str) -> dict:
    return post("/api/dashboard/tone-check", {"conversationId": conversation_id, "draftReply": draft_reply})


def get_flagged_feedback() -> list:
    return get("/api/feedback")


def get_doc_suggestions() -> list:
    return get("/api/doc-suggestions")


def run_gap_scan() -> dict:
    return post("/api/admin/gap-scan")


def act_on_doc_suggestion(suggestion_id: str, action: str) -> dict:
    return patch(f"/api/admin/doc-suggestions/{suggestion_id}", {"action": action})
