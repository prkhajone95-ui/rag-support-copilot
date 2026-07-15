from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_session
from app.services.analytics import get_analytics_summary

router = APIRouter()


@router.get("/api/analytics")
def analytics_summary(session: Session = Depends(get_session)):
    """Public endpoint (no auth) -- matches the original Next.js route, used by
    both the public landing-page impact counter and the authenticated dashboard."""
    return get_analytics_summary(session)
