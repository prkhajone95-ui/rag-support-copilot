"""Port of src/lib/agents/escalation.ts -- pure decision tree, no LLM."""

from app.config import (
    FRUSTRATION_ESCALATE,
    FRUSTRATION_ESCALATE_WITH_NEGATIVE_SENTIMENT,
    LLM_MIN_CONFIDENCE,
    RETRIEVAL_MIN_SCORE,
)
from app.agents.sensitive_intent import detect_explicit_human_request, detect_sensitive_intent
from app.agents.types import EscalationDecision, EscalationTrigger, RetrievalQaResult, RouterSignals, SentimentSignals
from app.db.models import EscalationReason

TRIGGER_TO_REASON: dict[EscalationTrigger, EscalationReason] = {
    "sensitive_cancellation": EscalationReason.SENSITIVE_CANCELLATION,
    "sensitive_billing_dispute": EscalationReason.SENSITIVE_BILLING_DISPUTE,
    "sensitive_legal": EscalationReason.SENSITIVE_LEGAL,
    "explicit_request": EscalationReason.EXPLICIT_REQUEST,
    "sentiment": EscalationReason.SENTIMENT,
    "low_confidence": EscalationReason.LOW_CONFIDENCE,
}


def decide_escalation(
    raw_message: str,
    router_hint: RouterSignals,
    retrieval: RetrievalQaResult,
    sentiment: SentimentSignals,
) -> EscalationDecision:
    sensitive_intent = detect_sensitive_intent(raw_message)
    if sensitive_intent == "cancellation":
        return EscalationDecision(escalate=True, trigger="sensitive_cancellation", suppressAnswer=True)
    if sensitive_intent == "billing_dispute":
        return EscalationDecision(escalate=True, trigger="sensitive_billing_dispute", suppressAnswer=True)
    if sensitive_intent == "legal_threat":
        return EscalationDecision(escalate=True, trigger="sensitive_legal", suppressAnswer=True)

    if detect_explicit_human_request(raw_message) or router_hint["explicit_human_request"]:
        return EscalationDecision(escalate=True, trigger="explicit_request", suppressAnswer=True)

    is_negative_sentiment = sentiment["sentiment"] in ("negative", "angry")
    if sentiment["frustration_score"] >= FRUSTRATION_ESCALATE or (
        is_negative_sentiment and sentiment["frustration_score"] >= FRUSTRATION_ESCALATE_WITH_NEGATIVE_SENTIMENT
    ):
        return EscalationDecision(escalate=True, trigger="sentiment", suppressAnswer=False)

    if (
        retrieval["retrieval_confidence"] < RETRIEVAL_MIN_SCORE
        or retrieval["answer_confidence"] < LLM_MIN_CONFIDENCE
    ):
        return EscalationDecision(escalate=True, trigger="low_confidence", suppressAnswer=False)

    return EscalationDecision(escalate=False, trigger=None, suppressAnswer=False)
