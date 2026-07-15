"""Port of src/lib/agents/sensitiveIntent.test.ts."""

from app.agents.sensitive_intent import detect_explicit_human_request, detect_sensitive_intent


def test_matches_cancellation_phrasing_variants():
    assert detect_sensitive_intent("I am cancelling my subscription please") == "cancellation"
    assert detect_sensitive_intent("I'm canceling my account today") == "cancellation"
    assert detect_sensitive_intent("I'd like to close my account") == "cancellation"
    assert detect_sensitive_intent("Can you terminate my subscription now") == "cancellation"
    assert detect_sensitive_intent("Please terminate my account") == "cancellation"


def test_matches_billing_dispute_phrasing_variants():
    assert detect_sensitive_intent("I'm filing a chargeback on this") == "billing_dispute"
    assert detect_sensitive_intent("I want to dispute this charge") == "billing_dispute"
    assert detect_sensitive_intent("I want to dispute the charge from last week") == "billing_dispute"
    assert detect_sensitive_intent("There is an unauthorized charge on my card") == "billing_dispute"
    assert detect_sensitive_intent("This is a fraudulent charge") == "billing_dispute"
    assert detect_sensitive_intent("I have a billing dispute to raise") == "billing_dispute"


def test_matches_legal_threat_phrasing_variants():
    assert detect_sensitive_intent("I will file a lawsuit against you") == "legal_threat"
    assert detect_sensitive_intent("I am suing you for this") == "legal_threat"
    assert detect_sensitive_intent("I'm going to sue you") == "legal_threat"
    assert detect_sensitive_intent("My lawyer will be in touch") == "legal_threat"
    assert detect_sensitive_intent("We will take legal action") == "legal_threat"
    assert detect_sensitive_intent("I've contacted my attorney about this") == "legal_threat"
    assert detect_sensitive_intent("I am filing a GDPR complaint") == "legal_threat"


def test_cancellation_priority_over_billing_dispute():
    msg = "I am cancelling my subscription and I also dispute this charge"
    assert detect_sensitive_intent(msg) == "cancellation"


def test_billing_dispute_priority_over_legal_threat():
    msg = "This is a fraudulent charge and I will contact my attorney"
    assert detect_sensitive_intent(msg) == "billing_dispute"


def test_returns_none_for_benign_messages():
    assert detect_sensitive_intent("How do I reset my password?") == "none"
    assert detect_sensitive_intent("My export is stuck at 50 percent, can you help?") == "none"
    assert detect_sensitive_intent("Thanks so much, that fixed it!") == "none"
    assert detect_sensitive_intent("I want to cancel this task in my to-do list") == "none"


def test_explicit_human_request_matches_common_phrasings():
    assert detect_explicit_human_request("Can I talk to a human please") is True
    assert detect_explicit_human_request("I need to talk to a real agent") is True
    assert detect_explicit_human_request("Let me speak to someone") is True
    assert detect_explicit_human_request("Please connect me to a customer service rep") is True


def test_explicit_human_request_false_for_benign_messages():
    assert detect_explicit_human_request("How do I upgrade my plan?") is False
