"""JavaScript and TypeScript symbol extraction by line scanning."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import re
from typing import List, Optional

from sdlc.artifacts.symbols.braces import find_block_end, merge_signature_line
from sdlc.artifacts.symbols.complexity import compute_brace_complexity
from sdlc.artifacts.symbols.types import FunctionSymbol, NameSymbol, ParsedFileSymbols

CLASS_RE = re.compile(
    r"^(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_]\w*)"
)
FUNCTION_RE = re.compile(
    r"^(export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$]\w*)\s*\(([^)]*)\)\s*(?::\s*([^{=]+))?\{"
)
ARROW_RE = re.compile(
    r"^(export\s+)?const\s+([A-Za-z_$]\w*)\s*=\s*(?:async\s+)?(?:\(([^)]*)\)\s*(?::\s*([^=]+))?=>|function\s*\(([^)]*)\)\s*(?::\s*([^{]+))?)\s*\{"
)
METHOD_RE = re.compile(
    r"^(?:(public|protected|private)\s+)?(?:static\s+)?(?:async\s+)?(#?[A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?::\s*([^{]+))?\{"
)
IMPORT_RE = re.compile(
    r"""(?:import\s+[^;]*?\s+from\s+|import\s+|require\s*\(\s*)['"]([^'"]+)['"]"""
)
VARIABLE_RE = re.compile(r"^(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$]\w*)")
NON_METHODS = frozenset(
    {"if", "for", "while", "switch", "catch", "constructor", "return"}
)


def parse_symbols(source: str) -> ParsedFileSymbols:
    """Extract top-level functions, class methods, complexity, visibility, and imports."""
    lines = source.splitlines()
    functions: List[FunctionSymbol] = []
    names: List[NameSymbol] = []
    current_class = ""
    class_end = 0
    for index, line in enumerate(lines):
        lineno = index + 1
        if current_class and lineno > class_end:
            current_class = ""
        stripped = line.strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("*"):
            continue
        match_class = CLASS_RE.match(stripped)
        if match_class and "{" in stripped:
            current_class = match_class.group(1)
            names.append(NameSymbol(current_class, "class", lineno))
            class_end = find_block_end(lines, index)
            continue
        header = merge_signature_line(lines, index)
        match_variable = VARIABLE_RE.match(stripped)
        if match_variable and not ARROW_RE.match(header):
            names.append(NameSymbol(match_variable.group(1), "variable", lineno))
        symbol = (
            _build_class_method(header, current_class, lines, index)
            if current_class
            else _build_module_function(header, lines, index)
        )
        if symbol is not None:
            functions.append(symbol)
            names.extend(
                NameSymbol(parameter, "parameter", lineno)
                for parameter in _get_parameter_names(header)
            )
    return ParsedFileSymbols(
        language="js_ts",
        functions=functions,
        names=names,
        imports=[match.group(1) for match in IMPORT_RE.finditer(source)],
    )


def _build_module_function(
    header: str, lines: List[str], index: int
) -> Optional[FunctionSymbol]:
    match = FUNCTION_RE.match(header)
    if match:
        exported, name, raw_params, returns = (
            bool(match.group(1)),
            match.group(2),
            match.group(3) or "",
            match.group(4) or "",
        )
    else:
        match = ARROW_RE.match(header)
        if not match:
            return None
        exported = bool(match.group(1))
        name = match.group(2)
        raw_params = (
            match.group(3) if match.group(3) is not None else (match.group(5) or "")
        )
        returns = match.group(4) or match.group(6) or ""
    return _create_symbol(
        name,
        "function",
        "",
        exported and not name.startswith("_"),
        returns,
        raw_params,
        lines,
        index,
    )


def _build_class_method(
    header: str, owner: str, lines: List[str], index: int
) -> Optional[FunctionSymbol]:
    match = METHOD_RE.match(header)
    if not match or match.group(2) in NON_METHODS:
        return None
    visibility, name, raw_params, returns = (
        match.group(1) or "",
        match.group(2),
        match.group(3) or "",
        match.group(4) or "",
    )
    return _create_symbol(
        name.lstrip("#"),
        "method",
        owner,
        visibility != "private" and not name.startswith(("_", "#")),
        returns,
        raw_params,
        lines,
        index,
    )


def _create_symbol(
    name: str,
    kind: str,
    owner: str,
    is_public: bool,
    returns: str,
    raw_params: str,
    lines: List[str],
    index: int,
) -> FunctionSymbol:
    end_line = find_block_end(lines, index)
    cyclomatic, cognitive, max_nesting = compute_brace_complexity(
        lines, index, end_line
    )
    params = _get_parameter_names("(%s)" % raw_params)
    bool_params = len(re.findall(r":\s*boolean\b", raw_params))
    return FunctionSymbol(
        name=name,
        kind=kind,
        owner=owner,
        is_public=is_public,
        returns_bool=bool(re.search(r"\bboolean\b", returns)),
        start_line=index + 1,
        end_line=end_line,
        param_count=len(params),
        bool_param_count=bool_params,
        cyclomatic=cyclomatic,
        cognitive=cognitive,
        max_nesting=max_nesting,
    )


def _get_parameter_names(line: str) -> List[str]:
    """Best-effort parameter names from the first parenthesised list on a line."""
    match = re.search(r"\(([^)]*)\)", line)
    if not match:
        return []
    names = []
    for raw in match.group(1).split(","):
        candidate = raw.strip().split("=")[0].split(":")[0].strip().lstrip(".")
        if re.match(r"^[A-Za-z_$]\w*$", candidate):
            names.append(candidate)
    return names
