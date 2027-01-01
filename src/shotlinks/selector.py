from __future__ import annotations

import re
import sys
from collections.abc import Callable

from shotlinks.models import ExtractedLink

_RANGE_RE = re.compile(r"^(\d+)-(\d+)$")


class SelectionError(ValueError):
    """Raised when a link selection expression is invalid or out of range."""


def parse_selection(spec: str, total: int) -> list[int]:
    """Parse a 1-based selection spec (e.g. '1', '1,3-5', 'all') into 0-based indices."""
    cleaned = spec.strip().lower()
    if not cleaned or cleaned in {"q", "quit", "none"}:
        return []
    if total <= 0:
        return []
    if cleaned in {"all", "a", "*"}:
        return list(range(total))

    selected: list[int] = []
    seen: set[int] = set()
    tokens = [tok for tok in re.split(r"[\s,]+", cleaned) if tok]

    for token in tokens:
        range_match = _RANGE_RE.match(token)
        if range_match:
            start = int(range_match.group(1))
            end = int(range_match.group(2))
            if start < 1 or end < 1 or start > total or end > total:
                raise SelectionError(f"Range '{token}' is out of bounds (1-{total}).")
            if start > end:
                raise SelectionError(f"Invalid descending range '{token}'.")
            for num in range(start, end + 1):
                idx = num - 1
                if idx not in seen:
                    seen.add(idx)
                    selected.append(idx)
            continue

        if token.isdigit():
            num = int(token)
            if num < 1 or num > total:
                raise SelectionError(f"Index '{num}' is out of bounds (1-{total}).")
            idx = num - 1
            if idx not in seen:
                seen.add(idx)
                selected.append(idx)
            continue

        raise SelectionError(
            f"Unrecognized selection token '{token}'. Use numbers, ranges (1-3), or 'all'."
        )

    return selected


def prompt_selection(
    links: list[ExtractedLink],
    *,
    input_fn: Callable[[str], str] = input,
) -> list[ExtractedLink]:
    """Interactively prompt the user to select individual, multiple, or all links."""
    if not links:
        return []

    total = len(links)
    prompt = f"Open links [1-{total}, e.g. 1, 1,3-5, all, Enter to skip]: "

    while True:
        try:
            raw = input_fn(prompt)
        except (EOFError, KeyboardInterrupt):
            print("", file=sys.stderr)
            return []

        try:
            indices = parse_selection(raw, total)
        except SelectionError as exc:
            print(f"invalid selection: {exc}", file=sys.stderr)
            continue

        return [links[i] for i in indices]
