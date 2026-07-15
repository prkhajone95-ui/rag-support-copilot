"""Port of src/lib/chunking.test.ts (behavioral parity checks, not a byte-for-byte
transcription of every original fixture -- see conversation history for the
cross-implementation TS/Python diff that separately verified exact parity on
the real content/docs/*.md corpus)."""

from app.ingestion.chunking import chunk_markdown


def test_single_short_document_produces_one_chunk():
    content = "# Title\n\nJust one short paragraph here."
    chunks = chunk_markdown(content, chunk_size=800, overlap=150)
    assert len(chunks) == 1
    assert chunks[0].section == "Title"
    assert chunks[0].order == 0


def test_heading_less_document_uses_document_section():
    content = "Just a paragraph with no heading at all."
    chunks = chunk_markdown(content, chunk_size=800, overlap=150)
    assert len(chunks) == 1
    assert chunks[0].section == "Document"


def test_nested_headings_build_a_path():
    content = "# Title\n\n## Section\n\n### Subsection\n\nBody text here."
    chunks = chunk_markdown(content, chunk_size=800, overlap=150)
    assert chunks[0].section == "Title > Section > Subsection"


def test_shallower_heading_resets_deeper_levels():
    content = "# Title\n\n## Section A\n\n### Sub A\n\nBody A\n\n## Section B\n\nBody B"
    chunks = chunk_markdown(content, chunk_size=800, overlap=150)
    sections = [c.section for c in chunks]
    assert "Title > Section A > Sub A" in sections
    assert "Title > Section B" in sections


def test_hard_split_never_exceeds_chunk_size():
    long_paragraph = "word " * 500  # ~2500 chars, single paragraph, no blank lines
    content = f"# Title\n\n{long_paragraph}"
    chunks = chunk_markdown(content, chunk_size=800, overlap=150)
    assert len(chunks) > 1
    assert all(len(c.content) <= 800 for c in chunks)


def test_order_increments_globally_across_document():
    content = "# A\n\nFirst.\n\n# B\n\nSecond.\n\n# C\n\nThird."
    chunks = chunk_markdown(content, chunk_size=800, overlap=150)
    assert [c.order for c in chunks] == list(range(len(chunks)))


def test_overlap_repeats_trailing_paragraph_in_next_chunk():
    paragraphs = [f"Paragraph number {i} with some extra words to add length." for i in range(20)]
    content = "# Title\n\n" + "\n\n".join(paragraphs)
    chunks = chunk_markdown(content, chunk_size=200, overlap=50)
    assert len(chunks) > 1
    # the last paragraph-worth of chunk N should reappear at the start of chunk N+1
    for i in range(len(chunks) - 1):
        tail_para = chunks[i].content.split("\n\n")[-1]
        assert chunks[i + 1].content.startswith(tail_para)


def test_empty_preamble_before_first_heading_is_dropped():
    content = "\n\n   \n\n# Title\n\nBody text."
    chunks = chunk_markdown(content, chunk_size=800, overlap=150)
    assert len(chunks) == 1
    assert chunks[0].section == "Title"
