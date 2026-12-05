"""Rust symbol extraction by line scanning."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import re
from typing import List

from sdlc.artifacts.symbols.braces import find_block_end
from sdlc.artifacts.symbols.types import FunctionSymbol, ParsedFileSymbols

FN_RE = re.compile(
    r"^(pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\([^)]*\)\s*(?:->\s*([^{]+))?\{"
)


def parse_symbols(source: str) -> ParsedFileSymbols:
    """Extract `fn` items with `pub` visibility and bool returns."""
    lines = source.splitlines()
    functions: List[FunctionSymbol] = []
    for index, line in enumerate(lines):
        match = FN_RE.match(line.strip())
        if not match:
            continue
        is_public, name, returns = bool(match.group(1)), match.group(2), match.group(3) or ""
        functions.append(
            FunctionSymbol(
                name=name,
                kind="function",
                owner="",
                is_public=is_public and not name.startswith("_"),
                returns_bool=bool(re.search(r"\bbool\b", returns)),
                start_line=index + 1,
                end_line=find_block_end(lines, index),
            )
        )
    return ParsedFileSymbols(language="rust", functions=functions)
