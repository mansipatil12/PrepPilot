"""Reading a photo of handwritten notes: the computer-vision pipeline (syllabus Unit 3,
"Making Machines See").

A computer doesn't "see" a page the way we do. To it a photo is just a grid of numbers (pixels).
Turning those numbers into words takes four stages, and each one is a separate function below:

1. **Acquisition** (`acquire`): get the image into the program. We accept JPEG or PNG photos,
   check the file really *is* an image by looking at its first bytes (not just the name), refuse
   files that are too big, and decode it with OpenCV into a pixel array.

2. **Preprocessing** (`preprocess`): clean the image so the important part (the ink) stands out.
       greyscale  → colour isn't needed to read text, so 3 numbers per pixel become 1;
       resize     → scale to a standard width so letters are a predictable size;
       denoise    → smooth away camera grain without blurring the strokes;
       threshold  → make every pixel pure black or pure white ("binarise"). *Adaptive*
                    thresholding picks a different cut-off for each small region, so shadows
                    and uneven lighting across a phone photo don't wipe out the writing;
       deskew     → find how tilted the lines of writing are and rotate them level. We try
                    angles from -15° to +15° and keep the one where the ink lines up into the
                    sharpest horizontal rows (the biggest difference between "ink rows" and
                    "gap rows" in a row-by-row ink count, its "projection profile").

3. **Feature extraction and recognition** (`recognise`): Tesseract, an open-source OCR engine,
   finds blobs of ink, groups them into lines and words (their bounding boxes are the features)
   and uses a trained LSTM neural network to turn each word into letters. It also reports how
   confident it is (0-100) in every word, which we keep so the student can see which words the
   machine wasn't sure about.

4. **Analysis** (`match_terms`): compare what was read with the topic's key terms. OCR on
   handwriting makes small mistakes ("convolutlon"), so instead of exact matching we use fuzzy
   matching: Python's `difflib` gives a similarity ratio between 0 and 1, and a term counts as
   covered when some run of recognised words is at least `MATCH_THRESHOLD` similar to it.

Every intermediate image is returned as a small PNG so the student can see what the machine saw
at each stage (explainability).

Assumptions / limitations:
- Tesseract is trained mostly on printed text. Neat, separated handwriting works; joined-up or
  messy handwriting gives low confidence and missed words.
- One column of writing on plain or lined paper is assumed; diagrams are not interpreted.
- Deskewing corrects tilt up to ±15°, not perspective (a page photographed at a steep angle).
"""

import base64
import re
import shutil
import struct
from dataclasses import dataclass, field
from difflib import SequenceMatcher

import cv2
import numpy as np

from app.core.errors import AppError

# --- Acquisition ---------------------------------------------------------------------------

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"
MAX_PIXELS = 40_000_000  # ~40 MP: bigger than any phone photo, small enough to decode safely
MAX_SIDE = 12_000


def sniff_type(data: bytes) -> str | None:
    """The image type from the file's first bytes ("magic number"), or None."""
    if data.startswith(PNG_MAGIC):
        return "image/png"
    if data.startswith(JPEG_MAGIC):
        return "image/jpeg"
    return None


def _header_size(data: bytes, kind: str) -> tuple[int, int] | None:
    """(width, height) read from the header, before decoding the whole image.

    Checked first so a tiny file that claims to be gigapixels (a "decompression bomb") is
    refused without allocating memory for it.
    """
    if kind == "image/png":
        if len(data) >= 24 and data[12:16] == b"IHDR":
            return struct.unpack(">II", data[16:24])
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7 or marker == 0xFF:
            i += 1 if marker == 0xFF else 2
            continue
        (length,) = struct.unpack(">H", data[i + 2 : i + 4])
        # Start-of-frame markers carry the image size (C0-CF except C4, C8, CC).
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[i + 5 : i + 9])
            return width, height
        i += 2 + length
    return None


def acquire(data: bytes, max_bytes: int) -> tuple[np.ndarray, str]:
    """Stage 1: validate an uploaded photo and decode it into a BGR pixel array."""
    if not data:
        raise AppError(422, "empty_file", "That file is empty")
    if len(data) > max_bytes:
        raise AppError(413, "too_large", f"Photos can be up to {max_bytes // (1024 * 1024)} MB")
    kind = sniff_type(data)
    if kind is None:
        raise AppError(415, "unsupported_type", "Upload a JPEG or PNG photo of your notes")
    size = _header_size(data, kind)
    if size is None:
        raise AppError(415, "unsupported_type", "That image file is damaged or incomplete")
    width, height = size
    if width * height > MAX_PIXELS or max(width, height) > MAX_SIDE:
        raise AppError(413, "too_large", "That photo has too many pixels; take a smaller one")
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None or image.size == 0:
        raise AppError(415, "unsupported_type", "That image file is damaged or incomplete")
    return image, kind


# --- Preprocessing -------------------------------------------------------------------------

