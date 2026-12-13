"""Rust symbol extraction by line scanning."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import re
from typing import List

from sdlc.artifacts.symbols.braces import find_block_end
from sdlc.artifacts.symbols.types import FunctionSymbol, NameSymbol, ParsedFileSymbols

FN_RE = re.compile(
    r"^(pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\(([^)]*)\)\s*(?:->\s*([^{]+))?\{"
)
TYPE_RE = re.compile(
    r"^(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait)\s+([A-Za-z_]\w*)"
)
LET_RE = re.compile(r"^\s*let\s+(?:mut\s+)?([A-Za-z_]\w*)")


def parse_symbols(source: str) -> ParsedFileSymbols:
    """Extract `fn` items with `pub` visibility and bool returns."""
    lines = source.splitlines()
    functions: List[FunctionSymbol] = []
    names: List[NameSymbol] = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        match_type = TYPE_RE.match(stripped)
        if match_type:
            names.append(NameSymbol(match_type.group(1), "class", index + 1))
        match_let = LET_RE.match(stripped)
        if match_let:
            names.append(NameSymbol(match_let.group(1), "variable", index + 1))
        match = FN_RE.match(stripped)
        if not match:
            continue
        is_public, name, returns = (
            bool(match.group(1)),
            match.group(2),
            match.group(4) or "",
        )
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
        names.extend(
            NameSymbol(parameter, "parameter", index + 1)
            for parameter in _get_parameter_names(match.group(3))
        )
    return ParsedFileSymbols(language="rust", functions=functions, names=names)


def _get_parameter_names(parameters: str) -> List[str]:
    """Rust parameters are `name: Type`; take the name before the colon."""
    names = []
    for raw in parameters.split(","):
        candidate = (
            raw.strip().split(":")[0].strip().lstrip("&").replace("mut ", "").strip()
        )
        if (
            candidate
            and candidate not in ("self",)
            and re.match(r"^[A-Za-z_]\w*$", candidate)
        ):
            names.append(candidate)
    return names
