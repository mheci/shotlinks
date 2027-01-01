from __future__ import annotations

import re
from urllib.parse import urlparse

from shotlinks.models import ExtractedLink, ExtractionResult, OcrLine

_ALLOWED_TLDS = frozenset(
    {
        "ai",
        "app",
        "be",
        "build",
        "cloud",
        "co",
        "codes",
        "com",
        "dev",
        "edu",
        "gg",
        "gov",
        "io",
        "ly",
        "me",
        "net",
        "org",
        "page",
        "rs",
        "run",
        "sh",
        "site",
        "so",
        "tech",
        "to",
        "tools",
        "tv",
        "xyz",
    }
)

_NON_REPO_PAIRS = frozenset(
    {
        "and/or",
        "ci/cd",
        "client/server",
        "dark/light",
        "day/night",
        "dev/prod",
        "get/post",
        "http/https",
        "in/out",
        "input/output",
        "ios/android",
        "left/right",
        "light/dark",
        "mac/win",
        "macos/windows",
        "min/max",
        "on/off",
        "pass/fail",
        "pro/con",
        "pros/cons",
        "read/write",
        "req/res",
        "src/dst",
        "start/end",
        "tcp/udp",
        "true/false",
        "ui/ux",
        "up/down",
        "ux/ui",
        "w/o",
        "win/mac",
        "yes/no",
    }
)

_PLATFORM_KEYWORDS: dict[str, tuple[str, ...]] = {
    "github": (
        "github",
        "github.com",
        "star growth",
        "repos",
        "repository",
        "repositories",
        "pull request",
    ),
    "gitlab": ("gitlab", "gitlab.com", "merge request"),
    "huggingface": ("hugging face", "huggingface", "huggingface.co", "hf.co"),
    "npm": (
        "npmjs",
        "npmjs.com",
        "npm install",
        "npm i ",
        "npx ",
        "bun add",
        "pnpm add",
        "yarn add",
    ),
    "pypi": ("pypi", "pypi.org", "pip install", "uv add", "uvx "),
    "crates": ("crates.io", "cargo add", "cargo install"),
    "homebrew": ("homebrew", "brew install", "formulae.brew.sh"),
    "reddit": ("reddit", "reddit.com", "subreddit"),
    "x": ("x.com", "twitter", "twitter.com", "retweet", "repost"),
    "youtube": ("youtube", "youtube.com", "youtu.be", "subscribers"),
    "docker": ("docker hub", "hub.docker.com", "docker pull"),
    "linkedin": ("linkedin", "linkedin.com"),
    "producthunt": ("product hunt", "producthunt.com"),
}

_HOST_TO_PLATFORM: dict[str, str] = {
    "github.com": "github",
    "gitlab.com": "gitlab",
    "huggingface.co": "huggingface",
    "hf.co": "huggingface",
    "npmjs.com": "npm",
    "pypi.org": "pypi",
    "crates.io": "crates",
    "formulae.brew.sh": "homebrew",
    "reddit.com": "reddit",
    "x.com": "x",
    "twitter.com": "x",
    "youtube.com": "youtube",
    "youtu.be": "youtube",
    "hub.docker.com": "docker",
    "linkedin.com": "linkedin",
    "producthunt.com": "producthunt",
}

_EXPLICIT_URL_RE = re.compile(r"https?://[^\s<>()\"']+", re.IGNORECASE)
_BARE_DOMAIN_RE = re.compile(
    r"(?<![@\w/.-])(?:www\.)?(?P<host>(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?P<tld>[a-z]{2,10}))(?P<path>/[^\s<>()\"']*)?",
    re.IGNORECASE,
)
_REPO_SLUG_RE = re.compile(
    r"(?<![A-Za-z0-9_./:@-])(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)/(?P<repo>[A-Za-z0-9._-]{2,100})(?![A-Za-z0-9_./-])"
)
_SCOPED_NPM_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])(?P<pkg>@[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*)",
    re.IGNORECASE,
)
_SUBREDDIT_RE = re.compile(r"(?<![A-Za-z0-9_./-])r/(?P<sub>[A-Za-z0-9_]{2,32})\b")
_HANDLE_RE = re.compile(r"(?<![A-Za-z0-9_.-])@(?P<handle>[A-Za-z0-9_]{2,30})\b")

