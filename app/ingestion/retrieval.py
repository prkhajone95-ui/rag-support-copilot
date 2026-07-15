"""Port of src/lib/retrieval.ts -- brute-force cosine similarity, no vector index."""

import json
import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import TOP_K
from app.db.models import Chunk, Document, DocStatus
from app.ingestion.embeddings import embed_texts


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    doc_title: str
    section: str
    content: str
    score: float


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or len(a) == 0:
        return 0.0

    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b):
        dot += x * y
        norm_a += x * x
        norm_b += y * y

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


@dataclass
class _ScorableCandidate:
    embedding: list[float]
    chunk_id: str
    document_id: str
    doc_title: str
    section: str
    content: str


def rank_top_k(
    query_embedding: list[float], candidates: list[_ScorableCandidate], k: int
) -> list[RetrievedChunk]:
    """Scores every candidate against a query embedding and returns the top k, descending."""
    scored = [
        RetrievedChunk(
            chunk_id=c.chunk_id,
            document_id=c.document_id,
            doc_title=c.doc_title,
            section=c.section,
            content=c.content,
            score=cosine_similarity(query_embedding, c.embedding),
        )
        for c in candidates
    ]
    scored.sort(key=lambda r: r.score, reverse=True)
    return scored[:k]


def retrieve_top_k(session: Session, query: str, k: int = TOP_K) -> list[RetrievedChunk]:
    chunks = (
        session.execute(
            select(Chunk)
            .join(Document)
            .where(Document.status == DocStatus.READY)
            .options(joinedload(Chunk.document))
        )
        .scalars()
        .all()
    )

    if len(chunks) == 0:
        return []

    query_embedding = embed_texts([query], "query")[0]

    candidates = [
        _ScorableCandidate(
            embedding=json.loads(chunk.embedding),
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            doc_title=chunk.document.title,
            section=chunk.section,
            content=chunk.content,
        )
        for chunk in chunks
    ]

    return rank_top_k(query_embedding, candidates, k)
