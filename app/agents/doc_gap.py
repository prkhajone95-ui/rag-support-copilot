"""Port of src/lib/agents/docGap.ts -- batch job, not per-turn."""

import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy.orm import Session

from app.agents.anthropic_client import MODELS, anthropic
from app.db.models import Conversation, DocCategory, DocSuggestion, Escalation, EscalationReason, Feedback, Message, Rating

THIRTY_DAYS = timedelta(days=30)
MIN_EVIDENCE_FOR_DATE_FILTER = 5
EVIDENCE_TAKE = 30

EMIT_DOC_SUGGESTIONS_TOOL = {
    "name": "emit_doc_suggestions",
    "description": "Propose new help documentation articles to fill recurring gaps found in support evidence.",
    "input_schema": {
        "type": "object",
        "properties": {
            "suggestions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "category": {
                            "type": "string",
                            "enum": ["BILLING", "FEATURES", "TROUBLESHOOTING", "GENERAL"],
                        },
                        "draft_body": {"type": "string", "description": "Draft help article body in markdown."},
                        "rationale": {
                            "type": "string",
                            "description": "Why this cluster of evidence indicates a documentation gap.",
                        },
                    },
                    "required": ["title", "category", "draft_body", "rationale"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["suggestions"],
        "additionalProperties": False,
    },
    "strict": True,
}

SYSTEM_PROMPT = """You are Loopline's documentation gap analyst. You are given a set of support
interactions where the automated system either had low confidence in its answer or received a
thumbs-down from the customer. Cluster these into recurring documentation gaps and draft a
concise, useful help article per cluster to fill each gap. Only propose distinct clusters that
the evidence genuinely supports -- do not manufacture gaps out of a single unrelated incident.
Always call emit_doc_suggestions exactly once."""


async def run_doc_gap_scan(session: Session) -> dict:
    since = datetime.now(timezone.utc) - THIRTY_DAYS

    low_confidence_escalations = (
        session.execute(
            select(Escalation)
            .where(Escalation.reason == EscalationReason.LOW_CONFIDENCE, Escalation.created_at >= since)
            .options(joinedload(Escalation.conversation).joinedload(Conversation.messages))
            .order_by(Escalation.created_at.desc())
            .limit(EVIDENCE_TAKE)
        )
        .unique()
        .scalars()
        .all()
    )
    if len(low_confidence_escalations) < MIN_EVIDENCE_FOR_DATE_FILTER:
        low_confidence_escalations = (
            session.execute(
                select(Escalation)
                .where(Escalation.reason == EscalationReason.LOW_CONFIDENCE)
                .options(joinedload(Escalation.conversation).joinedload(Conversation.messages))
                .order_by(Escalation.created_at.desc())
                .limit(EVIDENCE_TAKE)
            )
            .unique()
            .scalars()
            .all()
        )

    down_feedback = (
        session.execute(
            select(Feedback)
            .where(Feedback.rating == Rating.DOWN, Feedback.created_at >= since)
            .options(joinedload(Feedback.message).joinedload(Message.conversation).joinedload(Conversation.messages))
            .order_by(Feedback.created_at.desc())
            .limit(EVIDENCE_TAKE)
        )
        .unique()
        .scalars()
        .all()
    )
    if len(down_feedback) < MIN_EVIDENCE_FOR_DATE_FILTER:
        down_feedback = (
            session.execute(
                select(Feedback)
                .where(Feedback.rating == Rating.DOWN)
                .options(joinedload(Feedback.message).joinedload(Message.conversation).joinedload(Conversation.messages))
                .order_by(Feedback.created_at.desc())
                .limit(EVIDENCE_TAKE)
            )
            .unique()
            .scalars()
            .all()
        )

    if len(low_confidence_escalations) == 0 and len(down_feedback) == 0:
        return {"created": 0}

    evidence_blocks: list[str] = []
    evidence_ids: list[str] = []

    for escalation in low_confidence_escalations:
        evidence_ids.append(escalation.id)
        msgs = sorted(escalation.conversation.messages, key=lambda m: m.created_at)[-6:]
        transcript_tail = "\n".join(f"{m.role.value}: {m.content}" for m in msgs)
        evidence_blocks.append(
            f"[Escalation {escalation.id} - LOW_CONFIDENCE]\n{escalation.reason_detail}\n"
            f"Transcript tail:\n{transcript_tail}"
        )

    for feedback in down_feedback:
        evidence_ids.append(feedback.id)
        msgs = sorted(feedback.message.conversation.messages, key=lambda m: m.created_at)[-6:]
        transcript_tail = "\n".join(f"{m.role.value}: {m.content}" for m in msgs)
        comment_suffix = f": {feedback.comment}" if feedback.comment else ""
        evidence_blocks.append(
            f"[Feedback {feedback.id} - DOWN{comment_suffix}]\n"
            f"Flagged message: {feedback.message.content}\nTranscript tail:\n{transcript_tail}"
        )

    response = await anthropic.messages.create(
        model=MODELS["reasoning"],
        max_tokens=4096,
        output_config={"effort": "high"},
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Evidence ({len(evidence_blocks)} items):\n\n" + "\n\n".join(evidence_blocks),
            }
        ],
        tools=[EMIT_DOC_SUGGESTIONS_TOOL],
        tool_choice={"type": "tool", "name": "emit_doc_suggestions"},
    )

    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_use is None:
        raise RuntimeError("DocGapAgent: model did not return an emit_doc_suggestions tool call")

    parsed = tool_use.input

    created = 0
    for suggestion in parsed["suggestions"]:
        session.add(
            DocSuggestion(
                title=suggestion["title"],
                category=DocCategory(suggestion["category"]),
                draft_body=suggestion["draft_body"],
                rationale=suggestion["rationale"],
                evidence_ids=json.dumps(evidence_ids),
                status="pending",
            )
        )
        created += 1
    session.flush()

    return {"created": created}
