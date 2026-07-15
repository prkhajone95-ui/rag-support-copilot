import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.deps import get_session, require_role
from api.schemas import DocCreateRequest
from app.db.models import AgentUser, Document, DocCategory
from app.ingestion.ingest import ingest_document

router = APIRouter()


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower().strip())
    slug = re.sub(r"(^-|-$)", "", slug)
    return slug or "document"


@router.get("/api/docs")
def list_docs(
    session: Session = Depends(get_session), _agent: AgentUser = Depends(require_role("ADMIN"))
):
    docs = session.query(Document).order_by(Document.updated_at.desc()).all()
    return [
        {
            "id": d.id,
            "title": d.title,
            "category": d.category.value,
            "sourceFilename": d.source_filename,
            "status": d.status.value,
            "version": d.version,
            "chunkCount": d.chunk_count,
            "createdAt": d.created_at.isoformat(),
            "updatedAt": d.updated_at.isoformat(),
        }
        for d in docs
    ]


@router.post("/api/docs")
def create_doc(
    body: DocCreateRequest,
    session: Session = Depends(get_session),
    _agent: AgentUser = Depends(require_role("ADMIN")),
):
    if not body.title or not body.category or not body.content:
        raise HTTPException(status_code=400, detail="title, category, and content are all required")

    try:
        category = DocCategory(body.category)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid category: {body.category}")

    result = ingest_document(session, body.title, category, body.content, f"{_slugify(body.title)}.md")
    session.commit()
    return {"documentId": result.document_id, "chunkCount": result.chunk_count}


@router.post("/api/docs/{doc_id}/reingest")
def reingest_doc(
    doc_id: str, session: Session = Depends(get_session), _agent: AgentUser = Depends(require_role("ADMIN"))
):
    doc = session.get(Document, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    result = ingest_document(session, doc.title, doc.category, doc.content, doc.source_filename)
    session.commit()
    return {"documentId": result.document_id, "chunkCount": result.chunk_count}
