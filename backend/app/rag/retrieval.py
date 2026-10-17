"""Chunking and BM25 retrieval for "Ask my notes" (syllabus Unit 7, Generative AI).

Retrieval-augmented generation (RAG) means: before a language model answers, we *retrieve* the
few passages of the student's own notes that are most relevant to the question and give the
model only those. The model is told to answer from them and cite them, which makes made-up
answers ("hallucinations") much less likely and lets the student check every claim.

This module does the retrieval half, in plain Python with no machine-learning libraries:

1. **Chunking.** Each uploaded file's text is cut into overlapping chunks of about 500–800
   characters. Cuts prefer a sentence or line end, then a space, so words aren't split. Chunks
   overlap by about OVERLAP characters so an idea that straddles a cut is still found whole in
   one chunk. PDFs are chunked page by page, so every chunk knows its page number. Text and
   Markdown files have no pages, so they are chunked section by section instead (a section
   runs from one Markdown heading to the next) and each chunk records its heading. Chunks
   never cross a page or section boundary, so a citation always points at one place.

2. **Tokenising.** Text → lowercase words (letters and digits) → drop stopwords ("the", "is",
   "which"…) and one-letter words → a tiny plural rule ("models" → "model").

3. **Ranking with BM25** (the classic search-engine formula, "Best Match 25"). For each query
   term t and chunk d:

       idf(t)      = ln( (N − df(t) + 0.5) / (df(t) + 0.5) + 1 )
       tf_part     = tf(t, d) · (K1 + 1) / ( tf(t, d) + K1 · (1 − B + B · |d| / avgdl) )
       score(d)    = Σ over query terms of idf(t) · tf_part

   - N: number of chunks; df(t): how many chunks contain t. Rare words get a higher idf, so
     "photosynthesis" counts far more than "process".
   - tf(t, d): how often t appears in d. Repeats help, but with diminishing returns (K1).
   - |d| / avgdl: long chunks are penalised a little (B) so they don't win just by being long.

   Chunks that share no words with the question score 0 and are never returned.

Results are deterministic. Chunks are computed on the fly and cached in memory per material
(keyed by its id and a hash of its text), so nothing is stored in the database.

Limitations: BM25 matches *words*, not meaning, so a question phrased with different words
from the notes ("car" vs "vehicle") can miss. Embeddings would fix that; they're a possible
extension.
"""

import hashlib
import math
import re
import uuid
from collections import Counter
from dataclasses import dataclass, field

from app.services.materials import STOP as MATERIAL_STOPWORDS

CHUNK_MIN = 500
CHUNK_TARGET = 700
CHUNK_MAX = 800
OVERLAP = 150
K1 = 1.5
B = 0.75
DEFAULT_TOP_K = 5

# materials.STOP only lists words of 4+ letters (it filters keywords that long); questions also
# need the short ones removed.
STOPWORDS = MATERIAL_STOPWORDS | set(
    "a an and are as at be but by can did do for had has he her his how i if in is it its me my "
    "no not of on or our she so the to us was we who why you also does tell explain describe "
    "define give list many much".split()
)


# --- Chunking -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Chunk:
    material_id: uuid.UUID
    filename: str
    index: int  # position within the material, from 0
    text: str
    start: int  # character offsets into the material's extracted text
    end: int
    page: int | None = None  # PDF page number, or None for text/Markdown files
    section: str | None = None  # nearest Markdown heading, for files without pages
    tokens: tuple[str, ...] = field(default=(), compare=False, repr=False)


def _cut_point(text: str, start: int, stop: int) -> int:
    """Where to end a chunk that begins at `start`, never past `stop`."""
    if stop - start <= CHUNK_MAX:
        return stop
    lo, hi = start + CHUNK_MIN, start + CHUNK_MAX
    window = text[lo:hi]
    # Prefer the sentence/line end closest to the target size, then any space.
    for pattern in (r"[.!?](?=\s)|\n", r"\s"):
        ends = [m.end() + lo for m in re.finditer(pattern, window)]
        if ends:
            return min(ends, key=lambda e: abs(e - (start + CHUNK_TARGET)))
    return hi


def _next_start(text: str, end: int, floor: int) -> int:
    """Step back OVERLAP characters from `end`, then forward to the start of a word."""
    pos = max(end - OVERLAP, floor + 1)
    while pos < end and not text[pos - 1].isspace():
        pos += 1
    return pos


