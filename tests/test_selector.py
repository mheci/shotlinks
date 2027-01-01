from __future__ import annotations

import pytest

from shotlinks.models import ExtractedLink
from shotlinks.selector import SelectionError, parse_selection, prompt_selection


def test_parse_selection_single_multiple_ranges_and_all() -> None:
    assert parse_selection("1", 5) == [0]
    assert parse_selection("1, 3, 5", 5) == [0, 2, 4]
    assert parse_selection("2-4", 5) == [1, 2, 3]
    assert parse_selection("1, 3-5, 3", 5) == [0, 2, 3, 4]
    assert parse_selection("all", 5) == [0, 1, 2, 3, 4]
    assert parse_selection("*", 3) == [0, 1, 2]
    assert parse_selection("a", 2) == [0, 1]
    assert parse_selection("", 5) == []
    assert parse_selection("q", 5) == []


def test_parse_selection_errors() -> None:
    with pytest.raises(SelectionError):
        parse_selection("0", 5)
    with pytest.raises(SelectionError):
        parse_selection("6", 5)
    with pytest.raises(SelectionError):
        parse_selection("4-2", 5)
    with pytest.raises(SelectionError):
        parse_selection("foo", 5)


def test_prompt_selection_retries_after_invalid_input() -> None:
    links = [
        ExtractedLink(
            label="a/b", url="https://github.com/a/b", platform="github", kind="repo"
        ),
        ExtractedLink(
            label="c/d", url="https://github.com/c/d", platform="github", kind="repo"
        ),
        ExtractedLink(
            label="e/f", url="https://github.com/e/f", platform="github", kind="repo"
        ),
    ]
    responses = iter(["99", "1,3"])
    chosen = prompt_selection(links, input_fn=lambda _: next(responses))
    assert [item.label for item in chosen] == ["a/b", "e/f"]
