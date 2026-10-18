"""Milestone 4: video discovery, learning sessions, study materials, LLM provider handling.

External services are replaced by fakes; no network calls are made.
"""

import json

import httpx
import pytest
from pydantic import BaseModel

from app.main import app
from app.providers.base import Provenance, ProviderError
from app.providers.llm import (
    AnthropicLLMProvider,
    LLMCompletion,
    LLMProvider,
    MockLLMProvider,
    OpenRouterLLMProvider,
)
from app.providers.questions import SeededQuestionProvider
from app.providers.registry import Providers, ProviderStatus, get_providers
from app.providers.video_search import (
    MockVideoSearchProvider,
    VideoCandidate,
    VideoSearchProvider,
    VideoSearchQuery,
    VideoSearchResult,
)
from app.providers.youtube import YouTubeSearchProvider, parse_duration
from app.resources.ranking import rank
from app.services.materials import extractive_pack
from app.services.question_gen import GenQuestion, GenQuestionSet
from tests.helpers import ready_student, subject, topics_of


def video(vid, title, minutes=12, desc="", lang="en", views=1000, live=False):
    return VideoCandidate(
        video_id=vid,
        url=f"https://www.youtube.com/watch?v={vid}",
        title=title,
        description=desc,
        duration_seconds=minutes * 60,
        language=lang,
        view_count=views,
        live=live,
        provenance=Provenance.EXTERNAL,
    )


class FakeYouTube(VideoSearchProvider):
    name = "youtube"
    is_mock = False

    def __init__(self, fail=False):
        self.calls = 0
        self.fail = fail

    def search(self, query: VideoSearchQuery) -> VideoSearchResult:
        self.calls += 1
        if self.fail:
            raise ProviderError("youtube", "search", "quota_exceeded")
        return VideoSearchResult(
            provider="youtube",
            provenance=Provenance.EXTERNAL,
            candidates=[
                video("long1", f"{query.topic} full lecture", minutes=50),
                video("good1", f"{query.topic} explained | {query.subject}", minutes=14),
                video("short", f"{query.topic} in 60 seconds", minutes=1),
                video("off", "Unrelated cooking video", minutes=10),
                video("hindi", f"{query.topic} explained", minutes=12, lang="hi", views=10**7),
            ],
        )


class FakeLLM(LLMProvider):
    name = "fake-llm"
    is_mock = False
    model = "fake-model"

    def complete(self, prompt, *, system=None, max_tokens=2048):
        return LLMCompletion(
            text="ok", provider=self.name, model=self.model, provenance=Provenance.GENERATED
        )

    def complete_structured(self, prompt, output, *, system=None):
        if output is GenQuestionSet:
            return GenQuestionSet(
                questions=[
                    GenQuestion(
                        stem="Generated Q1?",
                        options=["a", "b", "c", "d"],
                        correct_index=0,
                        explanation="Because a.",
                        difficulty=1,
                    ),
                    GenQuestion(
                        stem="Broken Q?",
                        options=["a", "a"],
                        correct_index=5,
                        explanation="",
                        difficulty=2,
                    ),
                    GenQuestion(
                        stem="Generated Q2?",
                        options=["w", "x", "y", "z"],
                        correct_index=2,
                        explanation="Because y.",
                        difficulty=3,
                    ),
                ]
            )
        return output.model_validate(
            {
                "notes": [
                    {
                        "heading": "Velocity",
                        "points": ["Rate of change of position"],
                        "source_pages": [1],
                    }
                ],
                "flashcards": [
                    {
                        "front": "What is velocity?",
                        "back": "Rate of change of position",
                        "source_pages": [1],
                    }
                ],
                "key_terms": [
                    {"term": "velocity", "definition": "speed with direction", "source_pages": [1]}
                ],
                "formulas": [
                    {"formula": "v = u + at", "meaning": "final velocity", "source_pages": [2]}
                ],
                "recall_prompts": ["Explain velocity."],
            }
        )


@pytest.fixture
def providers():
    """Swap in fake providers; returns a setter."""

    def use(video_search=None, llm=None):
        p = Providers(
            llm=llm or MockLLMProvider(),
            video_search=video_search or MockVideoSearchProvider(),
            questions=SeededQuestionProvider(),
            statuses=[ProviderStatus(kind="llm", requested="x", active="x", is_mock=False)],
        )
        app.dependency_overrides[get_providers] = lambda: p
        return p

    yield use
    app.dependency_overrides.pop(get_providers, None)


