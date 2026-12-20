"""Find where a header goes in a component or PHP file, or say why it cannot."""

# SPEC: .sdlc/specs/sdlc-tag/spec.md
# IMPLEMENTS: TAG:REQ-002, TAG:REQ-007

from __future__ import annotations

from typing import List

NEXT_STEP = "tag the file that uses the component"


class TagHeaderError(ValueError):
    """A header that cannot be written safely; the message says why."""


def find_php_open(lines: List[str]) -> int:
    """Return the index of the `<?php` line a header goes after."""
    for index, line in enumerate(lines):
        if line.lstrip().startswith("<?php"):
            return index
    raise TagHeaderError("no <?php line to place the header after")


def find_script_open(lines: List[str], extension: str) -> int:
    """Return the line where the first `<script ...>` tag closes, with nothing after it.

    The tag may span lines and quote a `>` in an attribute. A header goes on the
    next line, so code after the `>` would leave it outside the block.
    """
    start = _find_script_start(lines, extension)
    quote = ""
    for index in range(start, len(lines)):
        for column, char in enumerate(lines[index]):
            if quote:
                quote = "" if char == quote else quote
            elif char in "\"'":
                quote = char
            elif char == ">" and lines[index][column + 1 :].strip():
                raise TagHeaderError(
                    "the <script> block holds code on its opening line, where a "
                    "header would fall outside it; move that code to its own line, "
                    "or " + NEXT_STEP
                )
            elif char == ">":
                return index
    raise TagHeaderError("the <script> tag is never closed; close it, or " + NEXT_STEP)


def _find_script_start(lines: List[str], extension: str) -> int:
    for index, line in enumerate(lines):
        if line.lstrip().startswith("<script"):
            return index
    add = "a --- fence" if extension == ".astro" else "a <script> block"
    raise TagHeaderError(
        "no script to put the header in; add %s, or %s" % (add, NEXT_STEP)
    )
