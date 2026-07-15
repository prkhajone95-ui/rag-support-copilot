"""Port of src/lib/chunking.ts -- transcribed line-by-line for exact parity."""

import re
from dataclasses import dataclass

from app.config import CHUNK_OVERLAP, CHUNK_SIZE

HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")


@dataclass
class DocChunk:
    content: str
    section: str
    order: int


@dataclass
class _HeadingBlock:
    path: str
    text: str


def _split_into_blocks(content: str) -> list[_HeadingBlock]:
    """Splits markdown into blocks by heading (levels 1-3), tracking a heading
    "path" (e.g. "Title > Section > Subsection") for each block of body text."""
    lines = re.split(r"\r?\n", content)
    blocks: list[_HeadingBlock] = []
    headings: list[str | None] = [None, None, None]
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_lines
        text = "\n".join(current_lines).strip()
        if len(text) > 0:
            path = " > ".join(h for h in headings if h)
            blocks.append(_HeadingBlock(path=path or "Document", text=text))
        current_lines = []

    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            flush()
            level = len(match.group(1))
            headings[level - 1] = match.group(2).strip()
            for i in range(level, 3):
                headings[i] = None
            continue
        current_lines.append(line)
    flush()

    return blocks


def _split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def _hard_split(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Hard character-window split for a single paragraph longer than chunk_size."""
    if len(text) <= chunk_size:
        return [text]
    step = max(1, chunk_size - overlap)
    parts: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        parts.append(text[start:end])
        if end >= len(text):
            break
        start += step
    return parts


def _chunk_section_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Packs paragraphs into ~chunk_size chunks with ~overlap chars of trailing
    paragraph(s) repeated at the start of the next chunk."""
    raw_paragraphs = _split_paragraphs(text)
    if len(raw_paragraphs) == 0:
        return []

    # Ensure no atomic paragraph exceeds chunk_size by pre-splitting it.
    paragraphs: list[str] = []
    for p in raw_paragraphs:
        if len(p) > chunk_size:
            paragraphs.extend(_hard_split(p, chunk_size, overlap))
        else:
            paragraphs.append(p)

    joined = "\n\n".join(paragraphs)
    if len(joined) <= chunk_size:
        return [joined]

    chunks: list[str] = []
    start = 0

    while start < len(paragraphs):
        end = start
        length = 0
        while end < len(paragraphs):
            sep = 2 if length > 0 else 0
            next_len = length + sep + len(paragraphs[end])
            if next_len > chunk_size and end > start:
                break
            length = next_len
            end += 1
        if end == start:
            end = start + 1

        chunks.append("\n\n".join(paragraphs[start:end]))

        if end >= len(paragraphs):
            break

        # Step back from `end` accumulating trailing paragraphs to build overlap.
        back_len = 0
        overlap_start = end
        while overlap_start > start:
            candidate_len = len(paragraphs[overlap_start - 1])
            if back_len + candidate_len > overlap and overlap_start < end:
                break
            back_len += candidate_len
            overlap_start -= 1
            if back_len >= overlap:
                break

        start = overlap_start if overlap_start > start else end

    return chunks


def chunk_markdown(
    content: str, chunk_size: int | None = None, overlap: int | None = None
) -> list[DocChunk]:
    chunk_size = chunk_size if chunk_size is not None else CHUNK_SIZE
    overlap = overlap if overlap is not None else CHUNK_OVERLAP

    blocks = _split_into_blocks(content)
    chunks: list[DocChunk] = []
    order = 0

    for block in blocks:
        pieces = _chunk_section_text(block.text, chunk_size, overlap)
        for piece in pieces:
            if len(piece.strip()) == 0:
                continue
            chunks.append(DocChunk(content=piece, section=block.path, order=order))
            order += 1

    return chunks