_PKG_CMD_PATTERNS: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (
        re.compile(
            r"\b(?:npm\s+(?:i|install)|npx|bun\s+add|bunx|pnpm\s+add|yarn\s+add)\s+(?:-[A-Za-z-]+\s+)*(?P<pkg>@?[a-z0-9][a-z0-9._/-]*)",
            re.IGNORECASE,
        ),
        "npm",
        "https://www.npmjs.com/package/{pkg}",
    ),
    (
        re.compile(
            r"\b(?:pip3?\s+install|uv\s+(?:add|tool\s+install)|uvx)\s+(?:-[A-Za-z-]+\s+)*(?P<pkg>[a-z0-9][a-z0-9._-]*)",
            re.IGNORECASE,
        ),
        "pypi",
        "https://pypi.org/project/{pkg}/",
    ),
    (
        re.compile(
            r"\bcargo\s+(?:add|install)\s+(?:-[A-Za-z-]+\s+)*(?P<pkg>[a-z0-9][a-z0-9_-]*)",
            re.IGNORECASE,
        ),
        "crates",
        "https://crates.io/crates/{pkg}",
    ),
    (
        re.compile(
            r"\bbrew\s+install\s+(?:--cask\s+)?(?P<pkg>[a-z0-9][a-z0-9@._/-]*)",
            re.IGNORECASE,
        ),
        "homebrew",
        "https://formulae.brew.sh/formula/{pkg}",
    ),
)

_STAT_OR_RANK_RE = re.compile(r"^[+#~]?\d[\d,.\s%kKmMbB★☆*]*$")


def detect_platforms(lines: list[OcrLine]) -> list[str]:
    """Detect platforms mentioned or implied across all OCR lines, ordered by signal strength."""
    full_text = " ".join(line.text.lower() for line in lines)
    scores: dict[str, int] = {}
    for platform, keywords in _PLATFORM_KEYWORDS.items():
        score = sum(full_text.count(kw) for kw in keywords)
        if score > 0:
            scores[platform] = score
    return [
        name for name, _ in sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    ]


def extract_links(
    lines: list[OcrLine],
    *,
    source: str,
    platform_override: str = "auto",
) -> ExtractionResult:
    """Extract links, repos, packages, and descriptions from OCR lines."""
    detected = detect_platforms(lines)
    default_repo_platform = _resolve_repo_platform(detected, platform_override)
    default_handle_platform = _resolve_handle_platform(detected, platform_override)

    line_links: list[tuple[int, ExtractedLink]] = []
    link_line_indices: set[int] = set()

    for idx, line in enumerate(lines):
        extracted = _extract_from_line(
            line,
            default_repo_platform=default_repo_platform,
            default_handle_platform=default_handle_platform,
        )
        if extracted:
            link_line_indices.add(idx)
            for item in extracted:
                line_links.append((idx, item))

    enriched: list[ExtractedLink] = []
    for idx, item in line_links:
        desc = item.description
        if desc is None and item.kind in {"repo", "package", "profile"}:
            desc = _find_nearby_description(lines, idx, link_line_indices)
        enriched.append(
            ExtractedLink(
                label=item.label,
                url=item.url,
                platform=item.platform,
                kind=item.kind,
                description=desc,
                source_text=item.source_text,
                confidence=item.confidence,
            )
        )

    deduped = _deduplicate_links(enriched)
    return ExtractionResult(
        source=source,
        detected_platforms=detected,
        links=deduped,
        raw_lines=lines,
    )


def _resolve_repo_platform(detected: list[str], override: str) -> str:
    if override in {"github", "gitlab", "huggingface"}:
        return override
    for candidate in detected:
        if candidate in {"github", "gitlab", "huggingface"}:
            return candidate
    return "github"


