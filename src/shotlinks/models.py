from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class OcrLine:
    """A single OCR-detected text span with axis-aligned bounding box."""

    text: str
    box: tuple[float, float, float, float]  # (x_min, y_min, x_max, y_max)
    confidence: float

    @property
    def x_min(self) -> float:
        return self.box[0]

    @property
    def y_min(self) -> float:
        return self.box[1]

    @property
    def x_max(self) -> float:
        return self.box[2]

    @property
    def y_max(self) -> float:
        return self.box[3]

    @property
    def height(self) -> float:
        return max(1.0, self.y_max - self.y_min)

    @property
    def width(self) -> float:
        return max(1.0, self.x_max - self.x_min)

    @property
    def y_center(self) -> float:
        return (self.y_min + self.y_max) / 2.0


@dataclass(frozen=True, slots=True)
class ExtractedLink:
    """A project, repo, package, profile, or website link extracted from an image."""

    label: str
    url: str
    platform: str
    kind: str
    description: str | None = None
    source_text: str = ""
    confidence: float = 1.0


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    """Complete extraction output for a single image source."""

    source: str
    detected_platforms: list[str] = field(default_factory=list)
    links: list[ExtractedLink] = field(default_factory=list)
    raw_lines: list[OcrLine] = field(default_factory=list)
