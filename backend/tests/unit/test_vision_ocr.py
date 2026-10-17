"""The computer-vision pipeline: acquisition checks, preprocessing (deskew), recognition of a
generated handwriting-style image, and fuzzy key-term matching."""

import base64

import cv2
import numpy as np
import pytest

from app.core.errors import AppError
from app.seed.handwritten_sample import SAMPLE_PATH, encode, render_notes
from app.vision import ocr

MB = 1024 * 1024
needs_tesseract = pytest.mark.skipif(
    ocr.tesseract_version() is None, reason="Tesseract OCR is not installed"
)


# --- Acquisition ---------------------------------------------------------------------------


def test_acquire_checks_content_not_extension():
    png = encode(np.full((40, 60, 3), 255, np.uint8))
    image, kind = ocr.acquire(png, MB)
    assert kind == "image/png" and image.shape == (40, 60, 3)
    jpeg = encode(np.full((40, 60, 3), 255, np.uint8), ".jpg")
    assert ocr.acquire(jpeg, MB)[1] == "image/jpeg"
    assert ocr._header_size(jpeg, "image/jpeg") == (60, 40)

    for bad in (b"GIF89a....", b"%PDF-1.4", b"MZ\x90\x00"):
        with pytest.raises(AppError) as exc:
            ocr.acquire(bad, MB)
        assert exc.value.status_code == 415
    with pytest.raises(AppError) as exc:
        ocr.acquire(png, 10)
    assert exc.value.status_code == 413
    with pytest.raises(AppError) as exc:
        ocr.acquire(png[:30], MB)  # truncated: header OK, body missing
    assert exc.value.status_code == 415


def test_acquire_refuses_decompression_bombs_from_the_header():
    png = bytearray(encode(np.full((10, 10, 3), 255, np.uint8)))
    png[16:24] = (50_000).to_bytes(4, "big") * 2  # claim 50,000 × 50,000 pixels
    with pytest.raises(AppError) as exc:
        ocr.acquire(bytes(png), MB)
    assert exc.value.status_code == 413


# --- Preprocessing -------------------------------------------------------------------------


@pytest.mark.parametrize("tilt", [0.0, 4.0, -7.0])
def test_deskew_levels_tilted_writing(tilt):
    pre = ocr.preprocess(render_notes(tilt_degrees=tilt))
    assert pre.greyscale.ndim == 2 and pre.greyscale.shape[1] == ocr.TARGET_WIDTH
    assert set(np.unique(pre.thresholded)) <= {0, 255}  # binarised
    # The correction undoes the tilt (cv2 angles are anticlockwise-positive).
    assert pre.skew_angle == pytest.approx(-tilt, abs=0.6)
    if tilt:
        assert not np.array_equal(pre.deskewed, pre.thresholded)
        # Re-measuring the deskewed page finds it (nearly) level.
        assert abs(ocr.estimate_skew(pre.deskewed)) < abs(pre.skew_angle)
        assert abs(ocr.estimate_skew(pre.deskewed)) <= 0.6


def test_blank_page_has_no_skew():
    assert ocr.estimate_skew(np.full((200, 300), 255, np.uint8)) == 0.0


# --- Recognition ---------------------------------------------------------------------------


@needs_tesseract
def test_pipeline_reads_generated_handwriting_and_keeps_confidences():
    result = ocr.run_pipeline(encode(render_notes(tilt_degrees=5.0)), 10 * MB)
    rec = result.recognition
    text = rec.text.lower()
    for word in ("newtons", "inertia", "force", "acceleration", "reaction", "momentum"):
        assert word in text
    assert result.pre.skew_angle == pytest.approx(-5.0, abs=0.6)
    assert rec.mean_confidence is not None and rec.mean_confidence > 70
    assert all(0 <= w.confidence <= 100 for w in rec.words)
    assert rec.text.splitlines()[0].lower().startswith("newtons")  # top-to-bottom order
    assert rec.engine.startswith("tesseract ")
    assert set(result.previews) == {"original", "greyscale", "thresholded", "deskewed", "words"}
    for preview in result.previews.values():
        png = base64.b64decode(preview)
        assert png.startswith(ocr.PNG_MAGIC)
        assert cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED).shape[1] <= 480


@needs_tesseract
def test_committed_sample_photo_is_readable():
    rec = ocr.run_pipeline(SAMPLE_PATH.read_bytes(), 10 * MB).recognition
    assert "inertia" in rec.text.lower()


def test_missing_tesseract_is_a_clear_error():
    with pytest.raises(AppError) as exc:
        ocr.run_pipeline(b"anything", MB, tesseract_cmd="/nonexistent/tesseract")
    assert exc.value.status_code == 503 and exc.value.code == "ocr_unavailable"


# --- Analysis ------------------------------------------------------------------------------


def test_term_matching_tolerates_ocr_errors():
    text = "Newtons laws of motlon\nforce equals mass times acce1eration\nconvolutlon kernel"
    terms = [
        "Newton's laws of motion",  # apostrophe dropped, i read as l
        "acceleration",  # l read as 1
        "convolution",
        "force",
        "apparent weight",
        "inertia",
    ]
    found = {m.term: m for m in ocr.match_terms(text, [(t, "you") for t in terms])}
    for term in ("Newton's laws of motion", "acceleration", "convolution", "force"):
        assert found[term].covered, term
        assert found[term].score >= ocr.MATCH_THRESHOLD
    assert found["Newton's laws of motion"].matched_text == "newtons laws of motlon"
    assert not found["apparent weight"].covered and found["apparent weight"].matched_text is None
    assert not found["inertia"].covered
    assert all(m.source == "you" for m in found.values())


def test_term_matching_handles_split_and_joined_words_and_short_terms():
    tokens = ocr.word_tokens("the action reaction pair; machinelearning; an Al model")
    assert ocr.match_term("action-reaction", tokens).covered
    assert ocr.match_term("machine learning", tokens).covered  # OCR joined the words
    assert not ocr.match_term("AI", tokens).covered  # "Al": short terms must match exactly
    assert ocr.match_term("an", tokens).covered
    assert not ocr.match_term("!!!", tokens).covered
    assert not ocr.match_term("force", []).covered
