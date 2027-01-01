# shotlinks

`shotlinks` is a local CLI tool that reads screenshots with RapidOCR and extracts project links. It runs offline and needs no API key.

## What it detects

- `owner/repo` slugs resolved to GitHub by default, or to GitLab or Hugging Face when the screenshot context or `--platform` specifies it.
- Package install commands for npm, Bun, pnpm, Yarn, pip, uv, Cargo, and Homebrew.
- Scoped npm packages like `@scope/package` and subreddits like `r/subreddit`.
- Social `@handle` profiles when X, YouTube, or GitHub context appears in the image.
- Explicit `http://` or `https://` URLs and bare domains such as `skillleaderboard.com` or `docs.rs/tokio`.
- Description lines directly below each detected item, matched by OCR bounding-box position. It ignores ranks, percentages, dates, and common non-repo pairs like `ui/ux` or `ci/cd`.

## Installation

Requires Python 3.12 to 3.14 and [uv](https://docs.astral.sh/uv/).

```bash
uv tool install --python 3.12 git+https://github.com/mheci/shotlinks.git
```

Or install from a local clone:

```bash
git clone https://github.com/mheci/shotlinks.git
cd shotlinks
uv tool install --python 3.12 .
```

## Usage

```bash
# Scan one or more screenshots, or a directory of images
shotlinks screenshot.png
shotlinks ./screenshots/

# Output as Markdown, JSON, or one URL per line
shotlinks --format md screenshot.png
shotlinks --format json screenshot.png
shotlinks --format urls screenshot.png

# Scan an image from the clipboard
shotlinks --clipboard

# Open an interactive selector after listing links (1, 1,3-5, all, or Enter to skip)
shotlinks --select screenshot.png
shotlinks -s --clipboard

# Open specific links by 1-based index or range
shotlinks --pick 1 screenshot.png
shotlinks --pick 1,3-5 screenshot.png
shotlinks --pick all screenshot.png

# Open all extracted links in the default browser
shotlinks --open screenshot.png

# Override the inferred platform for owner/repo or @handle matches
shotlinks --platform huggingface screenshot.png

# Print raw OCR lines and detected platforms to stderr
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
