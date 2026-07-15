from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from api.deps import get_current_agent, get_session
from api.schemas import FeedbackRequest
from app.db.models import AgentUser, Conversation, Feedback, Message, Rating

router = APIRouter()


@router.post("/api/feedback")
def submit_feedback(body: FeedbackRequest, session: Session = Depends(get_session)):
    if not body.messageId or body.rating not in ("UP", "DOWN"):
        raise HTTPException(status_code=400, detail="messageId and a rating of UP or DOWN are required")

    flagged_for_review = body.rating == "DOWN"

    existing = session.execute(select(Feedback).where(Feedback.message_id == body.messageId)).scalars().first()
    if existing:
        existing.rating = Rating(body.rating)
        existing.comment = body.comment
        existing.flagged_for_review = flagged_for_review
        feedback = existing
    else:
        feedback = Feedback(
            message_id=body.messageId,
            rating=Rating(body.rating),
            comment=body.comment,
            flagged_for_review=flagged_for_review,
        )
        session.add(feedback)

    session.commit()
    return {
        "id": feedback.id,
        "messageId": feedback.message_id,
        "rating": feedback.rating.value,
        "comment": feedback.comment,
        "flaggedForReview": feedback.flagged_for_review,
    }


@router.get("/api/feedback")
def list_flagged_feedback(
    session: Session = Depends(get_session), _agent: AgentUser = Depends(get_current_agent)
):
    rows = (
        session.execute(
            select(Feedback)
            .where(Feedback.flagged_for_review.is_(True))
            .options(
                joinedload(Feedback.message)
                .joinedload(Message.conversation)
                .joinedload(Conversation.customer)
            )
            .order_by(Feedback.created_at.desc())
        )
        .unique()
        .scalars()
        .all()
    )

    return [
        {
            "id": f.id,
            "rating": f.rating.value,
            "comment": f.comment,
            "createdAt": f.created_at.isoformat(),
            "messageContent": f.message.content,
            "conversationId": f.message.conversation_id,
            "customerName": f.message.conversation.customer.name if f.message.conversation.customer else None,
        }
        for f in rows
    ]
