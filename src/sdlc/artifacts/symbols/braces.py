"""Brace matching shared by the brace-delimited language parsers."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import re
from typing import List

STRING_LITERAL_RE = re.compile(r"""(["'`])(?:\\.|(?!\1).)*\1""")


def find_block_end(lines: List[str], start_index: int) -> int:
    """Return the 1-based line where the brace block opening at `start_index` closes."""
    depth = 0
    saw_open = False
    for idx in range(start_index, len(lines)):
        for char in strip_inline_quotes(lines[idx]):
            if char == "{":
                depth += 1
                saw_open = True
            elif char == "}":
                depth -= 1
                if saw_open and depth <= 0:
                    return idx + 1
    return start_index + 1


def strip_inline_quotes(line: str) -> str:
    """Drop a trailing line comment and every string literal, so braces in text do not count."""
    no_comment = line.split("//", 1)[0]
    return STRING_LITERAL_RE.sub("", no_comment)


def merge_signature_line(lines: List[str], start_index: int, max_span: int = 6) -> str:
    """Join a multi-line function header until `{` or `;` appears (at most `max_span` lines)."""
    head = lines[start_index].strip()
    if "{" in head or ";" in head or "(" not in head:
        return head
    parts = [head]
    end = min(len(lines), start_index + max_span)
    for idx in range(start_index + 1, end):
        piece = lines[idx].strip()
        if not piece or piece.startswith("//"):
            continue
        parts.append(piece)
        if "{" in piece or ";" in piece:
            break
    return " ".join(parts)
