from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.db.base import SessionLocal
from app.db.models import AgentUser
from app.services.auth import decode_access_token


def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def get_current_agent(
    authorization: str | None = Header(default=None), session: Session = Depends(get_session)
) -> AgentUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")

    token = authorization.split(" ", 1)[1]
    payload = decode_access_token(token)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    agent = session.get(AgentUser, payload["sub"])
    if agent is None:
        raise HTTPException(status_code=401, detail="Agent no longer exists")

    return agent


def require_role(*roles: str):
    """Authorization gate on top of authentication: restricts a route to agents
    whose role is one of `roles` (e.g. require_role("ADMIN")). Escalation/
    conversation workflow stays open to any authenticated agent; knowledge-base
    management (doc CRUD, doc-suggestion moderation, gap-scan) is admin-only."""

    def _dependency(agent: AgentUser = Depends(get_current_agent)) -> AgentUser:
        if agent.role.value not in roles:
            raise HTTPException(
                status_code=403, detail=f"Requires role: {' or '.join(roles)} (you are {agent.role.value})"
            )
        return agent

    return _dependency
