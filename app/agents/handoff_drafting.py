"""Port of src/lib/agents/handoffDrafting.ts."""

from app.agents.anthropic_client import MODELS, anthropic
from app.agents.types import EscalationTrigger, HandoffDraft, RetrievalQaResult, SentimentSignals

EMIT_HANDOFF_TOOL = {
    "name": "emit_handoff",
    "description": "Draft the handoff materials for escalating this conversation to a human agent.",
    "input_schema": {
        "type": "object",
        "properties": {
            "customer_message": {
                "type": "string",
                "description": (
                    "Short, warm acknowledgment plus a handoff line telling the customer a human "
                    "will follow up."
                ),
            },
            "agent_briefing": {
                "type": "string",
                "description": "2-3 sentence internal summary for the human agent picking this up.",
            },
            "suggested_reply": {
                "type": "string",
                "description": "A draft reply the human agent can send, informed by the retrieved answer.",
            },
        },
        "required": ["customer_message", "agent_briefing", "suggested_reply"],
        "additionalProperties": False,
    },
    "strict": True,
}

SYSTEM_PROMPT = """You are Loopline's escalation handoff writer. A conversation is being escalated
to a human support agent. Write:
1. customer_message: a short, warm acknowledgment and handoff line for the customer (do not answer
   their question here, just acknowledge and reassure a human will follow up).
2. agent_briefing: a concise 2-3 sentence internal summary of the situation for the human agent,
   including why it was escalated.
3. suggested_reply: a draft reply the human agent could send, grounded in the retrieved answer and
   account context, but not sent automatically.
Always call emit_handoff exactly once."""

TRIGGER_DESCRIPTIONS: dict[EscalationTrigger, str] = {
    "sensitive_cancellation": "The customer indicated they want to cancel or close their account.",
    "sensitive_billing_dispute": "The customer is disputing a charge or alleging fraud/unauthorized billing.",
    "sensitive_legal": "The customer raised a legal threat or complaint.",
    "explicit_request": "The customer explicitly asked to speak with a human.",
    "sentiment": "The customer appears frustrated or upset based on sentiment analysis.",
    "low_confidence": "The automated system had low confidence in its retrieved answer.",
}


async def draft_handoff(
    transcript: str,
    trigger: EscalationTrigger,
    retrieval_result: RetrievalQaResult,
    sentiment: SentimentSignals,
) -> HandoffDraft:
    lines = [
        f"Escalation trigger: {trigger} — {TRIGGER_DESCRIPTIONS[trigger]}",
        f"Sentiment: {sentiment['sentiment']} (frustration score {sentiment['frustration_score']}) "
        f"— {sentiment['sentiment_note']}",
        "",
        "Best available automated answer (may be incomplete or low confidence):",
        retrieval_result["answer"],
        f"(retrieval_confidence: {retrieval_result['retrieval_confidence']}, "
        f"answer_confidence: {retrieval_result['answer_confidence']})",
    ]
    if retrieval_result.get("reasoning_note"):
        lines.append(f"Reasoning note: {retrieval_result['reasoning_note']}")
    lines.extend(["", "Full conversation transcript:", transcript])

    # TS does `.filter(Boolean).join("\n")` -- this strips BOTH the omitted
    # reasoning_note line AND the "" spacer lines (both falsy), so there end up
    # being no literal blank-line separators in the final prompt. Replicate exactly.
    user_content = "\n".join(line for line in lines if line)

    response = await anthropic.messages.create(
        model=MODELS["reasoning"],
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
        tools=[EMIT_HANDOFF_TOOL],
        tool_choice={"type": "tool", "name": "emit_handoff"},
    )

    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_use is None:
        raise RuntimeError("HandoffDraftingAgent: model did not return an emit_handoff tool call")

    return tool_use.input
