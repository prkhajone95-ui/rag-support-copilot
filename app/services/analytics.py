"""Port of src/lib/analytics.ts -- getAnalyticsSummary aggregation math."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import Conversation, ConvStatus, Escalation

TREND_DAYS = 14


def _day_key(date: datetime) -> str:
    return date.strftime("%Y-%m-%d")


def get_analytics_summary(session: Session) -> dict:
    since = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
        days=TREND_DAYS - 1
    )

    total_conversations = session.execute(select(func.count(Conversation.id))).scalar_one()
    bot_resolved_count = session.execute(
        select(func.count(Conversation.id)).where(Conversation.status == ConvStatus.BOT_RESOLVED)
    ).scalar_one()
    escalated_count = session.execute(select(func.count(Escalation.id))).scalar_one()

    avg_bot_resolution_seconds = (
        session.execute(
            select(func.avg(Conversation.resolution_time_seconds)).where(
                Conversation.status == ConvStatus.BOT_RESOLVED
            )
        ).scalar_one()
        or 0
    )
    avg_human_resolution_seconds = (
        session.execute(
            select(func.avg(Conversation.resolution_time_seconds)).where(
                Conversation.status == ConvStatus.AGENT_RESOLVED
            )
        ).scalar_one()
        or 0
    )

    reason_groups = session.execute(
        select(Escalation.reason, func.count(Escalation.id)).group_by(Escalation.reason)
    ).all()

    trend_bot_resolved = (
        session.execute(
            select(Conversation.created_at).where(
                Conversation.status == ConvStatus.BOT_RESOLVED, Conversation.created_at >= since
            )
        )
        .scalars()
        .all()
    )
    trend_escalations = (
        session.execute(select(Escalation.created_at).where(Escalation.created_at >= since)).scalars().all()
    )

    deflection_rate = bot_resolved_count / total_conversations if total_conversations > 0 else 0
    time_saved_seconds = max(0, settings.human_avg_resolution_seconds - avg_bot_resolution_seconds) * bot_resolved_count
    cost_saved = (time_saved_seconds / 3600) * settings.assumed_agent_hourly_cost

    escalation_reason_breakdown = [{"reason": reason.value, "count": count} for reason, count in reason_groups]

    days = [_day_key(since + timedelta(days=i)) for i in range(TREND_DAYS)]

    bot_map = {d: 0 for d in days}
    for created_at in trend_bot_resolved:
        key = _day_key(created_at)
        if key in bot_map:
            bot_map[key] += 1

    esc_map = {d: 0 for d in days}
    for created_at in trend_escalations:
        key = _day_key(created_at)
        if key in esc_map:
            esc_map[key] += 1

    daily_trend = [
        {"date": date, "botResolved": bot_map[date], "escalated": esc_map[date]} for date in days
    ]

    return {
        "totalConversations": total_conversations,
        "botResolvedCount": bot_resolved_count,
        "escalatedCount": escalated_count,
        "deflectionRate": deflection_rate,
        "avgBotResolutionSeconds": avg_bot_resolution_seconds,
        "avgHumanResolutionSeconds": avg_human_resolution_seconds,
        "timeSavedSeconds": time_saved_seconds,
        "costSaved": cost_saved,
        "escalationReasonBreakdown": escalation_reason_breakdown,
        "dailyTrend": daily_trend,
    }
