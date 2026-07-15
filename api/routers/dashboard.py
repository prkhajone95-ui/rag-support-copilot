from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.deps import get_current_agent, get_session
from api.schemas import AskMetricsRequest, ToneCheckRequest
from app.agents.analytics_query import answer_metrics_question
from app.agents.tone_check import check_tone
from app.db.models import AgentUser, Message

router = APIRouter()


@router.post("/api/dashboard/ask-metrics")
async def ask_metrics(
    body: AskMetricsRequest,
    session: Session = Depends(get_session),
    _agent: AgentUser = Depends(get_current_agent),
):
    if not body.question or not body.question.strip():
        raise HTTPException(status_code=400, detail="question is required")

    try:
        answer = await answer_metrics_question(session, body.question)
        return {"answer": answer}
    except Exception as err:  # noqa: BLE001
        print(f"[ask-metrics] failed {err}")
        raise HTTPException(status_code=500, detail="Failed to answer question")


@router.post("/api/dashboard/tone-check")
async def tone_check(
    body: ToneCheckRequest,
    session: Session = Depends(get_session),
    _agent: AgentUser = Depends(get_current_agent),
):
    if not body.conversationId or not body.draftReply:
        raise HTTPException(status_code=400, detail="conversationId and draftReply are required")

    messages = (
        session.execute(
            select(Message)
            .where(Message.conversation_id == body.conversationId)
            .order_by(Message.created_at.asc())
        )
        .scalars()
        .all()
    )

    if len(messages) == 0:
        raise HTTPException(status_code=404, detail="Conversation not found")

    conversation_context = "\n".join(f"{m.role.value}: {m.content}" for m in messages)

    try:
        result = await check_tone(body.draftReply, conversation_context)
        return result
    except Exception as err:  # noqa: BLE001
        print(f"[tone-check] failed {err}")
        raise HTTPException(status_code=500, detail="Tone check failed")
