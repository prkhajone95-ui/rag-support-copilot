"""Port of src/lib/docFiles.ts + src/lib/ingest.ts."""

import json
import math
import os
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chunk, Document, DocCategory, DocStatus
from app.ingestion.chunking import chunk_markdown
from app.ingestion.embeddings import embed_texts

DOCS_ROOT = os.path.join(os.getcwd(), "content", "docs")

_CATEGORY_BY_FOLDER = {
    "billing": DocCategory.BILLING,
    "features": DocCategory.FEATURES,
    "troubleshooting": DocCategory.TROUBLESHOOTING,
}

_TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)


@dataclass
class DocFileEntry:
    file_path: str
    rel_path: str
    content: str
    title: str
    category: DocCategory


def find_markdown_files(directory: str) -> list[str]:
    files: list[str] = []
    for entry in sorted(os.listdir(directory)):
        full_path = os.path.join(directory, entry)
        if os.path.isdir(full_path):
            files.extend(find_markdown_files(full_path))
        elif entry.lower().endswith(".md"):
            files.append(full_path)
    return files


def derive_title(content: str, fallback: str) -> str:
    match = _TITLE_RE.search(content)
    return match.group(1).strip() if match else fallback


def derive_category(file_path: str) -> DocCategory:
    folder = os.path.basename(os.path.dirname(file_path)).lower()
    return _CATEGORY_BY_FOLDER.get(folder, DocCategory.GENERAL)


def load_doc_files() -> list[DocFileEntry]:
    """Reads every markdown file under content/docs, deriving title/category for each."""
    files = find_markdown_files(DOCS_ROOT)
    entries: list[DocFileEntry] = []
    for file_path in files:
        rel_path = os.path.relpath(file_path, os.getcwd())
        with open(file_path, encoding="utf-8") as f:
            content = f.read()
        fallback = os.path.splitext(os.path.basename(file_path))[0]
        title = derive_title(content, fallback)
        category = derive_category(file_path)
        entries.append(
            DocFileEntry(
                file_path=file_path, rel_path=rel_path, content=content, title=title, category=category
            )
        )
    return entries


@dataclass
class IngestDocumentResult:
    document_id: str
    chunk_count: int


def ingest_document(
    session: Session, title: str, category: DocCategory, content: str, source_filename: str
) -> IngestDocumentResult:
    """Upsert-by-title ingestion: replaces an existing document's chunks (bumping
    its version) or creates a new one, then chunks + embeds + writes Chunk rows."""
    existing = session.execute(select(Document).where(Document.title == title)).scalars().first()

    if existing:
        document_id = existing.id
        for chunk in session.execute(select(Chunk).where(Chunk.document_id == document_id)).scalars().all():
            session.delete(chunk)
        session.flush()
        existing.category = category
        existing.source_filename = source_filename
        existing.content = content
        existing.status = DocStatus.INGESTING
        existing.version = existing.version + 1
        existing.chunk_count = 0
        session.flush()
    else:
        document = Document(
            title=title,
            category=category,
            source_filename=source_filename,
            content=content,
            status=DocStatus.PENDING,
            version=1,
            chunk_count=0,
        )
        session.add(document)
        session.flush()
        document_id = document.id
        document.status = DocStatus.INGESTING
        session.flush()

    chunks = chunk_markdown(content)

    if len(chunks) == 0:
        doc = session.get(Document, document_id)
        doc.status = DocStatus.READY
        doc.chunk_count = 0
        session.flush()
        return IngestDocumentResult(document_id=document_id, chunk_count=0)

    embeddings = embed_texts([c.content for c in chunks], "document")

    for i, chunk in enumerate(chunks):
        session.add(
            Chunk(
                document_id=document_id,
                content=chunk.content,
                section=chunk.section,
                order=chunk.order,
                embedding=json.dumps(embeddings[i]),
                token_count=math.ceil(len(chunk.content) / 4),
            )
        )

    doc = session.get(Document, document_id)
    doc.status = DocStatus.READY
    doc.chunk_count = len(chunks)
    session.flush()

    return IngestDocumentResult(document_id=document_id, chunk_count=len(chunks))
