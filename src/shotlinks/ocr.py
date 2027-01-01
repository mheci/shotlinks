from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageGrab

from shotlinks.models import OcrLine


class OcrError(RuntimeError):
    """Raised when an image cannot be loaded or processed by OCR."""


class LocalOcrEngine:
    """Local, offline OCR engine backed by RapidOCR (ONNX Runtime)."""

    def __init__(self) -> None:
        from rapidocr_onnxruntime import RapidOCR

        self._engine: Any = RapidOCR()

    def read_path(self, path: Path) -> list[OcrLine]:
        if not path.is_file():
            raise OcrError(f"Image file not found: {path}")
        try:
            with Image.open(path) as img:
                return self.read_image(img)
        except OSError as exc:
            raise OcrError(f"Failed to open image {path}: {exc}") from exc

    def read_clipboard(self) -> list[OcrLine]:
        clip = ImageGrab.grabclipboard()
        if isinstance(clip, Image.Image):
            return self.read_image(clip)
        if isinstance(clip, list) and clip:
            first = Path(str(clip[0]))
            if first.is_file():
                return self.read_path(first)
        raise OcrError("Clipboard does not contain an image or image file.")

    def read_image(self, image: Image.Image) -> list[OcrLine]:
        rgb = image.convert("RGB")
        arr = np.asarray(rgb)
        raw_result, _ = self._engine(arr)
        if not raw_result:
            return []

        lines: list[OcrLine] = []
        for entry in raw_result:
            points, text, score = entry
            cleaned = str(text).strip()
            if not cleaned:
                continue
            xs = [float(pt[0]) for pt in points]
            ys = [float(pt[1]) for pt in points]
            box = (min(xs), min(ys), max(xs), max(ys))
            lines.append(OcrLine(text=cleaned, box=box, confidence=float(score)))

        return sort_reading_order(lines)


def sort_reading_order(lines: list[OcrLine]) -> list[OcrLine]:
    """Sort OCR lines top-to-bottom, grouping horizontally aligned items on the same row."""
    if not lines:
        return []
    heights = sorted(line.height for line in lines)
    median_h = heights[len(heights) // 2]
    row_bucket = max(8.0, median_h * 0.6)
    return sorted(lines, key=lambda ln: (round(ln.y_center / row_bucket), ln.x_min))
