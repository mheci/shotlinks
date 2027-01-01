from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from shotlinks.extractor import extract_links
from shotlinks.models import ExtractedLink, ExtractionResult
from shotlinks.ocr import LocalOcrEngine, OcrError
from shotlinks.selector import SelectionError, parse_selection, prompt_selection

IMAGE_EXTENSIONS = frozenset(
    {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shotlinks",
        description="Extract GitHub repos, packages, and project links from screenshots locally.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="Image file(s) or directory(ies) to scan.",
    )
    parser.add_argument(
        "-c",
        "--clipboard",
        action="store_true",
        help="Read screenshot directly from the system clipboard.",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=("text", "md", "json", "urls"),
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "-p",
        "--platform",
        choices=("auto", "github", "gitlab", "huggingface", "x", "youtube"),
        default="auto",
        help="Override inferred default platform for owner/repo or @handle matches.",
    )
    parser.add_argument(
        "-s",
        "--select",
        action="store_true",
        help="Interactively choose individual, multiple, or all extracted links to open.",
    )
    parser.add_argument(
        "--pick",
        metavar="SPEC",
        help="Open specific links by 1-based index/range (e.g. '1', '1,3-5', 'all').",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        dest="open_urls",
        help="Open all extracted links in the default web browser.",
    )
    parser.add_argument(
        "--show-ocr",
        action="store_true",
        help="Print raw OCR lines to stderr for debugging.",
    )
    return parser


def resolve_image_paths(paths: Sequence[Path]) -> list[Path]:
    resolved: list[Path] = []
    for path in paths:
        if path.is_dir():
            resolved.extend(
                sorted(
                    p
                    for p in path.iterdir()
                    if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
                )
            )
        else:
            resolved.append(path)
    return resolved


def flatten_links(results: list[ExtractionResult]) -> list[ExtractedLink]:
    return [link for res in results for link in res.links]


def format_results(results: list[ExtractionResult], fmt: str) -> str:
    if fmt == "json":
        payload = [
            {
                "source": r.source,
                "detected_platforms": r.detected_platforms,
                "links": [asdict(link) for link in r.links],
            }
            for r in results
        ]
        return json.dumps(payload, indent=2)

    if fmt == "urls":
        urls = [link.url for r in results for link in r.links]
        return "\n".join(urls)

    blocks: list[str] = []
    multiple = len(results) > 1
    global_idx = 1
    for res in results:
        lines: list[str] = []
        if multiple:
            lines.append(f"## {res.source}" if fmt == "md" else f"=== {res.source} ===")
        if not res.links:
            lines.append("No links detected.")
        else:
            for link in res.links:
                if fmt == "md":
                    desc = f": {link.description}" if link.description else ""
                    lines.append(f"{global_idx}. [{link.label}]({link.url}){desc}")
                else:
                    desc = f" — {link.description}" if link.description else ""
                    lines.append(f"{global_idx:2d}. {link.label} ({link.url}){desc}")
                global_idx += 1
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def open_links(links: Sequence[ExtractedLink]) -> None:
    for link in links:
        webbrowser.open_new_tab(link.url)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.clipboard and not args.paths:
        parser.error("Provide at least one image path or pass --clipboard.")

    engine = LocalOcrEngine()
    results: list[ExtractionResult] = []

    try:
        if args.clipboard:
            ocr_lines = engine.read_clipboard()
            results.append(
                extract_links(
                    ocr_lines, source="clipboard", platform_override=args.platform
                )
            )
        for img_path in resolve_image_paths(args.paths):
            ocr_lines = engine.read_path(img_path)
            results.append(
                extract_links(
                    ocr_lines, source=str(img_path), platform_override=args.platform
                )
            )
    except OcrError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.show_ocr:
        for res in results:
            print(
                f"[ocr] {res.source} (platforms={res.detected_platforms})",
                file=sys.stderr,
            )
            for ln in res.raw_lines:
                print(f"  {ln.box} ({ln.confidence:.2f}): {ln.text}", file=sys.stderr)

    output = format_results(results, args.format)
    print(output)

    all_links = flatten_links(results)
    if not all_links:
        return 0

    if args.pick is not None:
        try:
            indices = parse_selection(args.pick, len(all_links))
        except SelectionError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        open_links([all_links[i] for i in indices])
    elif args.select:
        chosen = prompt_selection(all_links)
        open_links(chosen)
    elif args.open_urls:
        open_links(all_links)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
