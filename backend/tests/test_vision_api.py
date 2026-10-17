"""Read my handwritten notes API: ownership, file checks, the ocr_unavailable path, key terms
from the topic / its materials / the student, opt-in storage, and OCR of scanned PDFs."""

import io

import pytest
from PIL import Image

from app.api.routes.vision import get_ocr_rate_limiter
from app.seed.handwritten_sample import SAMPLE_PATH, encode, render_notes
from app.vision import ocr
from tests.helpers import import_sample, onboard, subject, topics_of

needs_tesseract = pytest.mark.skipif(
    ocr.tesseract_version() is None, reason="Tesseract OCR is not installed"
)
SAMPLE = SAMPLE_PATH.read_bytes()


@pytest.fixture(autouse=True)
def _reset_limiter():
    yield
    get_ocr_rate_limiter().reset()


def newtons_topic(syllabus):
    return next(
        t for t in topics_of(subject(syllabus, "Physics")) if t["name"] == "Newton's laws of motion"
    )


def post(client, data=SAMPLE, name="notes.jpg", mime="image/jpeg", **form):
    return client.post("/vision/handwritten-notes", files={"image": (name, data, mime)}, data=form)


def test_requires_login(client):
    assert post(client).status_code == 401


def test_others_topics_are_404(make_client):
    alice, bob = make_client(), make_client()
    onboard(alice, "alice@example.com")
    topic = newtons_topic(import_sample(alice))
    onboard(bob, "bob@example.com")
    res = post(bob, topic_id=topic["id"])
    assert res.status_code == 404


def test_bad_file_type_is_checked_by_content(client):
    onboard(client)
    assert post(client, b"GIF89a fake", "notes.gif", "image/gif").status_code == 415
    # A non-image renamed to .png is still refused.
    res = post(client, b"%PDF-1.4 not an image", "notes.png", "image/png")
    assert res.status_code == 415 and res.json()["error"]["code"] == "unsupported_type"
    assert post(client, b"", "notes.png", "image/png").status_code == 422


def test_ocr_unavailable(client, monkeypatch):
    onboard(client)
    monkeypatch.setattr(ocr, "tesseract_version", lambda cmd="tesseract": None)
    res = post(client)
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "ocr_unavailable"


@needs_tesseract
def test_reads_notes_and_checks_topic_terms_without_storing(client):
    onboard(client)
    topic = newtons_topic(import_sample(client))
    res = post(client, topic_id=topic["id"])
    assert res.status_code == 200, res.text
    body = res.json()

    assert [s["key"] for s in body["stages"]] == [
        "original",
        "greyscale",
        "thresholded",
        "deskewed",
        "words",
    ]
    assert {s["cv_stage"] for s in body["stages"]} == {
        "acquisition",
        "preprocessing",
        "feature_extraction",
    }
    assert all(s["image_png_base64"] for s in body["stages"])
    assert "inertia" in body["text"].lower()
    assert body["skew_angle_degrees"] == pytest.approx(-4.0, abs=0.6)
    assert body["mean_confidence"] > 70
    assert body["words"] and all("low_confidence" in w for w in body["words"])

    assert body["topic"]["name"] == "Newton's laws of motion"
    assert body["terms_from"] == "topic"
    covered = {t["term"] for t in body["covered_terms"]}
    missing = {t["term"] for t in body["missing_terms"]}
    assert {"Newton's laws of motion", "Force", "mass", "acceleration"} <= covered
    assert "apparent weight" in missing  # the sample notes deliberately leave it out
    assert 0 < body["coverage"] < 1

    assert body["stored"] is False and body["material_id"] is None
    assert any(label.startswith("Privacy") for label in body["labels"])
    assert client.get("/materials").json() == []


@needs_tesseract
def test_typed_terms_and_opt_in_storage(client):
    onboard(client)
    topic = newtons_topic(import_sample(client))
    res = post(
        client,
        topic_id=topic["id"],
        key_terms="inertia, momentum\nfriction; Inertia",
        save_photo="true",
    )
    body = res.json()
    assert body["terms_from"] == "typed"
    assert {t["term"] for t in body["covered_terms"]} == {"inertia", "momentum"}
    assert [t["term"] for t in body["missing_terms"]] == ["friction"]
    assert all(t["source"] == "you" for t in body["covered_terms"])

    assert body["stored"] is True
    materials = client.get("/materials").json()
    assert [m["id"] for m in materials] == [body["material_id"]]
    m = materials[0]
    assert m["content_type"] == "image/jpeg" and m["topic_id"] == topic["id"]
    assert m["extraction_status"] == "ok"
    assert client.get(f"/materials/{m['id']}/file").content == SAMPLE


@needs_tesseract
def test_terms_from_topic_materials(client):
    onboard(client)
    topic = newtons_topic(import_sample(client))
    text = b"Inertia matters. Inertia resists change. Momentum is conserved. Momentum too."
    res = client.post(
        "/materials",
        files={"file": ("newton.txt", text, "text/plain")},
        data={"topic_id": topic["id"]},
    )
    assert res.status_code == 201
    body = post(client, topic_id=topic["id"]).json()
    by_term = {t["term"]: t for t in body["covered_terms"] + body["missing_terms"]}
    assert by_term["inertia"]["source"] == "frequent words · newton.txt"
    assert by_term["inertia"] in body["covered_terms"]

    # After a revision pack is made, its key terms are used instead.
    m = client.get("/materials").json()[0]
    assert client.post(f"/materials/{m['id']}/generate", json={}).status_code == 201
    body = post(client, topic_id=topic["id"]).json()
    sources = {t["source"] for t in body["covered_terms"] + body["missing_terms"]}
    assert "revision pack (rule-based) · newton.txt" in sources


@needs_tesseract
def test_no_terms_without_topic(client):
    onboard(client)
    body = post(client, data=encode(render_notes(tilt_degrees=0)), mime="image/png").json()
    assert body["terms_from"] == "none" and body["coverage"] is None
    assert body["covered_terms"] == [] and body["missing_terms"] == []


def test_rate_limited(client, monkeypatch):
    onboard(client)
    monkeypatch.setattr(ocr, "tesseract_version", lambda cmd="tesseract": None)
    for _ in range(10):
        assert post(client).status_code == 503
    assert post(client).status_code == 429


# --- OCR fallback for scanned PDFs in materials upload ----------------------------------------


def _image_only_pdf() -> bytes:
    rgb = render_notes(tilt_degrees=2.0)[:, :, ::-1]
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PDF")
    return buf.getvalue()


@needs_tesseract
def test_scanned_pdf_pages_are_read_by_ocr(client):
    onboard(client)
    res = client.post(
        "/materials", files={"file": ("scan.pdf", _image_only_pdf(), "application/pdf")}
    )
    m = res.json()
    assert m["extraction_status"] == "ok" and m["extracted_chars"] > 50
    assert "OCR" in m["extraction_error"]
    g = client.post(f"/materials/{m['id']}/generate", json={}).json()
    assert any("OCR" in line for line in g["limitations"])


def test_scanned_pdf_without_tesseract_is_kept_as_empty(client, monkeypatch):
    onboard(client)
    monkeypatch.setattr(ocr, "tesseract_version", lambda cmd="tesseract": None)
    m = client.post(
        "/materials", files={"file": ("scan.pdf", _image_only_pdf(), "application/pdf")}
    ).json()
    assert m["extraction_status"] == "empty"
    assert "scanned" in m["extraction_error"]
