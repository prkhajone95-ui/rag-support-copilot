"""Port of src/lib/retrieval.test.ts -- pure function tests, no DB/network."""

from app.ingestion.retrieval import RetrievedChunk, _ScorableCandidate, cosine_similarity, rank_top_k


def test_cosine_similarity_identical_vectors_is_one():
    a = [1.0, 2.0, 3.0]
    assert abs(cosine_similarity(a, a) - 1.0) < 1e-9


def test_cosine_similarity_orthogonal_vectors_is_zero():
    a = [1.0, 0.0]
    b = [0.0, 1.0]
    assert cosine_similarity(a, b) == 0.0


def test_cosine_similarity_mismatched_lengths_is_zero():
    assert cosine_similarity([1.0, 2.0], [1.0, 2.0, 3.0]) == 0.0


def test_cosine_similarity_empty_vectors_is_zero():
    assert cosine_similarity([], []) == 0.0


def test_cosine_similarity_zero_vector_is_zero():
    assert cosine_similarity([0.0, 0.0], [1.0, 1.0]) == 0.0


def test_rank_top_k_orders_descending_and_truncates():
    query = [1.0, 0.0]
    candidates = [
        _ScorableCandidate(
            embedding=[0.0, 1.0], chunk_id="c1", document_id="d1", doc_title="T1", section="S1", content="low"
        ),
        _ScorableCandidate(
            embedding=[1.0, 0.0], chunk_id="c2", document_id="d1", doc_title="T1", section="S1", content="high"
        ),
        _ScorableCandidate(
            embedding=[0.7, 0.7], chunk_id="c3", document_id="d1", doc_title="T1", section="S1", content="mid"
        ),
    ]
    results = rank_top_k(query, candidates, k=2)
    assert len(results) == 2
    assert results[0].chunk_id == "c2"
    assert results[1].chunk_id == "c3"
    assert results[0].score >= results[1].score
