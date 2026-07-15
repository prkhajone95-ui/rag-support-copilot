"""Port of src/lib/voyage.ts -- real Voyage embeddings call + deterministic
local fallback used when VOYAGE_API_KEY is unset."""

import re
from typing import Literal

import httpx

from app.config import settings

VOYAGE_EMBEDDINGS_URL = "https://api.voyageai.com/v1/embeddings"
VOYAGE_MODEL = "voyage-3.5"
BATCH_SIZE = 64

# Dimensionality used for the local fallback embedding below. Arbitrary but
# fixed so fallback vectors are internally consistent (cosine similarity
# between two fallback vectors is meaningful; between a fallback vector and
# a real Voyage vector it is not, but those two never coexist in one deploy).
FALLBACK_DIMENSIONS = 1024

_WORD_RE = re.compile(r"[a-z0-9]+")

_warned_no_api_key = False


def fallback_embed(text: str) -> list[float]:
    """Deterministic, dependency-free "embedding" used when VOYAGE_API_KEY is not
    configured. It hashes each lowercased word into a slot of a fixed-size vector
    and L2-normalizes the result, so cosine similarity still rewards literal
    keyword overlap between texts. This is NOT a semantic embedding -- it exists
    purely so ingestion, retrieval, and the demo UI keep working end-to-end
    without network access or a paid API key."""
    vector = [0.0] * FALLBACK_DIMENSIONS
    words = _WORD_RE.findall(text.lower())

    for word in words:
        hash_ = 0
        for ch in word:
            # JS's `(hash * 31 + charCode) >>> 0` truncates to uint32 on every
            # iteration, not just at the end -- replicate that exactly.
            hash_ = (hash_ * 31 + ord(ch)) & 0xFFFFFFFF
        vector[hash_ % FALLBACK_DIMENSIONS] += 1

    norm = sum(v * v for v in vector) ** 0.5
    if norm > 0:
        return [v / norm for v in vector]
    return vector


def _embed_batch(texts: list[str], input_type: Literal["document", "query"]) -> list[list[float]]:
    response = httpx.post(
        VOYAGE_EMBEDDINGS_URL,
        headers={
            "Authorization": f"Bearer {settings.voyage_api_key}",
            "Content-Type": "application/json",
        },
        json={"input": texts, "model": VOYAGE_MODEL, "input_type": input_type},
        timeout=60,
    )
    if response.status_code >= 400:
        raise RuntimeError(
            f"Voyage embeddings request failed ({response.status_code} {response.reason_phrase}): {response.text}"
        )
    data = response.json()["data"]
    return [item["embedding"] for item in sorted(data, key=lambda item: item["index"])]


def embed_texts(texts: list[str], input_type: Literal["document", "query"]) -> list[list[float]]:
    global _warned_no_api_key

    if len(texts) == 0:
        return []

    if not settings.voyage_api_key:
        if not _warned_no_api_key:
            print(
                "[voyage] VOYAGE_API_KEY is not set -- using a local deterministic fallback embedding "
                "instead of calling the Voyage API. Retrieval will work but is keyword-based, not semantic."
            )
            _warned_no_api_key = True
        return [fallback_embed(t) for t in texts]

    results: list[list[float]] = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        results.extend(_embed_batch(batch, input_type))

    return results
