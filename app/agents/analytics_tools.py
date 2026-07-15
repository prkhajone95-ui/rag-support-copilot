"""Port of src/lib/agents/analyticsTools.ts -- pure DB aggregation, no LLM."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import Conversation, ConvStatus, Escalation


def _since_date(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def count_escalations_by_reason(session: Session, days: int) -> list[dict]:
    since = _since_date(days)
    rows = session.execute(
        select(Escalation.reason, func.count(Escalation.id))
        .where(Escalation.created_at >= since)
        .group_by(Escalation.reason)
    ).all()
    result = [{"reason": reason.value, "count": count} for reason, count in rows]
    result.sort(key=lambda r: r["count"], reverse=True)
    return result


def get_deflection_rate(session: Session, days: int) -> dict:
    since = _since_date(days)

    total_conversations = session.execute(
        select(func.count(Conversation.id)).where(Conversation.started_at >= since)
    ).scalar_one()
    bot_resolved_count = session.execute(
        select(func.count(Conversation.id)).where(
            Conversation.started_at >= since, Conversation.status == ConvStatus.BOT_RESOLVED
        )
    ).scalar_one()
    escalated_count = session.execute(
        select(func.count(Conversation.id)).where(
            Conversation.started_at >= since,
            Conversation.status.in_([ConvStatus.ESCALATED, ConvStatus.AGENT_RESOLVED]),
        )
    ).scalar_one()

    deflection_rate = bot_resolved_count / total_conversations if total_conversations > 0 else 0

    return {
        "days": days,
        "totalConversations": total_conversations,
        "botResolvedCount": bot_resolved_count,
        "escalatedCount": escalated_count,
        "deflectionRate": deflection_rate,
    }


def get_avg_resolution_time(session: Session, days: int) -> dict:
    since = _since_date(days)

    bot_resolved = (
        session.execute(
            select(Conversation.resolution_time_seconds).where(
                Conversation.started_at >= since,
                Conversation.status == ConvStatus.BOT_RESOLVED,
                Conversation.resolution_time_seconds.is_not(None),
            )
        )
        .scalars()
        .all()
    )

    sample_size = len(bot_resolved)
    avg_bot_resolution_seconds = (sum(bot_resolved) / sample_size) if sample_size > 0 else None

    time_saved_per_ticket = (
        max(0, settings.human_avg_resolution_seconds - avg_bot_resolution_seconds)
        if avg_bot_resolution_seconds is not None
        else 0
    )
    time_saved_seconds = time_saved_per_ticket * sample_size
    cost_saved = (time_saved_seconds / 3600) * settings.assumed_agent_hourly_cost

    return {
        "days": days,
        "avgBotResolutionSeconds": avg_bot_resolution_seconds,
        "avgHumanResolutionSeconds": settings.human_avg_resolution_seconds,
        "sampleSize": sample_size,
        "timeSavedSeconds": time_saved_seconds,
        "costSaved": cost_saved,
    }


def get_trend(session: Session, days: int) -> list[dict]:
    since = _since_date(days)

    conversations = session.execute(
        select(Conversation.started_at, Conversation.status).where(Conversation.started_at >= since)
    ).all()

    by_date: dict[str, dict] = {}
    for started_at, status in conversations:
        date = started_at.strftime("%Y-%m-%d")
        if date not in by_date:
            by_date[date] = {"date": date, "botResolved": 0, "escalated": 0}
        if status == ConvStatus.BOT_RESOLVED:
            by_date[date]["botResolved"] += 1
        elif status in (ConvStatus.ESCALATED, ConvStatus.AGENT_RESOLVED):
            by_date[date]["escalated"] += 1

    return sorted(by_date.values(), key=lambda d: d["date"])