# --- Pure: ranking, parsing, extractive fallback -------------------------------------------


def test_ranking_filters_and_explains_without_trusting_popularity():
    ranked = rank(
        FakeYouTube().search(VideoSearchQuery(topic="Friction", subject="Physics")).candidates,
        "Friction",
        "Physics",
        None,
        "en",
        45,
    )
    ids = [r.candidate.video_id for r in ranked]
    assert "short" not in ids and "off" not in ids  # shorts and irrelevant results dropped
    assert ids[0] == "good1"  # right length, language and subject beat 10M views
    assert ids.index("hindi") > ids.index("good1")
    assert any("Mentions Physics" in reason for reason in ranked[0].reasons)


def test_youtube_provider_parses_api_responses_and_reports_quota_honestly():
    def handler(request: httpx.Request):
        if request.url.path.endswith("/search"):
            assert request.url.params["safeSearch"] == "strict"
            return httpx.Response(200, json={"items": [{"id": {"videoId": "abc"}}]})
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": "abc",
                        "snippet": {
                            "title": "Friction explained",
                            "channelTitle": "Ch",
                            "description": "d",
                            "publishedAt": "2025-01-02T03:04:05Z",
                            "defaultAudioLanguage": "en",
                        },
                        "contentDetails": {"duration": "PT12M30S"},
                        "statistics": {"viewCount": "42"},
                    }
                ]
            },
        )

    yt = YouTubeSearchProvider("key", 5, transport=httpx.MockTransport(handler))
    result = yt.search(VideoSearchQuery(topic="Friction"))
    c = result.candidates[0]
    assert c.url == "https://www.youtube.com/watch?v=abc" and c.duration_seconds == 750
    assert c.provenance == Provenance.EXTERNAL and c.view_count == 42

    quota = YouTubeSearchProvider(
        "key", 5, transport=httpx.MockTransport(lambda r: httpx.Response(403, text="quotaExceeded"))
    )
    with pytest.raises(ProviderError) as exc:
        quota.search(VideoSearchQuery(topic="x"))
    assert exc.value.reason == "quota_exceeded"
    assert parse_duration("PT1H2M3S") == 3723 and parse_duration(None) is None


def test_extractive_fallback_never_invents_questions():
    text = (
        "Velocity is the rate of change of displacement.\n\n"
        "Acceleration refers to the rate of change of velocity over time.\n\n"
        "v = u + at\n\nVelocity and acceleration are vectors. Velocity matters."
    )
    pack = extractive_pack(text)
    assert "questions" not in pack
    assert any("Velocity" in c["back"] for c in pack["flashcards"])
    assert "v = u + at" in [f["formula"] for f in pack["formulas"]]
    assert any("velocity" == t["term"] for t in pack["key_terms"])


class _FakeAnthropicResponse:
    def __init__(self, stop_reason, parsed=None):
        self.stop_reason = stop_reason
        self.parsed_output = parsed
        self.content = []
        self.model = "claude-opus-5-5"


def test_anthropic_provider_uses_fallbacks_and_treats_refusal_as_failure(monkeypatch):
    class Out(BaseModel):
        x: int

    provider = AnthropicLLMProvider("test-key", "claude-opus-5-5", 5)
    seen = {}

    def fake_parse(**kwargs):
        seen.update(kwargs)
        return _FakeAnthropicResponse("end_turn", Out(x=1))

    monkeypatch.setattr(provider.client.beta.messages, "parse", fake_parse)
    assert provider.complete_structured("hi", Out).x == 1
    assert seen["model"] == "claude-opus-5-5" and seen["fallbacks"] == "default"
    assert seen["betas"] == ["server-side-fallback-2026-07-01"] and seen["output_format"] is Out

    monkeypatch.setattr(
        provider.client.beta.messages, "parse", lambda **k: _FakeAnthropicResponse("refusal")
    )
    with pytest.raises(ProviderError) as exc:
        provider.complete_structured("hi", Out)
    assert exc.value.reason == "refused"


