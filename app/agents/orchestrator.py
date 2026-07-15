"""Port of src/lib/agents/orchestrator.ts -- run_turn, the per-message pipeline."""

import asyncio
import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session, joinedload

from app.agents.escalation import TRIGGER_TO_REASON, decide_escalation
from app.agents.handoff_drafting import draft_handoff
from app.agents.retrieval_qa import run_retrieval_qa
from app.agents.router import run_router
from app.agents.sentiment_reviewer import run_sentiment_reviewer
from app.agents.types import TurnResult
from app.db.models import Conversation, ConvStatus, Escalation, Message, MsgRole
from app.services.slack import notify_escalation


async def run_turn(session: Session, conversation_id: str, customer_id: str | None, user_message: str) -> TurnResult:
    conversation = (
        session.query(Conversation)
        .options(joinedload(Conversation.messages), joinedload(Conversation.customer))
        .filter(Conversation.id == conversation_id)
        .one()
    )

    prior_messages = sorted(conversation.messages, key=lambda m: m.created_at)

    session.add(Message(conversation_id=conversation_id, role=MsgRole.USER, content=user_message))
    session.flush()

    history = [
        {"role": "user" if m.role == MsgRole.USER else "assistant", "content": m.content}
        for m in prior_messages
        if m.role in (MsgRole.USER, MsgRole.ASSISTANT)
    ]

    customer_message_history = [m.content for m in prior_messages if m.role == MsgRole.USER]

    plan_tier = conversation.customer.plan if conversation.customer else None

    # Router's output only feeds decide_escalation (not retrieval_qa/sentiment_reviewer's
    # inputs), so it has no data dependency on the other two calls -- run all three
    # concurrently instead of router-then-gather to shave its latency off the critical path.
    router_signals, retrieval, sentiment = await asyncio.gather(
        run_router(user_message, history, plan_tier),
        run_retrieval_qa(session, user_message, history, customer_id),
        run_sentiment_reviewer(user_message, customer_message_history),
    )

    decision = decide_escalation(user_message, router_signals, retrieval, sentiment)

    session.add(
        Message(
            conversation_id=conversation_id,
            role=MsgRole.ASSISTANT,
            content=retrieval["answer"],
            citations=json.dumps(retrieval["citations"]),
            confidence=retrieval["answer_confidence"],
            sentiment=sentiment["sentiment"],
            frustration_score=sentiment["frustration_score"],
            tool_calls=json.dumps(retrieval["toolCallLog"]),
        )
    )
    session.flush()

    handoff_message: str | None = None

    if decision["escalate"] and decision["trigger"]:
        now1 = datetime.now(timezone.utc)
        now2 = datetime.now(timezone.utc)
        transcript_messages = [
            {"role": m.role.value, "content": m.content, "createdAt": m.created_at.isoformat()}
            for m in prior_messages
        ] + [
            {"role": "USER", "content": user_message, "createdAt": now1.isoformat()},
            {"role": "ASSISTANT", "content": retrieval["answer"], "createdAt": now2.isoformat()},
        ]
        transcript_text = "\n".join(f"{m['role']}: {m['content']}" for m in transcript_messages)

        handoff = await draft_handoff(transcript_text, decision["trigger"], retrieval, sentiment)

        handoff_message = handoff["customer_message"]

        session.add(
            Escalation(
                conversation_id=conversation_id,
                reason=TRIGGER_TO_REASON[decision["trigger"]],
                reason_detail=(
                    f'Escalated due to trigger "{decision["trigger"]}" '
                    f'(router intent: {router_signals["intent_category"]}, '
                    f'sentiment: {sentiment["sentiment"]}, frustration: {sentiment["frustration_score"]}).'
                ),
                transcript_snapshot=json.dumps(transcript_messages),
                retrieved_sources=json.dumps(retrieval["citations"]),
                suggested_reply=handoff["suggested_reply"],
                suppressed_answer=decision["suppressAnswer"],
            )
        )

        conversation.status = ConvStatus.ESCALATED
        session.flush()

        asyncio.create_task(
            _notify_escalation_swallow_errors(conversation_id, decision["trigger"], user_message[:200])
        )
    else:
        resolved_at = datetime.now(timezone.utc)
        started_at = conversation.started_at
        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=timezone.utc)
        resolution_time_seconds = round((resolved_at - started_at).total_seconds())
        conversation.status = ConvStatus.BOT_RESOLVED
        conversation.resolved_at = resolved_at
        conversation.resolution_time_seconds = resolution_time_seconds
        session.flush()

    return {
        "answer": None if decision["suppressAnswer"] else retrieval["answer"],
        "citations": [] if decision["suppressAnswer"] else retrieval["citations"],
        "escalated": decision["escalate"],
        "escalationTrigger": decision["trigger"],
        "handoffMessage": handoff_message if decision["escalate"] else None,
        "toolCallLog": retrieval["toolCallLog"],
    }


async def _notify_escalation_swallow_errors(conversation_id: str, reason: str, customer_snippet: str) -> None:
    try:
        await notify_escalation(conversation_id, reason, customer_snippet)
    except Exception:  # noqa: BLE001 - fire-and-forget, matches TS's .catch(() => {})
        pass
