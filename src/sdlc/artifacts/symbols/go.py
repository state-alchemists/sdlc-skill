"""Go symbol extraction by line scanning."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from sdlc.artifacts.symbols.braces import find_block_end
from sdlc.artifacts.symbols.types import FunctionSymbol, ParsedFileSymbols

FUNC_RE = re.compile(r"^func\s+(?:\(\s*\w+\s+\*?(\w+)\s*\)\s+)?([A-Za-z_]\w*)\s*\([^)]*\)\s*([^{]*)\{")
SINGLE_IMPORT_RE = re.compile(r'^\s*import\s+(?:[A-Za-z_.]\w*\s+)?"([^"]+)"')
QUOTED_IMPORT_RE = re.compile(r'^\s*(?:[A-Za-z_.]\w*\s+)?"([^"]+)"')


def parse_symbols(source: str) -> ParsedFileSymbols:
    """Extract functions, methods, receiver-based visibility, and imports."""
    lines = source.splitlines()
    functions: List[FunctionSymbol] = []
    imports: List[str] = []
    in_import_block = False
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("import ("):
            in_import_block = True
            continue
        if in_import_block:
            in_import_block, quoted = _read_import_line(stripped, imports)
            continue
        match_import = SINGLE_IMPORT_RE.match(line)
        if match_import:
            imports.append(match_import.group(1))
            continue
        symbol = _build_function_symbol(FUNC_RE.match(stripped), lines, index)
        if symbol is not None:
            functions.append(symbol)
    return ParsedFileSymbols(language="go", functions=functions, imports=imports)


def _read_import_line(stripped: str, imports: List[str]) -> Tuple[bool, bool]:
    if stripped.startswith(")"):
        return False, False
    match = QUOTED_IMPORT_RE.match(stripped)
    if match:
        imports.append(match.group(1))
    return True, True


def _build_function_symbol(match: Optional[re.Match], lines: List[str], index: int) -> Optional[FunctionSymbol]:
    if match is None:
        return None
    receiver, name, returns = match.group(1) or "", match.group(2), match.group(3).strip()
    return FunctionSymbol(
        name=name,
        kind="method" if receiver else "function",
        owner=receiver,
        is_public=bool(name and name[0].isupper()),
        returns_bool=bool(re.search(r"\bbool\b", returns)),
        start_line=index + 1,
        end_line=find_block_end(lines, index),
    )
