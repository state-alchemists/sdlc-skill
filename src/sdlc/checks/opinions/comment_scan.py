"""Python-token and block comment extractors shared by `checks/comments.py`."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

import io
import tokenize
from typing import Dict, List, Optional, Pattern, Tuple

from sdlc.traceability.files import is_inside_string_literal


def extract_python_comment_lines(lines: List[str]) -> Optional[Dict[int, str]]:
    """Tokenize Python so `#` inside triple-quoted strings is never read as a comment."""
    text = "\n".join(lines) + "\n"
    comments: Dict[int, str] = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                comments[tok.start[0]] = tok.string.lstrip("#").strip()
    except (tokenize.TokenError, IndentationError):
        return None
    return comments


def find_block_excuse_comments(
    lines: List[str], excuse_pattern: Pattern[str]
) -> List[Tuple[int, str]]:
    """Return `(line_number, phrase)` for excuse phrases in C-style `/* ... */` comments."""
    hits: List[Tuple[int, str]] = []
    text = "\n".join(lines)
    offset = 0
    while True:
        start = text.find("/*", offset)
        if start == -1:
            break
        line_start = text.rfind("\n", 0, start) + 1
        line_end = text.find("\n", start)
        line_text = text[line_start : len(text) if line_end == -1 else line_end]
        if is_inside_string_literal(line_text, start - line_start):
            offset = start + 2
            continue
        end = text.find("*/", start + 2)
        if end == -1:
            break
        excuse = excuse_pattern.search(text[start + 2 : end])
        if excuse:
            hits.append((text.count("\n", 0, start) + 1, excuse.group(0)))
        offset = end + 2
    return hits
