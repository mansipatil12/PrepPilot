"""Make a handwriting-style photo of revision notes for the "Read my handwritten notes" demo.

    uv run python -m app.seed.handwritten_sample [out.jpg]

Renders notes for the sample syllabus topic "Newton's laws of motion" in OpenCV's script font on
lined paper, with a little per-word wobble, a slight tilt, uneven lighting and camera noise, so
every preprocessing stage has something to fix. The notes deliberately leave out "apparent
weight" so the demo shows a missing key term. The same renderer is used by the tests.
"""

import sys
from pathlib import Path

import cv2
import numpy as np

SAMPLE_PATH = Path(__file__).resolve().parent / "handwritten_notes_sample.jpg"

SAMPLE_LINES = [
    "Newtons laws of motion",
    "First law: inertia keeps a body at rest",
    "Second law: force equals mass times acceleration",
    "Third law: every action has an equal reaction",
    "Momentum is mass times velocity",
]

INK = (110, 50, 30)  # blue-ish ballpoint (BGR)
PAPER = (232, 240, 244)


def render_notes(
    lines: list[str] = SAMPLE_LINES,
    *,
    tilt_degrees: float = 4.0,
    seed: int = 7,
    width: int = 1400,
    line_gap: int = 110,
    noise: float = 10.0,
    shading: bool = True,
) -> np.ndarray:
    """A BGR image of `lines` written on lined paper, rotated by `tilt_degrees` (anticlockwise)."""
    rng = np.random.default_rng(seed)
    height = line_gap * (len(lines) + 1) + 40
    page = np.full((height, width, 3), PAPER, np.uint8)
    for y in range(line_gap + 20, height, line_gap):  # ruled lines, faint
        cv2.line(page, (0, y), (width, y), (215, 200, 185), 2)

    font, scale, thick = cv2.FONT_HERSHEY_SCRIPT_SIMPLEX, 1.6, 3
    for i, line in enumerate(lines):
        x = 60 + int(rng.integers(-10, 10))
        baseline = line_gap * (i + 1) + 10
        for word in line.split():
            y = baseline + int(rng.integers(-4, 5))  # words don't sit exactly on the line
            s = scale * float(rng.uniform(0.94, 1.06))
            cv2.putText(page, word, (x, y), font, s, INK, thick, cv2.LINE_AA)
            (w, _), _ = cv2.getTextSize(word, font, s, thick)
            x += w + int(rng.integers(22, 34))

    if shading:  # light falling off towards one corner, like a phone photo under a desk lamp
        gx = np.linspace(1.0, 0.72, width)[None, :]
        gy = np.linspace(1.0, 0.85, height)[:, None]
        page = (page * (gx * gy)[..., None]).astype(np.uint8)
    if tilt_degrees:
        m = cv2.getRotationMatrix2D((width / 2, height / 2), tilt_degrees, 1.0)
        page = cv2.warpAffine(page, m, (width, height), borderMode=cv2.BORDER_REPLICATE)
    if noise:
        page = np.clip(page + rng.normal(0, noise, page.shape), 0, 255).astype(np.uint8)
    return page


def encode(image: np.ndarray, ext: str = ".png") -> bytes:
    ok, buf = cv2.imencode(ext, image)
    if not ok:  # pragma: no cover
        raise RuntimeError("could not encode image")
    return buf.tobytes()


def main(argv: list[str]) -> None:
    out = Path(argv[1]) if len(argv) > 1 else SAMPLE_PATH
    cv2.imwrite(str(out), render_notes(), [cv2.IMWRITE_JPEG_QUALITY, 80])
    print(f"Wrote {out}")


if __name__ == "__main__":
    main(sys.argv)
