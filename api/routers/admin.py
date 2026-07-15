import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.deps import get_current_agent, get_session, require_role
from api.schemas import DocSuggestionActionRequest
from app.agents.doc_gap import run_doc_gap_scan
from app.db.models import AgentUser, DocSuggestion
from app.ingestion.ingest import ingest_document

router = APIRouter()


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower().strip())
    slug = re.sub(r"(^-|-$)", "", slug)
    return slug or "document"


def _apply_action(session: Session, suggestion_id: str, action: str) -> DocSuggestion | None:
    suggestion = session.get(DocSuggestion, suggestion_id)
    if suggestion is None:
        return None

    if action == "approve":
        result = ingest_document(
            session, suggestion.title, suggestion.category, suggestion.draft_body, f"{_slugify(suggestion.title)}.md"
        )
        suggestion.status = "approved"
        suggestion.created_doc_id = result.document_id
        session.flush()
        return suggestion

    if action == "reject":
        suggestion.status = "rejected"
        session.flush()
        return suggestion

    raise ValueError(f"Unsupported action: {action}")


@router.get("/api/doc-suggestions")
def list_doc_suggestions(
    session: Session = Depends(get_session), _agent: AgentUser = Depends(get_current_agent)
):
    suggestions = (
        session.execute(
            select(DocSuggestion).where(DocSuggestion.status == "pending").order_by(DocSuggestion.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": s.id,
            "title": s.title,
            "category": s.category.value,
            "draftBody": s.draft_body,
            "rationale": s.rationale,
            "createdAt": s.created_at.isoformat(),
        }
        for s in suggestions
    ]


@router.patch("/api/admin/doc-suggestions/{suggestion_id}")
def patch_doc_suggestion(
    suggestion_id: str,
    body: DocSuggestionActionRequest,
    session: Session = Depends(get_session),
    _agent: AgentUser = Depends(require_role("ADMIN")),
):
    try:
        updated = _apply_action(session, suggestion_id, body.action)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

    if updated is None:
        raise HTTPException(status_code=404, detail="Suggestion not found")

    session.commit()
    return {
        "id": updated.id,
        "title": updated.title,
        "status": updated.status,
        "createdDocId": updated.created_doc_id,
    }


@router.post("/api/admin/gap-scan")
async def post_gap_scan(
    session: Session = Depends(get_session), _agent: AgentUser = Depends(require_role("ADMIN"))
):
    try:
        result = await run_doc_gap_scan(session)
        session.commit()
        return result
    except Exception as err:  # noqa: BLE001
        print(f"[gap-scan] failed {err}")
        raise HTTPException(status_code=500, detail="Gap scan failed")
