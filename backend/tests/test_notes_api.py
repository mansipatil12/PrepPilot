"""Ask my notes API: ownership, grounded answers with validated citations, the extractive
fallback with no AI, and the compare-without-notes mode. The LLM is faked; no network calls."""

from pathlib import Path

import pytest

from app.main import app
from app.providers.base import Provenance, ProviderError
from app.providers.llm import LLMCompletion, LLMProvider, MockLLMProvider
from app.providers.questions import SeededQuestionProvider
from app.providers.registry import Providers, ProviderStatus, get_providers
from app.providers.video_search import MockVideoSearchProvider
from app.services.notes_qa import NOT_COVERED, GroundedAnswer
from tests.helpers import onboard

SAMPLE = (
    Path(__file__).resolve().parent.parent / "app" / "seed" / "sample_notes_generative_ai.md"
).read_bytes()
QUESTION = "What does Ms. Iyer's TRACE checklist stand for?"


class FakeLLM(LLMProvider):
    name = "fake-llm"
    is_mock = False
    model = "fake-model"

    def __init__(self, cited=("S1", "S42"), fail=False, answer=None):
        self.cited, self.fail = list(cited), fail
        self.answer = answer or "T is Trace the source [S1] and E is Explain it back [S42]."
        self.prompts: list[str] = []

    def complete(self, prompt, *, system=None, max_tokens=2048):
        self.prompts.append(prompt)
        return LLMCompletion(
            text="TRACE stands for Test, Review, Analyse, Check, Evaluate.",
            provider=self.name,
            model=self.model,
            provenance=Provenance.GENERATED,
        )

    def complete_structured(self, prompt, output, *, system=None):
        self.prompts.append(prompt)
        if self.fail:
            raise ProviderError(self.name, "complete_structured", "timeout")
        assert output is GroundedAnswer
        return GroundedAnswer(
            answer=self.answer,
            cited_source_ids=self.cited,
            covered=True,
        )


@pytest.fixture
def use_llm():
    def use(llm):
        p = Providers(
            llm=llm,
            video_search=MockVideoSearchProvider(),
            questions=SeededQuestionProvider(),
            statuses=[ProviderStatus(kind="llm", requested="x", active="x", is_mock=llm.is_mock)],
        )
        app.dependency_overrides[get_providers] = lambda: p
        return llm

    yield use
    app.dependency_overrides.pop(get_providers, None)


def upload(client, name="genai.md", data=SAMPLE):
    res = client.post("/materials", files={"file": (name, data, "text/markdown")})
    assert res.status_code == 201, res.text
    return res.json()


def test_mock_fallback_quotes_passages_with_citations(client, use_llm):
    use_llm(MockLLMProvider())
    onboard(client)
    m = upload(client)
    upload(client, "other.txt", b"Kinematics: velocity is the rate of change of position.")
    res = client.post("/notes/ask", json={"question": QUESTION})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["mode"] == "extractive" and body["is_mock"] and not body["ai_generated"]
    assert body["materials_searched"] == 2
    top = body["retrieval"][0]
    assert top["id"] == "S1" and top["material_id"] == m["id"]
    assert "trace" in top["matched_terms"] and top["score"] > 0
    assert "Trace the source" in body["answer"]  # quoted verbatim
    assert body["answer"].startswith("[S1] ")
    assert body["citations"][0]["id"] == "S1" and body["citations"][0]["page"] is None
    assert body["citations"][0]["section"]
    assert any("Extractive answer" in label for label in body["labels"])
    assert all(r["material_id"] == m["id"] for r in body["retrieval"])  # kinematics never matches


def test_grounded_answer_drops_invalid_citations(client, use_llm):
    llm = use_llm(FakeLLM())
    onboard(client)
    upload(client)
    body = client.post("/notes/ask", json={"question": QUESTION}).json()
    assert body["mode"] == "grounded" and body["ai_generated"] and not body["is_mock"]
    assert body["provider"] == "fake-llm" and body["model"] == "fake-model"
    assert [c["id"] for c in body["citations"]] == ["S1"]
    assert body["dropped_citations"] == ["S42"]
    assert "[S42]" not in body["answer"] and "[S1]" in body["answer"]
    assert body["covered"] is True
    # The prompt contains only labelled retrieved chunks, not the whole file.
    (prompt,) = llm.prompts
    assert "[S1] (genai.md, section " in prompt
    assert prompt.count("[S") == len(body["retrieval"])
    assert "few-shot prompting" not in prompt  # unrelated last section wasn't retrieved


