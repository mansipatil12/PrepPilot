"""Metadata-only ranking of candidate videos (SPEC §7).

What we can see: title, description, channel, duration, language, publish date, view count.
What we can't: what's actually said in the video. So:
- relevance (50%): share of the topic's key words found in the title (counted double) and
  description; candidates mentioning none of them are filtered out,
- duration fit (25%): 5 minutes up to min(30, 2 × session length) scores best; under 2 minutes
  (shorts) and live streams are filtered out; very long videos score low,
- language (10%): matches the preferred language, unknown is neutral, a mismatch is penalised,
- context (10%): mentions the subject or the academic level,
- popularity (5%, capped): a weak tiebreak only — popularity is not treated as quality.
"""

import math
import re
from dataclasses import dataclass

from app.providers.video_search import VideoCandidate

NOTICE = (
    "Ranked using titles, descriptions, channel names and durations only. The videos' contents "
    "and transcripts were not checked, and popularity isn't treated as a sign of quality."
)
STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "into",
    "its",
    "are",
    "how",
    "what",
    "of",
    "to",
    "in",
    "a",
    "an",
    "on",
    "by",
    "law",
    "laws",
}
MIN_SECONDS = 120


@dataclass(frozen=True)
class Ranked:
    candidate: VideoCandidate
    score: float
    reasons: list[str]


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in STOPWORDS}


def _duration_fit(seconds: int | None, session_minutes: int) -> float:
    if seconds is None:
        return 0.5
    minutes = seconds / 60
    upper = min(30, 2 * session_minutes)
    if 5 <= minutes <= upper:
        return 1.0
    if minutes < 5:
        return 0.4 + 0.12 * minutes
    if minutes <= 60:
        return max(0.3, 1 - (minutes - upper) / 60)
    return 0.2


def rank(
    candidates: list[VideoCandidate],
    topic: str,
    subject: str | None = None,
    level: str | None = None,
    language: str = "en",
    session_minutes: int = 45,
    limit: int = 5,
) -> list[Ranked]:
    key = _words(topic)
    out = []
    for c in candidates:
        if c.live or (c.duration_seconds is not None and c.duration_seconds < MIN_SECONDS):
            continue
        title, desc = _words(c.title), _words(c.description or "")
        if key:
            relevance = (2 * len(key & title) + len(key & desc)) / (3 * len(key))
        else:
            relevance = 0.5
        if key and not (key & (title | desc)):
            continue
        reasons = [f"Mentions {len(key & (title | desc))} of {len(key)} key words of the topic"]
        fit = _duration_fit(c.duration_seconds, session_minutes)
        if c.duration_seconds is not None:
            mins = round(c.duration_seconds / 60)
            verdict = "fits a study session" if fit >= 0.9 else "longer or shorter than ideal"
            reasons.append(f"{mins} min — {verdict}")
        if c.language is None:
            lang = 0.5
        elif c.language.lower().startswith(language.lower()):
            lang = 1.0
            reasons.append("In your preferred language")
        else:
            lang = 0.0
            reasons.append(f"Language looks like '{c.language}', not your preferred one")
        text = f"{c.title} {c.description or ''}".lower()
        context = 0.0
        if subject and subject.lower() in text:
            context += 0.5
            reasons.append(f"Mentions {subject}")
        if level and level.lower() in text:
            context += 0.5
            reasons.append(f"Mentions {level}")
        popularity = min(1.0, math.log10((c.view_count or 0) + 1) / 7)
        score = 0.5 * relevance + 0.25 * fit + 0.1 * lang + 0.1 * context + 0.05 * popularity
        out.append(Ranked(c, round(score, 4), reasons))
    out.sort(key=lambda r: (-r.score, r.candidate.title))
    return out[:limit]
