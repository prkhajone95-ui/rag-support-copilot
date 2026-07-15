"""Port of src/lib/agents/sentimentReviewer.ts."""

from app.agents.anthropic_client import MODELS, anthropic
from app.agents.types import SentimentSignals

EMIT_SENTIMENT_TOOL = {
    "name": "emit_sentiment",
    "description": "Assess the customer's emotional state from their own messages only.",
    "input_schema": {
        "type": "object",
        "properties": {
            "sentiment": {"type": "string", "enum": ["positive", "neutral", "negative", "angry"]},
            "frustration_score": {
                "type": "number",
                "description": "0 (calm) to 1 (extremely frustrated) frustration score.",
            },
            "sentiment_note": {"type": "string", "description": "One short internal note explaining the assessment."},
        },
        "required": ["sentiment", "frustration_score", "sentiment_note"],
        "additionalProperties": False,
    },
    "strict": True,
}

SYSTEM_PROMPT = """You are a sentiment and frustration reviewer for Loopline customer support.
You only see the customer's own messages, never any drafted answer, so your assessment cannot be
biased by how good a response looks. Judge tone, word choice, repetition, and escalation cues to
produce a sentiment label and a frustration_score between 0 and 1. Always call emit_sentiment exactly once."""


async def run_sentiment_reviewer(user_message: str, customer_history: list[str]) -> SentimentSignals:
    recent_messages = customer_history[-4:]
    history_text = (
        "\n".join(f"Earlier message {i + 1}: {msg}" for i, msg in enumerate(recent_messages))
        if recent_messages
        else "(no prior customer messages)"
    )

    user_content = "\n".join(
        [
            "Prior customer messages in this conversation (oldest first):",
            history_text,
            "",
            "Latest customer message to assess:",
            user_message,
        ]
    )

    response = await anthropic.messages.create(
        model=MODELS["classifier"],
        max_tokens=512,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
        tools=[EMIT_SENTIMENT_TOOL],
        tool_choice={"type": "tool", "name": "emit_sentiment"},
    )

    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_use is None:
        raise RuntimeError("SentimentReviewerAgent: model did not return an emit_sentiment tool call")

    return tool_use.input
