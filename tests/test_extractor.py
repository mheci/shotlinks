from __future__ import annotations

from shotlinks.extractor import detect_platforms, extract_links
from shotlinks.models import OcrLine


def _line(text: str, x: float, y: float, h: float = 24.0) -> OcrLine:
    return OcrLine(text=text, box=(x, y, x + len(text) * 10.0, y + h), confidence=0.98)


def test_github_leaderboard_extraction_and_descriptions() -> None:
    lines = [
        _line("Top 10 repos by GitHub star growth in December", 40, 20),
        _line("01", 20, 80),
        _line("erkamyaman/unslop-anything", 100, 80),
        _line("Design", 420, 80),
        _line("+685.7%", 600, 80),
        _line("Find and fix generic UI patterns", 100, 110),
        _line("02", 20, 160),
        _line("RinDig/icm-architect", 100, 160),
        _line("Organize agent workflows into folders", 100, 190),
        _line("skillleaderboard.com", 550, 900),
    ]

    result = extract_links(lines, source="board.jpg")

    assert result.detected_platforms[0] == "github"
    assert [(link.label, link.url, link.description) for link in result.links] == [
        (
            "erkamyaman/unslop-anything",
            "https://github.com/erkamyaman/unslop-anything",
            "Find and fix generic UI patterns",
        ),
        (
            "RinDig/icm-architect",
            "https://github.com/RinDig/icm-architect",
            "Organize agent workflows into folders",
        ),
        (
            "skillleaderboard.com",
            "https://skillleaderboard.com",
            None,
        ),
    ]


def test_platform_context_switches_repo_host_to_huggingface() -> None:
    lines = [
        _line("Trending models on Hugging Face", 20, 10),
        _line("meta-llama/Llama-3.3-70B-Instruct", 20, 60),
    ]
    result = extract_links(lines, source="hf.png")

    assert "huggingface" in result.detected_platforms
    assert (
        result.links[0].url
        == "https://huggingface.co/meta-llama/Llama-3.3-70B-Instruct"
    )
    assert result.links[0].platform == "huggingface"


def test_multi_platform_packages_subreddits_and_handles() -> None:
    lines = [
        _line("Check out x.com for updates from @karpathy", 20, 10),
        _line("uv add rapidocr-onnxruntime", 20, 50),
        _line("bun add @biomejs/biome", 20, 90),
        _line("cargo add serde", 20, 130),
        _line("Discuss on r/LocalLLaMA", 20, 170),
        _line("Not a repo: 12/2026 or ui/ux or yes/no or +685.7%", 20, 210),
    ]

    result = extract_links(lines, source="mixed.png")
    urls = [link.url for link in result.links]

    assert "https://x.com" in urls
    assert "https://x.com/karpathy" in urls
    assert "https://pypi.org/project/rapidocr-onnxruntime/" in urls
    assert "https://www.npmjs.com/package/@biomejs/biome" in urls
    assert "https://crates.io/crates/serde" in urls
    assert "https://www.reddit.com/r/LocalLLaMA" in urls
    assert not any("12/2026" in u or "ui/ux" in u or "yes/no" in u for u in urls)


def test_detect_platforms_empty() -> None:
    assert detect_platforms([]) == []
