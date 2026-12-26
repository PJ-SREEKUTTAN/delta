"""Run from the project root:  python -m pytest -q
These tests never call Google: they use the keyword path only."""
from backend import document_processor as dp
from backend import rag
from backend.services import gemini_service


def test_chunking_respects_limit_and_keeps_text():
    text = "\n\n".join(f"Paragraph {i}. " + "word " * 60 for i in range(10))
    chunks = dp.chunk_text(text, max_chars=500, overlap=50)
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)
    assert "Paragraph 9." in " ".join(chunks)


def test_long_paragraph_is_split():
    chunks = dp.chunk_text("x" * 2500, max_chars=900, overlap=100)
    assert len(chunks) >= 3 and all(len(c) <= 900 for c in chunks)


def test_clean_text():
    assert dp.clean_text("a\r\n\r\n\r\n\r\nb\x00  c") == "a\n\nb c"


def test_overview_is_indexed_and_found_by_keywords():
    index = rag.build_index(embed=False)
    assert index["chunks"], "college_overview.md should produce chunks"
    hits = rag.keyword_search(index, "Which diploma branches are offered?", 3)
    assert hits and "Computer Engineering" in hits[0]["text"]


def test_unrelated_query_finds_nothing():
    index = rag.build_index(embed=False)
    assert rag.keyword_search(index, "bitcoin price", 3) == []


def test_context_and_sources_numbering():
    chunks = [
        {"title": "A", "text": "one", "url": "https://a"},
        {"title": "B", "text": "two", "url": ""},
        {"title": "A", "text": "three", "url": "https://a"},
    ]
    ctx = gemini_service.format_context(chunks)
    assert "[1] A" in ctx and "[2] B" in ctx
    assert [s["n"] for s in gemini_service.sources_for(chunks)] == [1, 2]
    assert gemini_service.format_context([]) == ""
