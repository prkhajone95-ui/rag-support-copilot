import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from api.deps import get_current_agent, get_session
from api.schemas import EscalationReplyRequest, EscalationStatusRequest
from app.db.models import (
    AgentUser,
    Conversation,
    ConvStatus,
    Escalation,
    EscalationStatus,
    Message,
    MsgRole,
)

router = APIRouter()


def _apply_status_change(session: Session, escalation_id: str, status: str, agent_id: str | None) -> Escalation | None:
    if status == EscalationStatus.CLAIMED.value:
        escalation = session.get(Escalation, escalation_id)
        if escalation is None:
            return None
        escalation.status = EscalationStatus.CLAIMED
        escalation.claimed_by_agent_id = agent_id
        session.flush()
        return escalation

    if status == EscalationStatus.RESOLVED.value:
        escalation = (
            session.execute(
                select(Escalation)
                .where(Escalation.id == escalation_id)
                .options(joinedload(Escalation.conversation))
            )
            .scalars()
            .first()
        )
        if escalation is None:
            return None
        resolved_at = datetime.now(timezone.utc)
        started_at = escalation.conversation.started_at
        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=timezone.utc)
        resolution_time_seconds = max(0, round((resolved_at - started_at).total_seconds()))
        escalation.conversation.status = ConvStatus.AGENT_RESOLVED
        escalation.conversation.resolved_at = resolved_at
        escalation.conversation.resolution_time_seconds = resolution_time_seconds
        escalation.status = EscalationStatus.RESOLVED
        escalation.resolved_at = resolved_at
        session.flush()
        return escalation

    raise ValueError(f"Unsupported status transition: {status}")


def _serialize_escalation(e: Escalation) -> dict:
    return {
        "id": e.id,
        "conversationId": e.conversation_id,
        "reason": e.reason.value,
        "reasonDetail": e.reason_detail,
        "status": e.status.value,
        "suppressedAnswer": e.suppressed_answer,
        "claimedByAgentId": e.claimed_by_agent_id,
        "createdAt": e.created_at.isoformat(),
        "resolvedAt": e.resolved_at.isoformat() if e.resolved_at else None,
    }


@router.get("/api/queue")
def get_queue(session: Session = Depends(get_session), _agent: AgentUser = Depends(get_current_agent)):
    escalations = (
        session.execute(
            select(Escalation)
            .where(Escalation.status.in_([EscalationStatus.PENDING, EscalationStatus.CLAIMED]))
            .options(
                joinedload(Escalation.conversation).joinedload(Conversation.messages),
                joinedload(Escalation.claimed_by_agent),
            )
            .order_by(Escalation.created_at.asc())
        )
        .unique()
        .scalars()
        .all()
    )

    result = []
    for e in escalations:
        user_messages = sorted(
            [m for m in e.conversation.messages if m.role == MsgRole.USER], key=lambda m: m.created_at
        )
        snippet = user_messages[0].content if user_messages else "(no user message)"
        result.append(
            {
                **_serialize_escalation(e),
                "customerMessageSnippet": snippet[:200],
                "claimedByAgentName": e.claimed_by_agent.name if e.claimed_by_agent else None,
            }
        )
    return result


@router.patch("/api/escalations/{escalation_id}")
def patch_escalation_status(
    escalation_id: str,
    body: EscalationStatusRequest,
    session: Session = Depends(get_session),
    agent: AgentUser = Depends(get_current_agent),
):
    agent_id = body.claimedByAgentId or agent.id
    try:
        updated = _apply_status_change(session, escalation_id, body.status, agent_id)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

    if updated is None:
        raise HTTPException(status_code=404, detail="Escalation not found")

    session.commit()
    return _serialize_escalation(updated)


@router.post("/api/escalations/{escalation_id}/reply")
def post_escalation_reply(
    escalation_id: str,
    body: EscalationReplyRequest,
    session: Session = Depends(get_session),
    _agent: AgentUser = Depends(get_current_agent),
):
    content = body.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Reply content is required")

    escalation = session.get(Escalation, escalation_id)
    if escalation is None:
        raise HTTPException(status_code=404, detail="Escalation not found")

    message = Message(conversation_id=escalation.conversation_id, role=MsgRole.AGENT, content=content)
    session.add(message)
    session.commit()

    return {
        "id": message.id,
        "conversationId": message.conversation_id,
        "role": message.role.value,
        "content": message.content,
        "createdAt": message.created_at.isoformat(),
    }
