"""Port of src/lib/agents/toneCheck.ts -- standalone, not wired into run_turn."""

from typing import TypedDict

from app.agents.anthropic_client import MODELS, anthropic


class ToneCheckResult(TypedDict):
    tone: str
    issues: list[str]
    suggested_rewrite: str | None


TONE_CHECK_TOOL = {
    "name": "emit_tone_check",
    "description": (
        "Emit a structured assessment of whether a draft support agent reply is appropriately "
        "toned for the customer conversation."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "tone": {
                "type": "string",
                "enum": ["appropriate", "risky"],
                "description": (
                    "'risky' if the reply could come across as dismissive, curt, sarcastic, "
                    "condescending, over-promising, or otherwise likely to escalate customer frustration."
                ),
            },
            "issues": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Specific tone issues found. Empty array if tone is appropriate.",
            },
            "suggested_rewrite": {
                "type": "string",
                "description": (
                    "A rewritten version of the draft that fixes the tone issues. Empty string if "
                    "tone is appropriate."
                ),
            },
        },
        "required": ["tone", "issues", "suggested_rewrite"],
        "additionalProperties": False,
    },
}

SYSTEM_PROMPT = (
    "You are a tone-checking assistant for customer support agents at a SaaS company called Loopline. "
    "Given the conversation context and a draft reply an agent is about to send, assess whether the tone is "
    "appropriate for the customer's emotional state. Flag replies that are curt, dismissive, sarcastic, "
    "condescending, or that make promises the company likely can't keep. Always call emit_tone_check."
)


async def check_tone(draft_reply: str, conversation_context: str) -> ToneCheckResult:
    response = await anthropic.messages.create(
        model=MODELS["classifier"],
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Conversation context:\n{conversation_context}\n\nDraft reply to review:\n{draft_reply}",
            }
        ],
        tools=[TONE_CHECK_TOOL],
        tool_choice={"type": "tool", "name": "emit_tone_check"},
    )

    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_use is None:
        raise RuntimeError("checkTone: model did not return a tool_use block")

    parsed = tool_use.input

    return {
        "tone": parsed["tone"],
        "issues": parsed.get("issues") or [],
        "suggested_rewrite": parsed["suggested_rewrite"] if parsed.get("suggested_rewrite") else None,
    }
