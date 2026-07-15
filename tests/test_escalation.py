"""Port of src/lib/agents/escalation.test.ts."""

from app.agents.escalation import decide_escalation


def make_router(**overrides):
    base = {
        "intent_category": "other",
        "sensitive_intent_hint": "none",
        "explicit_human_request": False,
        "language": "en",
        "router_note": "",
    }
    base.update(overrides)
    return base


def make_retrieval(**overrides):
    base = {
        "answer": "Here is the answer.",
        "used_chunk_ids": [],
        "retrieval_confidence": 0.9,
        "answer_confidence": 0.9,
        "reasoning_note": "",
        "citations": [],
        "toolCallLog": [],
    }
    base.update(overrides)
    return base


def make_sentiment(**overrides):
    base = {"sentiment": "neutral", "frustration_score": 0.1, "sentiment_note": ""}
    base.update(overrides)
    return base


def test_sensitive_cancellation_wins_over_explicit_sentiment_low_confidence():
    decision = decide_escalation(
        "I am cancelling my subscription, talk to a human now!",
        make_router(explicit_human_request=True),
        make_retrieval(retrieval_confidence=0.1, answer_confidence=0.1),
        make_sentiment(sentiment="angry", frustration_score=0.95),
    )
    assert decision == {"escalate": True, "trigger": "sensitive_cancellation", "suppressAnswer": True}


def test_sensitive_billing_dispute_wins_over_explicit_and_sentiment():
    decision = decide_escalation(
        "There is an unauthorized charge on my card, speak to someone please",
        make_router(),
        make_retrieval(),
        make_sentiment(sentiment="angry", frustration_score=0.9),
    )
    assert decision == {"escalate": True, "trigger": "sensitive_billing_dispute", "suppressAnswer": True}


def test_sensitive_legal_threat_wins_over_explicit_and_sentiment():
    decision = decide_escalation(
        "My lawyer will be in touch, talk to a human now",
        make_router(),
        make_retrieval(),
        make_sentiment(sentiment="angry", frustration_score=0.9),
    )
    assert decision == {"escalate": True, "trigger": "sensitive_legal", "suppressAnswer": True}


def test_explicit_request_wins_over_sentiment_and_low_confidence():
    decision = decide_escalation(
        "Please let me talk to a human",
        make_router(),
        make_retrieval(retrieval_confidence=0.1, answer_confidence=0.1),
        make_sentiment(sentiment="angry", frustration_score=0.9),
    )
    assert decision == {"escalate": True, "trigger": "explicit_request", "suppressAnswer": True}


def test_sentiment_wins_over_low_confidence():
    decision = decide_escalation(
        "This is so frustrating, nothing works",
        make_router(),
        make_retrieval(retrieval_confidence=0.1, answer_confidence=0.1),
        make_sentiment(sentiment="angry", frustration_score=0.9),
    )
    assert decision == {"escalate": True, "trigger": "sentiment", "suppressAnswer": False}


def test_fires_sensitive_cancellation_only_from_raw_message_ignoring_router_hint():
    decision = decide_escalation(
        "I want to terminate my subscription",
        make_router(sensitive_intent_hint="none"),
        make_retrieval(),
        make_sentiment(),
    )
    assert decision == {"escalate": True, "trigger": "sensitive_cancellation", "suppressAnswer": True}


def test_does_not_escalate_on_router_hint_alone():
    decision = decide_escalation(
        "How do I update my billing info?",
        make_router(sensitive_intent_hint="cancellation"),
        make_retrieval(),
        make_sentiment(),
    )
    assert decision["trigger"] != "sensitive_cancellation"


def test_fires_explicit_request_from_router_hint_alone():
    decision = decide_escalation(
        "Can someone help me with this issue",
        make_router(explicit_human_request=True),
        make_retrieval(),
        make_sentiment(),
    )
    assert decision == {"escalate": True, "trigger": "explicit_request", "suppressAnswer": True}


def test_fires_sentiment_at_escalate_threshold_alone():
    decision = decide_escalation(
        "This is taking forever",
        make_router(),
        make_retrieval(),
        make_sentiment(sentiment="neutral", frustration_score=0.7),
    )
    assert decision == {"escalate": True, "trigger": "sentiment", "suppressAnswer": False}


def test_fires_sentiment_negative_with_lower_threshold():
    decision = decide_escalation(
        "I am not happy with this",
        make_router(),
        make_retrieval(),
        make_sentiment(sentiment="negative", frustration_score=0.55),
    )
    assert decision == {"escalate": True, "trigger": "sentiment", "suppressAnswer": False}


def test_does_not_escalate_negative_sentiment_below_lower_threshold():
    decision = decide_escalation(
        "I am a bit unsure about this",
        make_router(),
        make_retrieval(),
        make_sentiment(sentiment="negative", frustration_score=0.3),
    )
    assert decision["escalate"] is False


def test_fires_low_confidence_when_retrieval_confidence_below_minimum():
    decision = decide_escalation(
        "How does the export feature work?",
        make_router(),
        make_retrieval(retrieval_confidence=0.2, answer_confidence=0.9),
        make_sentiment(),
    )
    assert decision == {"escalate": True, "trigger": "low_confidence", "suppressAnswer": False}


def test_fires_low_confidence_when_answer_confidence_below_minimum():
    decision = decide_escalation(
        "How does the export feature work?",
        make_router(),
        make_retrieval(retrieval_confidence=0.9, answer_confidence=0.2),
        make_sentiment(),
    )
    assert decision == {"escalate": True, "trigger": "low_confidence", "suppressAnswer": False}


def test_suppresses_answer_for_sensitive_and_explicit_triggers():
    cancellation = decide_escalation(
        "Please close my account", make_router(), make_retrieval(), make_sentiment()
    )
    assert cancellation["suppressAnswer"] is True

    explicit = decide_escalation(
        "I want to speak to an agent", make_router(), make_retrieval(), make_sentiment()
    )
    assert explicit["suppressAnswer"] is True


def test_does_not_suppress_answer_for_sentiment_or_low_confidence():
    sentiment_decision = decide_escalation(
        "This is really annoying",
        make_router(),
        make_retrieval(),
        make_sentiment(frustration_score=0.9),
    )
    assert sentiment_decision["suppressAnswer"] is False

    low_confidence_decision = decide_escalation(
        "What plans do you offer?",
        make_router(),
        make_retrieval(retrieval_confidence=0.1, answer_confidence=0.1),
        make_sentiment(),
    )
    assert low_confidence_decision["suppressAnswer"] is False


def test_does_not_escalate_for_benign_confident_low_frustration_interaction():
    decision = decide_escalation(
        "How do I export my data to CSV?", make_router(), make_retrieval(), make_sentiment()
    )
    assert decision == {"escalate": False, "trigger": None, "suppressAnswer": False}