def _resolve_handle_platform(detected: list[str], override: str) -> str | None:
    if override in {"x", "youtube", "github"}:
        return override
    for candidate in detected:
        if candidate in {"x", "youtube"}:
            return candidate
    return None


def _extract_from_line(
    line: OcrLine,
    *,
    default_repo_platform: str,
    default_handle_platform: str | None,
) -> list[ExtractedLink]:
    text = line.text.strip()
    if not text:
        return []

    results: list[ExtractedLink] = []
    consumed_spans: list[tuple[int, int]] = []

    def _overlaps(start: int, end: int) -> bool:
        return any(not (end <= s or start >= e) for s, e in consumed_spans)

    # 1. Explicit http(s) URLs
    for match in _EXPLICIT_URL_RE.finditer(text):
        raw_url = _strip_trailing_punct(match.group(0))
        platform = _platform_from_url(raw_url)
        label = _label_from_url(raw_url)
        results.append(
            ExtractedLink(
                label=label,
                url=raw_url,
                platform=platform,
                kind=_kind_from_url(raw_url, platform),
                source_text=text,
                confidence=line.confidence,
            )
        )
        consumed_spans.append(match.span())

    # 2. Package manager commands
    for pattern, platform, url_template in _PKG_CMD_PATTERNS:
        for match in pattern.finditer(text):
            if _overlaps(*match.span()):
                continue
            pkg = _strip_trailing_punct(match.group("pkg"))
            results.append(
                ExtractedLink(
                    label=pkg,
                    url=url_template.format(pkg=pkg),
                    platform=platform,
                    kind="package",
                    source_text=text,
                    confidence=line.confidence,
                )
            )
            consumed_spans.append(match.span())

    # 3. Bare domains (e.g. skillleaderboard.com, github.com/a/b)
    for match in _BARE_DOMAIN_RE.finditer(text):
        if _overlaps(*match.span()):
            continue
        tld = match.group("tld").lower()
        if tld not in _ALLOWED_TLDS:
            continue
        raw = _strip_trailing_punct(match.group(0))
        url = f"https://{raw}"
        platform = _platform_from_url(url)
        results.append(
            ExtractedLink(
                label=_label_from_url(url),
                url=url,
                platform=platform,
                kind=_kind_from_url(url, platform),
                source_text=text,
                confidence=line.confidence,
            )
        )
        consumed_spans.append(match.span())

    # 4. Scoped npm packages (@scope/pkg)
    for match in _SCOPED_NPM_RE.finditer(text):
        if _overlaps(*match.span()):
            continue
        pkg = _strip_trailing_punct(match.group("pkg"))
        results.append(
            ExtractedLink(
                label=pkg,
                url=f"https://www.npmjs.com/package/{pkg}",
                platform="npm",
                kind="package",
                source_text=text,
                confidence=line.confidence,
            )
        )
        consumed_spans.append(match.span())

    # 5. Subreddits (r/name)
    for match in _SUBREDDIT_RE.finditer(text):
        if _overlaps(*match.span()):
            continue
        sub = match.group("sub")
        results.append(
            ExtractedLink(
                label=f"r/{sub}",
                url=f"https://www.reddit.com/r/{sub}",
                platform="reddit",
                kind="community",
                source_text=text,
                confidence=line.confidence,
            )
        )
        consumed_spans.append(match.span())

    # 6. owner/repo slugs (GitHub / GitLab / Hugging Face)
    for match in _REPO_SLUG_RE.finditer(text):
        if _overlaps(*match.span()):
            continue
        owner = match.group("owner")
        repo = _strip_trailing_punct(match.group("repo"))
        slug = f"{owner}/{repo}"
        if not _is_plausible_repo_slug(owner, repo):
            continue
        base = {
            "github": "https://github.com",
            "gitlab": "https://gitlab.com",
            "huggingface": "https://huggingface.co",
        }[default_repo_platform]
        results.append(
            ExtractedLink(
                label=slug,
                url=f"{base}/{slug}",
                platform=default_repo_platform,
                kind="repo",
                source_text=text,
                confidence=line.confidence,
            )
        )
        consumed_spans.append(match.span())

    # 7. Social @handles (only when platform context is known)
    if default_handle_platform is not None:
        for match in _HANDLE_RE.finditer(text):
            if _overlaps(*match.span()):
                continue
            handle = match.group("handle")
            url_map = {
                "x": f"https://x.com/{handle}",
                "youtube": f"https://www.youtube.com/@{handle}",
                "github": f"https://github.com/{handle}",
            }
            results.append(
                ExtractedLink(
                    label=f"@{handle}",
                    url=url_map[default_handle_platform],
                    platform=default_handle_platform,
                    kind="profile",
                    source_text=text,
                    confidence=line.confidence,
                )
            )
            consumed_spans.append(match.span())

    return results


