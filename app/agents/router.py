"""Port of src/lib/agents/router.ts."""

from app.agents.anthropic_client import MODELS, anthropic
from app.agents.types import RouterSignals

EMIT_ROUTING_TOOL = {
    "name": "emit_routing",
    "description": "Classify the customer's latest message for routing purposes.",
    "input_schema": {
        "type": "object",
        "properties": {
            "intent_category": {
                "type": "string",
                "enum": ["billing", "features", "troubleshooting", "account", "other"],
            },
            "sensitive_intent_hint": {
                "type": "string",
                "enum": ["none", "cancellation", "billing_dispute", "legal_threat"],
            },
            "explicit_human_request": {"type": "boolean"},
            "language": {"type": "string", "description": "BCP-47-ish language code or name, e.g. 'en'."},
            "router_note": {"type": "string", "description": "One short internal note explaining the classification."},
        },
        "required": [
            "intent_category",
            "sensitive_intent_hint",
            "explicit_human_request",
            "language",
            "router_note",
        ],
        "additionalProperties": False,
    },
    "strict": True,
}

SYSTEM_PROMPT = """You are a triage classifier for Loopline customer support conversations.
You do NOT answer the customer's question. You only classify their latest message.
Classify intent_category, whether the message hints at a sensitive intent (account cancellation,
a billing dispute, or a legal threat), whether the customer explicitly asked for a human agent,
the language of the message, and a brief router_note explaining your reasoning.
Always call emit_routing exactly once."""


async def run_router(
    user_message: str, history: list[dict], plan_tier: str | None = None
) -> RouterSignals:
    recent_history = history[-6:]
    history_text = (
        "\n".join(f"{turn['role'].upper()}: {turn['content']}" for turn in recent_history)
        if recent_history
        else "(no prior turns)"
    )

    user_content = "\n".join(
        [
            f"Customer plan tier: {plan_tier if plan_tier is not None else 'unknown'}",
            "",
            "Recent conversation history:",
            history_text,
            "",
            "Latest customer message to classify:",
            user_message,
        ]
    )

    response = await anthropic.messages.create(
        model=MODELS["classifier"],
        max_tokens=512,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
        tools=[EMIT_ROUTING_TOOL],
        tool_choice={"type": "tool", "name": "emit_routing"},
    )

    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_use is None:
        raise RuntimeError("RouterAgent: model did not return an emit_routing tool call")

    return tool_use.input
