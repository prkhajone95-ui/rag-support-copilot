"""Port of src/lib/agents/sensitiveIntent.ts -- verbatim regex patterns."""

import re
from typing import Literal

SensitiveIntent = Literal["none", "cancellation", "billing_dispute", "legal_threat"]

CANCELLATION_PATTERNS = [
    re.compile(r"cancel(l)?ing?\s+my\s+(subscription|account|plan)", re.IGNORECASE),
    re.compile(r"close\s+my\s+account", re.IGNORECASE),
    re.compile(r"terminate\s+my\s+(subscription|account)", re.IGNORECASE),
]

BILLING_DISPUTE_PATTERNS = [
    re.compile(r"chargeback", re.IGNORECASE),
    re.compile(r"dispute\s+(this|the)\s+charge", re.IGNORECASE),
    re.compile(r"unauthorized\s+charge", re.IGNORECASE),
    re.compile(r"fraudulent\s+charge", re.IGNORECASE),
    re.compile(r"billing\s+dispute", re.IGNORECASE),
]

LEGAL_THREAT_PATTERNS = [
    re.compile(r"lawsuit", re.IGNORECASE),
    re.compile(r"su(e|ing)\s+you", re.IGNORECASE),
    re.compile(r"my\s+lawyer", re.IGNORECASE),
    re.compile(r"legal\s+action", re.IGNORECASE),
    re.compile(r"attorney", re.IGNORECASE),
    re.compile(r"gdpr\s+complaint", re.IGNORECASE),
]

EXPLICIT_HUMAN_REQUEST_RE = re.compile(
    r"talk to a (human|person|real\s*agent)|speak to (someone|an agent)|customer service rep",
    re.IGNORECASE,
)


def _matches_any(patterns: list[re.Pattern], text: str) -> bool:
    return any(p.search(text) for p in patterns)


def detect_sensitive_intent(raw_message: str) -> SensitiveIntent:
    if _matches_any(CANCELLATION_PATTERNS, raw_message):
        return "cancellation"
    if _matches_any(BILLING_DISPUTE_PATTERNS, raw_message):
        return "billing_dispute"
    if _matches_any(LEGAL_THREAT_PATTERNS, raw_message):
        return "legal_threat"
    return "none"


def detect_explicit_human_request(raw_message: str) -> bool:
    return bool(EXPLICIT_HUMAN_REQUEST_RE.search(raw_message))
