# shotlinks

Offline CLI tool that extracts GitHub repositories, packages, profiles, and website links from screenshots using local OCR and layout-aware platform detection. Zero API keys, zero cloud calls, zero spend.

## What it detects

- **Repositories**: `owner/repo` slugs resolved to GitHub by default, or GitLab / Hugging Face when page context (or `--platform`) indicates it.
- **Package commands**: `npm i`, `npx`, `bun add`, `pnpm add`, `yarn add`, `pip install`, `uv add`, `uvx`, `cargo add`, `cargo install`, and `brew install`.
- **Scoped packages and communities**: `@scope/package` (npm) and `r/subreddit` (Reddit).
- **Social handles**: `@handle` profiles resolved when X/Twitter, YouTube, or GitHub context is detected.
- **Websites and URLs**: Explicit `http(s)://` URLs and bare domains (e.g., `skillleaderboard.com`, `docs.rs/tokio`).
- **Descriptions**: Attaches nearby subtitle/description lines below each detected project using OCR bounding-box geometry, while filtering out ranks, stats, dates, and common non-repo pairs (`ui/ux`, `ci/cd`, `12/2026`).

## Installation

Requires Python 3.12+ (3.12-3.14 supported by `onnxruntime`) and [uv](https://docs.astral.sh/uv/):

```bash
uv tool install --python 3.12 git+https://github.com/mheci/shotlinks.git
```

Or from a local clone:

```bash
git clone https://github.com/mheci/shotlinks.git
cd shotlinks
uv tool install --python 3.12 .
```

## Usage

```bash
# Scan one or more screenshots (or a directory of images)
shotlinks screenshot.png
shotlinks ./screenshots/

# Output as Markdown, JSON, or raw URLs
shotlinks --format md screenshot.png
shotlinks --format json screenshot.png
shotlinks --format urls screenshot.png

# Scan directly from your clipboard
shotlinks --clipboard

# Override inferred platform for owner/repo or @handle matches
shotlinks --platform huggingface screenshot.png

# Interactive link selector (enter 1, 1,3-5, all, or Enter to skip)
shotlinks --select screenshot.png
shotlinks -s --clipboard

# Open specific link(s) directly by 1-based index/range
shotlinks --pick 1 screenshot.png
shotlinks --pick 1,3-5 screenshot.png
shotlinks --pick all screenshot.png

# Open all extracted links in your default browser
shotlinks --open screenshot.png

# Inspect raw OCR lines and detected platforms
shotlinks --show-ocr screenshot.png
```

## Development

```bash
uv sync --dev
uv run ruff check
uv run ruff format --check
uv run ty check
uv run pytest
```

## License

MIT