TARGET_WIDTH = 1600  # px; Tesseract works best when letters are ~20-40 px tall
MAX_SKEW_DEGREES = 15.0
SKEW_STEP_DEGREES = 0.5
THRESHOLD_BLOCK = 31  # neighbourhood size (px) used for each pixel's local cut-off
THRESHOLD_C = 15  # how much darker than its neighbourhood a pixel must be to count as ink


@dataclass
class Preprocessed:
    greyscale: np.ndarray  # resized + denoised
    thresholded: np.ndarray
    deskewed: np.ndarray
    skew_angle: float  # degrees the image was rotated to level it (+ = anticlockwise)


def _resize(gray: np.ndarray, width: int = TARGET_WIDTH) -> np.ndarray:
    h, w = gray.shape[:2]
    if w == width:
        return gray
    scale = width / w
    interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    return cv2.resize(gray, (width, max(1, round(h * scale))), interpolation=interp)


def _rotate(image: np.ndarray, angle: float, border: int = 255) -> np.ndarray:
    h, w = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(image, matrix, (w, h), flags=cv2.INTER_LINEAR, borderValue=border)


def estimate_skew(binary: np.ndarray) -> float:
    """The rotation (degrees) that best levels the text, by projection-profile search.

    For each candidate angle, rotate the ink mask and count ink per row. Level text gives rows
    that are either full of ink or empty, so the variance of the row counts peaks there.
    Searched on a half-size copy for speed, then refined in finer steps around the best angle.
    """
    ink = 255 - binary
    small = cv2.resize(ink, (ink.shape[1] // 2 or 1, ink.shape[0] // 2 or 1))
    if not small.any():
        return 0.0

    def sharpness(angle: float) -> float:
        rows = _rotate(small, angle, border=0).sum(axis=1, dtype=np.float64)
        return float(np.var(rows))

    coarse = np.arange(-MAX_SKEW_DEGREES, MAX_SKEW_DEGREES + 1e-9, SKEW_STEP_DEGREES)
    best = max(coarse, key=sharpness)
    fine = np.arange(best - SKEW_STEP_DEGREES, best + SKEW_STEP_DEGREES + 1e-9, 0.1)
    best = max(fine, key=sharpness)
    return round(float(best), 1) + 0.0  # + 0.0 turns -0.0 into 0.0


def preprocess(image: np.ndarray) -> Preprocessed:
    """Stage 2: greyscale → resize → denoise → adaptive threshold → deskew."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    gray = _resize(gray)
    gray = cv2.fastNlMeansDenoising(gray, None, h=10, templateWindowSize=7, searchWindowSize=21)
    binary = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        THRESHOLD_BLOCK,
        THRESHOLD_C,
    )
    # Remove isolated specks left by the threshold (paper texture, dust).
    binary = cv2.medianBlur(binary, 3)
    angle = estimate_skew(binary)
    deskewed = _rotate(binary, angle) if angle else binary.copy()
    return Preprocessed(greyscale=gray, thresholded=binary, deskewed=deskewed, skew_angle=angle)


# --- Feature extraction and recognition ----------------------------------------------------

LOW_CONFIDENCE = 60.0  # words below this are highlighted for the student to check
TESSERACT_CONFIG = "--oem 1 --psm 4"  # LSTM engine; one column of text of varying sizes


@dataclass
class Word:
    text: str
    confidence: float
    line: int
    box: tuple[int, int, int, int]  # x, y, w, h on the deskewed image


@dataclass
class Recognition:
    text: str
    words: list[Word]
    mean_confidence: float | None
    engine: str


def tesseract_version(cmd: str = "tesseract") -> str | None:
    """Tesseract's version, or None if the binary isn't installed."""
    import pytesseract

    if shutil.which(cmd) is None:
        return None
    pytesseract.pytesseract.tesseract_cmd = cmd
    try:
        return str(pytesseract.get_tesseract_version())
    except Exception:  # missing binary, broken install, missing language data
        return None


def ocr_unavailable() -> AppError:
    return AppError(
        503,
        "ocr_unavailable",
        "Text recognition isn't available on this server (Tesseract OCR is not installed).",
    )


def recognise(binary: np.ndarray, cmd: str = "tesseract") -> Recognition:
    """Stage 3: Tesseract finds word boxes and recognises their letters, with confidences."""
    import pytesseract

    version = tesseract_version(cmd)
    if version is None:
        raise ocr_unavailable()
    try:
        data = pytesseract.image_to_data(
            binary, lang="eng", config=TESSERACT_CONFIG, output_type=pytesseract.Output.DICT
        )
    except (pytesseract.TesseractNotFoundError, pytesseract.TesseractError) as exc:
        raise ocr_unavailable() from exc

    found: list[tuple[tuple[int, int, int], Word]] = []
    for i, raw in enumerate(data["text"]):
        text = (raw or "").strip()
        conf = float(data["conf"][i])
        if not text or conf < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        box = (data["left"][i], data["top"][i], data["width"][i], data["height"][i])
        found.append((key, Word(text=text, confidence=round(conf, 1), line=0, box=box)))

    # Tesseract may split a page into several blocks out of reading order; put its lines back in
    # top-to-bottom order by where they sit on the page.
    tops: dict[tuple[int, int, int], int] = {}
    for key, w in found:
        tops[key] = min(tops.get(key, w.box[1]), w.box[1])
    order = {key: n for n, key in enumerate(sorted(tops, key=lambda k: (tops[k], k)))}
    words = []
    for key, w in sorted(found, key=lambda kw: (order[kw[0]], kw[1].box[0])):
        w.line = order[key]
        words.append(w)
    lines: dict[int, list[str]] = {}
    for w in words:
        lines.setdefault(w.line, []).append(w.text)
    text = "\n".join(" ".join(ws) for _, ws in sorted(lines.items()))
    mean = round(sum(w.confidence for w in words) / len(words), 1) if words else None
    return Recognition(text=text, words=words, mean_confidence=mean, engine=f"tesseract {version}")


def draw_word_boxes(binary: np.ndarray, words: list[Word]) -> np.ndarray:
    """The deskewed page with a box round every word: green = confident, orange = unsure."""
    canvas = cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)
    for w in words:
        x, y, bw, bh = w.box
        colour = (60, 160, 40) if w.confidence >= LOW_CONFIDENCE else (0, 140, 255)
        cv2.rectangle(canvas, (x, y), (x + bw, y + bh), colour, 3)
    return canvas


# --- Analysis ------------------------------------------------------------------------------

MATCH_THRESHOLD = 0.8
_TOKEN = re.compile(r"[a-z0-9]+")


def word_tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


@dataclass
class TermMatch:
    term: str
    covered: bool
    score: float
    matched_text: str | None
    source: str = "you"


def match_term(term: str, tokens: list[str], threshold: float = MATCH_THRESHOLD) -> TermMatch:
    """Fuzzy-find `term` in the recognised words.

    Compares the term with every run of recognised words of about the same length (one word
    fewer or more, since OCR sometimes splits or joins words), ignoring spaces, and keeps the
    best similarity ratio. Very short terms (≤ 3 letters) must match exactly: one wrong letter
    in "AI" would otherwise still look 50% similar.
    """
    target_tokens = word_tokens(term)
    target = "".join(target_tokens)
    if not target:
        return TermMatch(term=term, covered=False, score=0.0, matched_text=None)
    n = len(target_tokens)
    best, best_text = 0.0, None
    for size in {max(1, n - 1), n, n + 1}:
        for i in range(len(tokens) - size + 1):
            window = tokens[i : i + size]
            candidate = "".join(window)
            if len(target) <= 3:
                ratio = 1.0 if candidate == target else 0.0
            else:
                ratio = SequenceMatcher(None, target, candidate, autojunk=False).ratio()
            if ratio > best:
                best, best_text = ratio, " ".join(window)
    covered = best >= threshold
    return TermMatch(
        term=term,
        covered=covered,
        score=round(best, 2),
        matched_text=best_text if covered else None,
    )


def match_terms(
    text: str, terms: list[tuple[str, str]], threshold: float = MATCH_THRESHOLD
) -> list[TermMatch]:
    """Stage 4: which of the (term, source) pairs appear in `text`, tolerating OCR errors."""
    tokens = word_tokens(text)
    out = []
    for term, source in terms:
        m = match_term(term, tokens, threshold)
        m.source = source
        out.append(m)
    return out


# --- Whole pipeline ------------------------------------------------------------------------

PREVIEW_WIDTH = 480


def to_png_base64(image: np.ndarray, width: int = PREVIEW_WIDTH) -> str:
    """A small PNG preview of an image, base64-encoded for JSON."""
    h, w = image.shape[:2]
    if w > width:
        size = (width, max(1, round(h * width / w)))
        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".png", image, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    if not ok:  # pragma: no cover - encoding a valid array doesn't fail
        return ""
    return base64.b64encode(buf.tobytes()).decode("ascii")


@dataclass
class PipelineResult:
    content_type: str
    original_size: tuple[int, int]
    pre: Preprocessed
    recognition: Recognition
    previews: dict[str, str] = field(default_factory=dict)


def run_pipeline(data: bytes, max_bytes: int, tesseract_cmd: str = "tesseract") -> PipelineResult:
    """Acquire → preprocess → recognise, keeping a preview of every stage."""
    if tesseract_version(tesseract_cmd) is None:  # fail fast, before any image work
        raise ocr_unavailable()
    image, kind = acquire(data, max_bytes)
    pre = preprocess(image)
    rec = recognise(pre.deskewed, tesseract_cmd)
    previews = {
        "original": to_png_base64(image),
        "greyscale": to_png_base64(pre.greyscale),
        "thresholded": to_png_base64(pre.thresholded),
        "deskewed": to_png_base64(pre.deskewed),
        "words": to_png_base64(draw_word_boxes(pre.deskewed, rec.words)),
    }
    return PipelineResult(
        content_type=kind,
        original_size=(image.shape[1], image.shape[0]),
        pre=pre,
        recognition=rec,
        previews=previews,
    )
