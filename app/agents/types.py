"""Port of src/lib/agents/types.ts."""

from typing import Literal, TypedDict


class RouterSignals(TypedDict):
    intent_category: Literal["billing", "features", "troubleshooting", "account", "other"]
    sensitive_intent_hint: Literal["none", "cancellation", "billing_dispute", "legal_threat"]
    explicit_human_request: bool
    language: str
    router_note: str


class RetrievedSource(TypedDict):
    chunkId: str
    docTitle: str
    section: str
    score: float


class ToolCallLogEntry(TypedDict):
    tool: str
    input: object
    output: object


class RetrievalQaResult(TypedDict):
    answer: str
    used_chunk_ids: list[str]
    retrieval_confidence: float
    answer_confidence: float
    reasoning_note: str
    citations: list[RetrievedSource]
    toolCallLog: list[ToolCallLogEntry]


class SentimentSignals(TypedDict):
    sentiment: Literal["positive", "neutral", "negative", "angry"]
    frustration_score: float
    sentiment_note: str


EscalationTrigger = Literal[
    "sensitive_cancellation",
    "sensitive_billing_dispute",
    "sensitive_legal",
    "explicit_request",
    "sentiment",
    "low_confidence",
]


class EscalationDecision(TypedDict):
    escalate: bool
    trigger: EscalationTrigger | None
    suppressAnswer: bool


class HandoffDraft(TypedDict):
    customer_message: str
    agent_briefing: str
    suggested_reply: str


class TurnResult(TypedDict):
    answer: str | None
    citations: list[RetrievedSource]
    escalated: bool
    escalationTrigger: EscalationTrigger | None
    handoffMessage: str | None
    toolCallLog: list[ToolCallLogEntry]
