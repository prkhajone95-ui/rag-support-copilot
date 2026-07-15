import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.deps import get_session
from api.schemas import ChatRequest
from app.agents.orchestrator import run_turn
from app.db.models import Channel, Conversation, Customer

router = APIRouter()

_CUSTOMER_EMAILS = {"jane": "jane@example.com", "bob": "bob@example.com"}


def _resolve_customer_id(session: Session, customer_key: str | None) -> str | None:
    if not customer_key or customer_key == "guest":
        return None
    email = _CUSTOMER_EMAILS.get(customer_key)
    if not email:
        return None
    customer = session.execute(select(Customer).where(Customer.email == email)).scalars().first()
    return customer.id if customer else None


@router.post("/api/chat")
async def post_chat(body: ChatRequest, session: Session = Depends(get_session)):
    if not body.sessionId or not body.message:
        raise HTTPException(status_code=400, detail="sessionId and message are required")

    conversation = (
        session.execute(select(Conversation).where(Conversation.session_id == body.sessionId)).scalars().first()
    )

    if conversation is None:
        customer_id = _resolve_customer_id(session, body.customerKey)
        conversation = Conversation(session_id=body.sessionId, customer_id=customer_id, channel=Channel.WIDGET)
        session.add(conversation)
        session.flush()

    result = await run_turn(session, conversation.id, conversation.customer_id, body.message)
    session.commit()
    return result


@router.get("/api/chat")
def get_chat(sessionId: str | None = None, session: Session = Depends(get_session)):
    if not sessionId:
        return {"conversationId": None, "customerId": None, "messages": []}

    conversation = (
        session.execute(select(Conversation).where(Conversation.session_id == sessionId)).scalars().first()
    )

    if conversation is None:
        return {"conversationId": None, "customerId": None, "messages": []}

    messages = sorted(conversation.messages, key=lambda m: m.created_at)

    return {
        "conversationId": conversation.id,
        "customerId": conversation.customer_id,
        "status": conversation.status.value,
        "messages": [
            {
                "id": m.id,
                "role": m.role.value,
                "content": m.content,
                "citations": json.loads(m.citations) if m.citations else None,
                "confidence": m.confidence,
                "sentiment": m.sentiment,
                "frustrationScore": m.frustration_score,
                "toolCalls": json.loads(m.tool_calls) if m.tool_calls else None,
                "createdAt": m.created_at.isoformat(),
            }
            for m in messages
        ],
    }
