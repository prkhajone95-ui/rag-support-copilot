import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from api.deps import get_current_agent, get_session
from app.db.models import AgentUser, Conversation, ConvStatus, Escalation

router = APIRouter()


@router.get("/api/conversations")
def list_conversations(
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    session: Session = Depends(get_session),
    _agent: AgentUser = Depends(get_current_agent),
):
    query = select(Conversation).options(joinedload(Conversation.customer)).order_by(Conversation.created_at.desc())

    if status and status != "ALL":
        try:
            query = query.where(Conversation.status == ConvStatus(status))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}")

    if date_from:
        query = query.where(Conversation.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        query = query.where(Conversation.created_at <= datetime.fromisoformat(date_to))

    conversations = session.execute(query.limit(100)).unique().scalars().all()

    return [
        {
            "id": c.id,
            "customerName": c.customer.name if c.customer else "Anonymous",
            "channel": c.channel.value,
            "status": c.status.value,
            "startedAt": c.started_at.isoformat(),
        }
        for c in conversations
    ]


@router.get("/api/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    session: Session = Depends(get_session),
    _agent: AgentUser = Depends(get_current_agent),
):
    conversation = (
        session.execute(
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .options(
                joinedload(Conversation.customer),
                joinedload(Conversation.messages),
                joinedload(Conversation.escalation),
            )
        )
        .unique()
        .scalars()
        .first()
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages = sorted(conversation.messages, key=lambda m: m.created_at)

    escalation = None
    if conversation.escalation:
        e = conversation.escalation
        escalation = {
            "id": e.id,
            "reason": e.reason.value,
            "reasonDetail": e.reason_detail,
            "status": e.status.value,
            "suggestedReply": e.suggested_reply,
            "suppressedAnswer": e.suppressed_answer,
            "retrievedSources": json.loads(e.retrieved_sources) if e.retrieved_sources else [],
        }

    return {
        "id": conversation.id,
        "customerName": conversation.customer.name if conversation.customer else "Anonymous",
        "status": conversation.status.value,
        "startedAt": conversation.started_at.isoformat(),
        "messages": [
            {
                "id": m.id,
                "role": m.role.value,
                "content": m.content,
                "createdAt": m.created_at.isoformat(),
            }
            for m in messages
        ],
        "escalation": escalation,
    }