def test_openrouter_provider_parses_json_and_maps_errors():
    import httpx

    class Out(BaseModel):
        x: int

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert request.headers["authorization"] == "Bearer k"
        assert body["model"] == "m:free"
        content = body["messages"][-1]["content"]
        if "Schema" in content:
            reply = {"choices": [{"message": {"content": '```json\n{"x": 7}\n```'}}]}
        elif "boom" in content:
            return httpx.Response(429)
        else:
            reply = {"choices": [{"message": {"content": "hello"}, "finish_reason": "stop"}]}
        return httpx.Response(200, json={**reply, "model": "m:free"})

    provider = OpenRouterLLMProvider("k", "m:free", 5, transport=httpx.MockTransport(handler))
    assert provider.complete("hi").text == "hello"
    assert provider.complete_structured("hi", Out).x == 7
    with pytest.raises(ProviderError) as exc:
        provider.complete("boom")
    assert exc.value.reason == "rate_limited"


# --- Resources API -------------------------------------------------------------------------


def test_mock_search_is_labelled_and_cannot_be_saved(client, providers):
    providers()
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    res = client.get("/resources/search", params={"topic_id": topic["id"]}).json()
    assert res["is_mock"] is True and "not real videos" in res["notice"]
    assert all(c["url"] is None for c in res["candidates"])
    saved = client.post(
        f"/topics/{topic['id']}/resources", json={"candidate": res["candidates"][0]}
    )
    assert saved.status_code == 422


def test_real_search_is_ranked_cached_and_saved_with_metadata(client, providers):
    yt = FakeYouTube()
    providers(video_search=yt)
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    first = client.get("/resources/search", params={"topic_id": topic["id"]}).json()
    assert first["candidates"][0]["video_id"] == "good1" and first["cached"] is False
    assert "contents and transcripts were not checked" in first["notice"]
    assert len(first["learning_sequence"]) == 7
    second = client.get("/resources/search", params={"topic_id": topic["id"]}).json()
    assert second["cached"] is True and yt.calls == 1

    top = first["candidates"][0]
    saved = client.post(
        f"/topics/{topic['id']}/resources",
        json={"candidate": top, "score": top["score"], "reasons": top["reasons"]},
    ).json()
    assert saved["embed_url"].endswith("/embed/good1") and saved["duration_seconds"] == 14 * 60
    assert client.get(f"/topics/{topic['id']}/resources").json()[0]["rank_reasons"]


def test_failed_search_says_so_instead_of_fabricating(client, providers):
    providers(video_search=FakeYouTube(fail=True))
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    res = client.get("/resources/search", params={"topic_id": topic["id"]}).json()
    assert res["candidates"] == [] and res["error"] == "quota_exceeded"
    assert "Nothing was made up" in res["notice"]


# --- Learning sessions ---------------------------------------------------------------------


def _attach(client, topic, minutes):
    candidate = video(f"v{minutes}", f"{topic['name']} explained", minutes=minutes).model_dump(
        mode="json"
    )
    return client.post(f"/topics/{topic['id']}/resources", json={"candidate": candidate}).json()


def test_long_video_gets_checkpoints_and_learning_is_measured_by_quizzes(client, providers):
    providers()
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[3]
    resource = _attach(client, topic, minutes=40)
    session = client.post(
        "/learning-sessions", json={"topic_id": topic["id"], "resource_id": resource["id"]}
    ).json()
    kinds = [s["kind"] for s in session["stages"]]
    assert kinds.count("checkpoint") == 3 and kinds[-2:] == ["quiz", "followup"]
    assert session["resource"]["embed_url"].startswith("https://www.youtube-nocookie.com/embed/")

    # Self-reported watching doesn't touch mastery.
    client.post(f"/learning-sessions/{session['id']}/video-complete")
    assert client.get(f"/topics/{topic['id']}").json()["mastery"] is None

    quiz = client.post(f"/learning-sessions/{session['id']}/stages/video-quiz/quiz").json()
    answers = [
        {"question_id": q["question_id"], "option_id": q["options"][0]["id"]}
        for q in quiz["questions"]
    ]
    res = client.post(
        f"/learning-sessions/{session['id']}/submit-quiz",
        json={"stage": "video-quiz", "answers": answers},
    )
    assert res.status_code == 200 and res.json()["result"]["total"] == 3
    assert client.get(f"/topics/{topic['id']}").json()["mastery"] is not None

    # Follow-up only after the screen-free part.
    assert (
        client.post(f"/learning-sessions/{session['id']}/stages/follow-up/quiz").status_code == 409
    )
    client.post(f"/learning-sessions/{session['id']}/screen-free-complete")
    follow = client.post(f"/learning-sessions/{session['id']}/stages/follow-up/quiz").json()
    assert follow["kind"] == "followup"
    client.post(
        f"/learning-sessions/{session['id']}/submit-quiz",
        json={
            "stage": "follow-up",
            "answers": [
                {"question_id": q["question_id"], "option_id": q["options"][0]["id"]}
                for q in follow["questions"]
            ],
        },
    )
    done = client.get(f"/learning-sessions/{session['id']}").json()
    assert done["completed_at"] and [s["done"] for s in done["steps"]][:6] == [True] * 6


