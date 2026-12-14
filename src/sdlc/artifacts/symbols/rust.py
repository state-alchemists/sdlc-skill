"""Rust symbol extraction by line scanning."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import re
from typing import List

from sdlc.artifacts.symbols.braces import find_block_end, merge_signature_line
from sdlc.artifacts.symbols.complexity import compute_brace_complexity
from sdlc.artifacts.symbols.types import FunctionSymbol, NameSymbol, ParsedFileSymbols

IMPL_RE = re.compile(
    r"^impl(?:<[^>]*>)?\s+(?:[A-Za-z_][\w:<>]*\s+for\s+)?([A-Za-z_]\w*)"
)
FN_RE = re.compile(
    r"^(pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+([A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\(([^)]*)\)\s*(?:->\s*([^{]+))?\{"
)
TYPE_RE = re.compile(
    r"^(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait)\s+([A-Za-z_]\w*)"
)
USE_RE = re.compile(r"^(?:pub(?:\([^)]*\))?\s+)?use\s+([^;]+);")
LET_RE = re.compile(r"^\s*let\s+(?:mut\s+)?([A-Za-z_]\w*)")


def parse_symbols(source: str) -> ParsedFileSymbols:
    """Extract `fn` items, `impl` owners, `pub` visibility, complexity, and `use` imports."""
    lines = source.splitlines()
    functions: List[FunctionSymbol] = []
    names: List[NameSymbol] = []
    imports: List[str] = []
    current_owner = ""
    owner_end = 0
    for index, line in enumerate(lines):
        lineno = index + 1
        if current_owner and lineno > owner_end:
            current_owner = ""
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        match_use = USE_RE.match(stripped)
        if match_use:
            imports.append(match_use.group(1).strip())
            continue
        match_impl = IMPL_RE.match(stripped)
        if match_impl and "{" in stripped:
            current_owner = match_impl.group(1)
            owner_end = find_block_end(lines, index)
            continue
        match_type = TYPE_RE.match(stripped)
        if match_type:
            names.append(NameSymbol(match_type.group(1), "class", lineno))
        match_let = LET_RE.match(stripped)
        if match_let:
            names.append(NameSymbol(match_let.group(1), "variable", lineno))
        header = merge_signature_line(lines, index)
        match = FN_RE.match(header)
        if not match:
            continue
        symbol, params = _build_fn_symbol(match, current_owner, lines, index)
        functions.append(symbol)
        names.extend(NameSymbol(param, "parameter", lineno) for param in params)
    return ParsedFileSymbols(
        language="rust", functions=functions, names=names, imports=imports
    )


def _build_fn_symbol(
    match: re.Match, owner: str, lines: List[str], index: int
) -> tuple:
    pub_token = (match.group(1) or "").strip()
    is_public = pub_token == "pub"
    name = match.group(2)
    raw_params = match.group(3)
    returns = match.group(4) or ""
    end_line = find_block_end(lines, index)
    cyclomatic, cognitive, max_nesting = compute_brace_complexity(
        lines, index, end_line
    )
    params = _get_parameter_names(raw_params)
    bool_params = len(re.findall(r":\s*bool\b", raw_params))
    symbol = FunctionSymbol(
        name=name,
        kind="method" if owner else "function",
        owner=owner,
        is_public=is_public and not name.startswith("_"),
        returns_bool=bool(re.search(r"\bbool\b", returns)),
        start_line=index + 1,
        end_line=end_line,
        param_count=len(params),
        bool_param_count=bool_params,
        cyclomatic=cyclomatic,
        cognitive=cognitive,
        max_nesting=max_nesting,
    )
    return symbol, params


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