def test_grounded_answer_with_only_invalid_citations_is_not_covered(client, use_llm):
    use_llm(FakeLLM(cited=["S42"], answer="TRACE means Think Twice [S42]."))
    onboard(client)
    upload(client)
    body = client.post("/notes/ask", json={"question": QUESTION}).json()
    assert body["covered"] is False and body["citations"] == []
    assert any("no valid passage" in label for label in body["labels"])


def test_llm_failure_falls_back_to_extract(client, use_llm):
    use_llm(FakeLLM(fail=True))
    onboard(client)
    upload(client)
    body = client.post("/notes/ask", json={"question": QUESTION}).json()
    assert body["mode"] == "extractive" and not body["ai_generated"]
    assert any("timeout" in label for label in body["labels"])


def test_compare_without_notes(client, use_llm):
    llm = use_llm(FakeLLM())
    onboard(client)
    upload(client)
    body = client.post(
        "/notes/ask", json={"question": QUESTION, "compare_without_notes": True}
    ).json()
    w = body["without_notes"]
    assert w["available"] and w["provider"] == "fake-llm"
    assert "confidently wrong" in w["label"]
    assert "Test, Review" in w["answer"]
    assert llm.prompts[-1] == QUESTION  # no notes were sent


def test_compare_without_notes_in_mock_mode_is_explained(client, use_llm):
    use_llm(MockLLMProvider())
    onboard(client)
    upload(client)
    body = client.post(
        "/notes/ask", json={"question": QUESTION, "compare_without_notes": True}
    ).json()
    assert body["without_notes"]["available"] is False
    assert body["without_notes"]["is_mock"] is True
    assert body["mode"] == "extractive"


def test_not_covered_and_no_materials(client, use_llm):
    llm = use_llm(FakeLLM())
    onboard(client)
    body = client.post("/notes/ask", json={"question": QUESTION}).json()
    assert body["mode"] == "no_materials" and body["answer"] == NOT_COVERED
    upload(client)
    body = client.post("/notes/ask", json={"question": "Who won the football world cup?"}).json()
    assert body["mode"] == "not_found" and body["covered"] is False and body["retrieval"] == []
    assert llm.prompts == []  # nothing relevant, so the model isn't asked


def test_material_filter_and_ownership(make_client, use_llm):
    use_llm(MockLLMProvider())
    alice, bob = make_client(), make_client()
    onboard(alice, "alice@example.com")
    onboard(bob, "bob@example.com")
    a_notes = upload(alice)
    b_notes = upload(bob, "bob.md", b"Ms. Iyer's TRACE checklist: bob's private copy.")
    other = upload(alice, "other.md", b"Kinematics and TRACE of a projectile path.")

    # Bob never sees Alice's notes, by default or by naming them.
    body = bob.post("/notes/ask", json={"question": QUESTION}).json()
    assert {r["material_id"] for r in body["retrieval"]} == {b_notes["id"]}
    res = bob.post("/notes/ask", json={"question": QUESTION, "material_ids": [a_notes["id"]]})
    assert res.status_code == 404

    # Filtering restricts the search to the chosen materials.
    body = alice.post(
        "/notes/ask", json={"question": QUESTION, "material_ids": [other["id"]]}
    ).json()
    assert body["materials_searched"] == 1
    assert {r["material_id"] for r in body["retrieval"]} == {other["id"]}


def test_question_validation_and_auth(client, use_llm):
    use_llm(MockLLMProvider())
    assert client.post("/notes/ask", json={"question": QUESTION}).status_code == 401
    onboard(client)
    assert client.post("/notes/ask", json={"question": "  a "}).status_code == 422
    assert client.post("/notes/ask", json={"question": "x" * 501}).status_code == 422