def _is_plausible_repo_slug(owner: str, repo: str) -> bool:
    pair = f"{owner}/{repo}".lower()
    if pair in _NON_REPO_PAIRS:
        return False
    # Reject numeric dates/ratios like 12/2026 or 10/10
    if owner.isdigit() and repo.isdigit():
        return False
    # Reject obvious file extensions on the second segment
    if repo.lower().endswith(
        (
            ".png",
            ".jpg",
            ".jpeg",
            ".webp",
            ".gif",
            ".svg",
            ".pdf",
            ".json",
            ".yaml",
            ".yml",
        )
    ):
        return False
    # Require at least one letter in owner and repo
    return not (
        not any(ch.isalpha() for ch in owner) or not any(ch.isalpha() for ch in repo)
    )


def _find_nearby_description(
    lines: list[OcrLine],
    anchor_idx: int,
    link_line_indices: set[int],
) -> str | None:
    anchor = lines[anchor_idx]
    max_gap = max(24.0, anchor.height * 1.8)
    x_tolerance = max(36.0, anchor.height * 1.5)

    best_candidate: OcrLine | None = None
    best_gap = float("inf")

    for idx, candidate in enumerate(lines):
        if idx == anchor_idx or idx in link_line_indices:
            continue
        v_gap = candidate.y_min - anchor.y_max
        if v_gap < -anchor.height * 0.25 or v_gap > max_gap:
            continue
        if abs(candidate.x_min - anchor.x_min) > x_tolerance:
            continue
        if _is_noise_text(candidate.text):
            continue
        if v_gap < best_gap:
            best_gap = v_gap
            best_candidate = candidate

    return best_candidate.text if best_candidate is not None else None


def _is_noise_text(text: str) -> bool:
    stripped = text.strip()
    if len(stripped) < 4:
        return True
    if _STAT_OR_RANK_RE.match(stripped):
        return True
    # Single short badge word like "Design", "Security"
    return bool(" " not in stripped and len(stripped) < 16)


def _strip_trailing_punct(value: str) -> str:
    return value.rstrip(".,;:!?)]}\"'")


def _platform_from_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    host = host.removeprefix("www.")
    return _HOST_TO_PLATFORM.get(host, "web")


def _label_from_url(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    host = host.removeprefix("www.")
    path = parsed.path.rstrip("/")
    if host in {"github.com", "gitlab.com", "huggingface.co"} and path.count("/") >= 2:
        parts = [p for p in path.split("/") if p]
        return f"{parts[0]}/{parts[1]}"
    return f"{host}{path}" if path else host


def _kind_from_url(url: str, platform: str) -> str:
    if platform in {"github", "gitlab", "huggingface"}:
        parts = [p for p in urlparse(url).path.split("/") if p]
        if len(parts) >= 2:
            return "repo"
        if len(parts) == 1:
            return "profile"
    if platform in {"npm", "pypi", "crates", "homebrew"}:
        return "package"
    if platform == "reddit":
        return "community"
    return "website"


def _deduplicate_links(links: list[ExtractedLink]) -> list[ExtractedLink]:
    seen: dict[str, ExtractedLink] = {}
    order: list[str] = []
    for link in links:
        key = link.url.rstrip("/").lower()
        if key not in seen:
            seen[key] = link
            order.append(key)
        elif seen[key].description is None and link.description is not None:
            seen[key] = link
    return [seen[key] for key in order]
