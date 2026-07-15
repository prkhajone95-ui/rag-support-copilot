from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.deps import get_current_agent, get_session
from api.schemas import LoginRequest
from app.db.models import AgentUser
from app.services.auth import create_access_token, verify_password

router = APIRouter()


@router.post("/auth/login")
def login(body: LoginRequest, session: Session = Depends(get_session)):
    agent = session.execute(select(AgentUser).where(AgentUser.email == body.email)).scalars().first()
    if not agent or not verify_password(body.password, agent.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(agent.id, agent.email, agent.name, agent.role.value)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": agent.id, "email": agent.email, "name": agent.name, "role": agent.role.value},
    }


@router.get("/auth/me")
def me(agent: AgentUser = Depends(get_current_agent)):
    """Validates a bearer token and returns the current user -- used by the UI to
    restore a session from a persisted (cookie-stored) token after a page reload."""
    return {"id": agent.id, "email": agent.email, "name": agent.name, "role": agent.role.value}
