"""Java, C# and Kotlin symbol extraction by line scanning."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import re
from typing import List, Optional

from sdlc.artifacts.symbols.braces import find_block_end
from sdlc.artifacts.symbols.types import FunctionSymbol, ParsedFileSymbols

CLASS_RE = re.compile(r"\b(?:class|interface|record|enum)\s+([A-Za-z_]\w*)")
METHOD_RE = re.compile(
    r"^(public|protected|private)\s+(?:static\s+)?(?:final\s+)?(?:async\s+)?([\w<>[\]?]+)\s+([A-Za-z_]\w*)\s*\([^)]*\)\s*(?:throws\s+[^{]+)?\{"
)


def parse_symbols(source: str) -> ParsedFileSymbols:
    """Extract class methods with declared access modifiers and bool returns."""
    lines = source.splitlines()
    functions: List[FunctionSymbol] = []
    current_class = ""
    for index, line in enumerate(lines):
        stripped = line.strip()
        match_class = CLASS_RE.search(stripped)
        if match_class and "{" in stripped:
            current_class = match_class.group(1)
            continue
        symbol = _build_method_symbol(METHOD_RE.match(stripped), current_class, lines, index)
        if symbol is not None:
            functions.append(symbol)
    return ParsedFileSymbols(language="java_cs", functions=functions)


def _build_method_symbol(
    match: Optional[re.Match], owner: str, lines: List[str], index: int
) -> Optional[FunctionSymbol]:
    if match is None:
        return None
    visibility, returns, name = match.group(1), match.group(2), match.group(3)
    return FunctionSymbol(
        name=name,
        kind="method",
        owner=owner,
        is_public=visibility == "public",
        returns_bool=returns.lower() in ("boolean", "bool"),
        start_line=index + 1,
        end_line=find_block_end(lines, index),
    )