_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$", flags=re.MULTILINE)


def _sections(text: str) -> list[tuple[None, int, int, str | None]]:
    """Spans from one Markdown heading to the next; text before the first heading has none."""
    starts = [m.start() for m in _HEADING.finditer(text)]
    if not starts or starts[0] != 0:
        starts.insert(0, 0)
    spans = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(text)
        heading = _HEADING.match(text, start)
        spans.append((None, start, end, heading.group(1)[:80] if heading else None))
    return spans


def chunk_material(
    material_id: uuid.UUID, filename: str, text: str, pages: list[dict] | None
) -> list[Chunk]:
    """Split one material into overlapping chunks that each know their page (or section)."""
    spans = [(p["page"], p["start"], p["end"], None) for p in pages or []] or _sections(text)
    chunks: list[Chunk] = []
    for page, span_start, span_end, section in spans:
        start = span_start
        while start < span_end:
            end = _cut_point(text, start, span_end)
            raw = text[start:end]
            body = raw.strip()
            if body:
                lead = len(raw) - len(raw.lstrip())
                chunks.append(
                    Chunk(
                        material_id=material_id,
                        filename=filename,
                        index=len(chunks),
                        text=body,
                        start=start + lead,
                        end=start + lead + len(body),
                        page=page,
                        section=section,
                        tokens=tuple(tokenize(body)),
                    )
                )
            if end >= span_end:
                break
            start = _next_start(text, end, start)
    return chunks


_cache: dict[tuple[uuid.UUID, str], list[Chunk]] = {}
_CACHE_LIMIT = 256


def chunks_for(
    material_id: uuid.UUID, filename: str, text: str, pages: list[dict] | None
) -> list[Chunk]:
    """`chunk_material`, cached in memory per material and text version."""
    key = (material_id, hashlib.sha1(text.encode(), usedforsecurity=False).hexdigest())
    if key not in _cache:
        if len(_cache) >= _CACHE_LIMIT:
            _cache.pop(next(iter(_cache)))  # drop the oldest entry
        _cache[key] = chunk_material(material_id, filename, text, pages)
    return _cache[key]


# --- Tokenising and BM25 --------------------------------------------------------------------


def tokenize(text: str) -> list[str]:
    """Lowercase words, without stopwords, with a simple plural rule ("models" → "model")."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for w in words:
        if len(w) < 2 or w in STOPWORDS:
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
            w = w[:-1]
        out.append(w)
    return out


@dataclass(frozen=True)
class ScoredChunk:
    chunk: Chunk
    score: float
    matched_terms: list[str]  # query terms found in this chunk, for "how it found this"


def bm25_rank(query: str, chunks: list[Chunk], top_k: int = DEFAULT_TOP_K) -> list[ScoredChunk]:
    """Rank `chunks` against `query` with BM25 and return the best `top_k` with score > 0.

    Steps (see the module docstring for the formula):
    1. tokenise the query and every chunk;
    2. count term frequency (tf) in each chunk and document frequency (df) across chunks;
    3. idf = how rare each query term is across all chunks;
    4. add up idf × saturated, length-normalised tf for each query term.
    """
    query_terms = list(dict.fromkeys(tokenize(query)))  # unique, in order
    if not query_terms or not chunks:
        return []
    docs = [c.tokens or tuple(tokenize(c.text)) for c in chunks]
    n = len(docs)
    avgdl = sum(len(d) for d in docs) / n or 1.0
    df = Counter(term for d in docs for term in set(d))
    idf = {t: math.log((n - df[t] + 0.5) / (df[t] + 0.5) + 1) for t in query_terms}

    scored = []
    for chunk, doc in zip(chunks, docs, strict=True):
        tf = Counter(doc)
        score, matched = 0.0, []
        for t in query_terms:
            if tf[t] == 0:
                continue
            matched.append(t)
            norm = K1 * (1 - B + B * len(doc) / avgdl)
            score += idf[t] * tf[t] * (K1 + 1) / (tf[t] + norm)
        if score > 0:
            scored.append(ScoredChunk(chunk, round(score, 4), matched))
    # Highest score first; ties keep document order so results are stable.
    scored.sort(key=lambda s: (-s.score, str(s.chunk.material_id), s.chunk.index))
    return scored[:top_k]
