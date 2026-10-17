import time

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.providers.base import Provenance, ProviderError, guarded_call
from app.providers.llm import MockLLMProvider
from app.providers.questions import QuestionDraft, SeededQuestionProvider
from app.providers.registry import build_providers
from app.providers.video_search import MockVideoSearchProvider, VideoSearchQuery


def test_mock_video_search_never_returns_urls_and_says_so():
    result = MockVideoSearchProvider().search(VideoSearchQuery(topic="Kinematics"))
    assert result.provenance == Provenance.MOCK
    assert result.notice and "not real" in result.notice
    assert result.candidates
    for c in result.candidates:
        assert c.url is None and c.video_id is None
        assert c.provenance == Provenance.MOCK


def test_mock_llm_is_deterministic_and_labelled():
    llm = MockLLMProvider()
    a, b = llm.complete("Explain velocity"), llm.complete("Explain velocity")
    assert a == b
    assert a.provenance == Provenance.MOCK
    assert a.text.startswith("[Mock response")


def test_seeded_questions_span_difficulties_and_hide_nothing_invalid():
    provider = SeededQuestionProvider()
    qs = provider.get_questions("maths.quadratics.roots", count=3)
    assert sorted(q.difficulty for q in qs) == [1, 2, 3]
    assert all(q.provenance == Provenance.SEEDED for q in qs)
    assert provider.get_questions("maths.quadratics.roots", count=2, difficulties=[1]) == [
        q for q in qs if q.difficulty == 1
    ]
    assert provider.get_questions("unknown.topic", count=3) == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"correct_index": 4},
        {"options": ["A"]},
        {"options": ["Same", "same "]},
        {"difficulty": 5},
    ],
)
def test_question_draft_rejects_invalid_structured_output(overrides):
    base = dict(
        topic_key="t",
        stem="Q?",
        options=["A", "B", "C"],
        correct_index=0,
        explanation="",
        difficulty=1,
        provenance=Provenance.GENERATED,
    )
    with pytest.raises(ValidationError):
        QuestionDraft(**{**base, **overrides})


def test_guarded_call_times_out():
    with pytest.raises(ProviderError) as exc:
        guarded_call("slow", "op", lambda: time.sleep(1), timeout=0.05)
    assert "timed out" in exc.value.reason


def test_guarded_call_wraps_unexpected_errors():
    def boom():
        raise RuntimeError("secret detail")

    with pytest.raises(ProviderError) as exc:
        guarded_call("flaky", "op", boom, timeout=1)
    assert exc.value.reason == "RuntimeError"


def test_guarded_call_returns_result():
    assert guarded_call("ok", "op", lambda: 42, timeout=1) == 42


def test_registry_falls_back_visibly_when_credentials_missing():
    providers = build_providers(
        Settings(llm_provider="anthropic", video_search_provider="youtube", youtube_api_key=None)
    )
    by_kind = {s.kind: s for s in providers.statuses}
    assert providers.video_search.is_mock
    assert by_kind["video_search"].requested == "youtube"
    assert by_kind["video_search"].fallback_reason == "YOUTUBE_API_KEY is not set"
    assert by_kind["llm"].fallback_reason == "ANTHROPIC_API_KEY is not set"


def test_registry_defaults_have_no_fallbacks():
    providers = build_providers(Settings())
    assert all(s.fallback_reason is None for s in providers.statuses)