def test_short_video_gets_a_single_quiz_and_generated_questions_are_labelled(client, providers):
    providers(llm=FakeLLM())
    syllabus = ready_student(client)
    physics = subject(syllabus, "Physics")
    new = client.post(
        "/topics", json={"chapter_id": physics["chapters"][0]["id"], "name": "Vectors"}
    ).json()
    resource = _attach(client, new, minutes=8)
    session = client.post(
        "/learning-sessions", json={"topic_id": new["id"], "resource_id": resource["id"]}
    ).json()
    assert [s["kind"] for s in session["stages"]] == ["quiz", "followup"]
    quiz = client.post(f"/learning-sessions/{session['id']}/stages/video-quiz/quiz").json()
    assert {q["source"] for q in quiz["questions"]} == {"generated"}
    assert len(quiz["questions"]) == 2  # the invalid generated question was dropped


# --- Study materials -----------------------------------------------------------------------


def test_upload_validation_and_rule_based_fallback(client, providers):
    providers()
    ready_student(client)
    bad = client.post(
        "/materials", files={"file": ("notes.exe", b"MZ...", "application/octet-stream")}
    )
    assert bad.status_code == 415
    fake_pdf = client.post(
        "/materials", files={"file": ("notes.pdf", b"not a pdf", "application/pdf")}
    )
    assert fake_pdf.status_code == 415

    text = (
        b"Velocity is the rate of change of displacement.\n\nv = u + at\n\nVelocity matters a lot."
    )
    m = client.post("/materials", files={"file": ("kinematics.txt", text, "text/plain")}).json()
    assert m["extraction_status"] == "ok" and m["extracted_chars"] > 0
    g = client.post(f"/materials/{m['id']}/generate", json={}).json()
    assert g["provenance"] == "extractive" and g["questions_saved"] == 0
    assert any("No AI is configured" in line for line in g["limitations"])
    assert client.get(f"/materials/{m['id']}/file").content == text


def test_ai_generation_is_labelled_attributed_and_saves_validated_questions(client, providers):
    providers(llm=FakeLLM())
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[3]
    m = client.post(
        "/materials",
        files={
            "file": (
                "eom.md",
                b"# Motion\n\nv = u + at describes uniform acceleration.",
                "text/markdown",
            )
        },
        data={"topic_id": topic["id"]},
    ).json()
    g = client.post(f"/materials/{m['id']}/generate", json={"question_count": 3}).json()
    assert g["provenance"] == "generated" and g["provider"] == "fake-llm"
    assert g["content"]["formulas"][0]["source_pages"] == [2]
    assert g["questions_saved"] == 2
    t = client.get(f"/topics/{topic['id']}").json()
    assert t["question_count"] == 5  # 3 seeded + 2 generated


def test_unreadable_file_is_kept_and_generation_explains(client, providers):
    providers()
    ready_student(client)
    m = client.post(
        "/materials", files={"file": ("scan.pdf", b"%PDF-1.4 garbage", "application/pdf")}
    ).json()
    assert m["extraction_status"] in {"failed", "empty"}
    res = client.post(f"/materials/{m['id']}/generate", json={})
    assert res.status_code == 422 and "still saved" in res.json()["error"]["message"]
    assert client.get(f"/materials/{m['id']}/file").status_code == 200


def test_materials_and_sessions_are_private(make_client, providers):
    providers()
    alice, bob = make_client(), make_client()
    syllabus = ready_student(alice, "alice@example.com")
    ready_student(bob, "bob@example.com")
    topic = topics_of(subject(syllabus, "Physics"))[0]
    m = alice.post(
        "/materials", files={"file": ("a.txt", b"Some private notes here.", "text/plain")}
    ).json()
    s = alice.post("/learning-sessions", json={"topic_id": topic["id"]}).json()
    for path in (
        f"/materials/{m['id']}",
        f"/materials/{m['id']}/file",
        f"/learning-sessions/{s['id']}",
    ):
        assert bob.get(path).status_code == 404
    assert bob.post(f"/materials/{m['id']}/generate", json={}).status_code == 404
    assert bob.get("/resources/search", params={"topic_id": topic["id"]}).status_code == 404
