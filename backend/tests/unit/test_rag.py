"""Ask my notes: chunking, BM25 ranking and citation validation (pure functions)."""

import uuid

from app.rag.retrieval import (
    CHUNK_MAX,
    Chunk,
    bm25_rank,
    chunk_material,
    chunks_for,
    tokenize,
)
from app.services.notes_qa import GroundedAnswer, validate_citations

MID = uuid.uuid4()


def _paged(pages: list[str]) -> tuple[str, list[dict]]:
    """Build extracted text + page spans the way materials._extract does for PDFs."""
    text, spans = "", []
    for i, body in enumerate(pages, start=1):
        start = len(text)
        text += body + "\n\n"
        spans.append({"page": i, "start": start, "end": len(text)})
    return text, spans


def _sentences(word: str, n: int) -> str:
    return " ".join(f"Sentence {i} talks about {word} in some detail here." for i in range(n))


def test_chunks_respect_page_spans_and_size():
    text, spans = _paged([_sentences("photosynthesis", 40), "Short page about osmosis.", ""])
    chunks = chunk_material(MID, "bio.pdf", text, spans)
    page1 = [c for c in chunks if c.page == 1]
    assert len(page1) > 1
    assert all(len(c.text) <= CHUNK_MAX for c in chunks)
    assert all("osmosis" not in c.text for c in page1)  # chunks never cross a page boundary
    (page2,) = [c for c in chunks if c.page == 2]
    assert page2.text == "Short page about osmosis."
    assert not [c for c in chunks if c.page == 3]  # empty pages make no chunks
    for c in chunks:  # offsets point back into the original text
        assert text[c.start : c.end] == c.text
        span = spans[c.page - 1]
        assert span["start"] <= c.start and c.end <= span["end"]


def test_chunks_overlap_and_cut_at_word_boundaries():
    text, spans = _paged([_sentences("energy", 40)])
    chunks = chunk_material(MID, "a.pdf", text, spans)
    for a, b in zip(chunks, chunks[1:], strict=False):
        assert b.start < a.end  # overlap
        assert text[b.start - 1].isspace()  # next chunk starts at a word
        assert a.text.endswith(".")  # cut at a sentence end


def test_text_files_are_chunked_by_section_and_record_the_heading():
    text = (
        "Intro.\n\n## Hallucination\n\n"
        + _sentences("hallucination", 30)
        + "\n\n## Ethics\nBe fair."
    )
    chunks = chunk_material(MID, "n.md", text, [])
    assert all(c.page is None for c in chunks)
    assert [c.section for c in chunks][0] is None  # text before the first heading
    assert {c.section for c in chunks[1:-1]} == {"Hallucination"}
    assert chunks[-1].section == "Ethics" and chunks[-1].text.startswith("## Ethics")
    # No chunk crosses into the next section.
    assert all("## Ethics" not in c.text for c in chunks if c.section == "Hallucination")


def test_chunk_cache_reuses_and_invalidates_on_new_text():
    a = chunks_for(MID, "n.md", "Some notes about vectors.", [])
    assert chunks_for(MID, "n.md", "Some notes about vectors.", []) is a
    assert chunks_for(MID, "n.md", "Different notes about forces.", []) is not a


def test_tokenize_lowercases_drops_stopwords_and_plurals():
    assert tokenize("What are the Models of LLMs, and why?") == ["model", "llm"]
    assert tokenize("class analysis") == ["class", "analysis"]


def _chunk(i: int, text: str) -> Chunk:
    return Chunk(MID, "n.md", i, text, 0, len(text), tokens=tuple(tokenize(text)))


def test_bm25_ranks_the_relevant_chunk_first():
    chunks = [
        _chunk(0, "Newton's laws describe force, mass and acceleration of a body."),
        _chunk(1, "Photosynthesis converts light energy into chemical energy in chloroplasts."),
        _chunk(2, "Hallucination: a language model gives a fluent but false answer."),
        _chunk(3, "Energy is conserved; kinetic energy and potential energy add up."),
    ]
    ranked = bm25_rank("Where does photosynthesis happen? chloroplasts?", chunks, top_k=3)
    assert ranked[0].chunk.index == 1
    assert ranked[0].matched_terms == ["photosynthesis", "chloroplast"]
    assert all(s.score > 0 for s in ranked)
    assert [s.score for s in ranked] == sorted((s.score for s in ranked), reverse=True)


def test_bm25_rare_terms_outweigh_common_ones():
    chunks = [
        _chunk(0, "energy energy energy in many places"),
        _chunk(1, "energy and entropy"),
        _chunk(2, "energy of motion"),
    ]
    ranked = bm25_rank("entropy energy", chunks)
    assert ranked[0].chunk.index == 1


def test_bm25_returns_nothing_without_shared_words():
    assert bm25_rank("football world cup", [_chunk(0, "Photosynthesis in leaves.")]) == []
    assert bm25_rank("the and of", [_chunk(0, "Photosynthesis in leaves.")]) == []


def test_invalid_citations_are_dropped_from_list_and_text():
    answer = GroundedAnswer(
        answer="LLMs predict the next token [S1]. They can hallucinate [S9][S2].",
        cited_source_ids=["S1", "S7"],
        covered=True,
    )
    text, cited, dropped = validate_citations(answer, {"S1", "S2", "S3"})
    assert cited == ["S1", "S2"]
    assert dropped == ["S7", "S9"]
    assert "[S9]" not in text and "[S2]" in text
