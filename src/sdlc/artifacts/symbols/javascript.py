"""JavaScript and TypeScript symbol extraction by line scanning."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import re
from typing import List, Optional, Union

from sdlc.artifacts.symbols.braces import find_block_end
from sdlc.artifacts.symbols.types import FunctionSymbol, NameSymbol, ParsedFileSymbols

CLASS_RE = re.compile(
    r"^(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_]\w*)"
)
FUNCTION_RE = re.compile(
    r"^(export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$]\w*)\s*\([^)]*\)\s*(?::\s*([^{=]+))?\{"
)
ARROW_RE = re.compile(
    r"^(export\s+)?const\s+([A-Za-z_$]\w*)\s*=\s*(?:async\s+)?\([^)]*\)\s*(?::\s*([^=]+))?=>\s*\{"
)
METHOD_RE = re.compile(
    r"^(?:(public|protected|private)\s+)?(?:static\s+)?(?:async\s+)?(#?[A-Za-z_]\w*)\s*\([^)]*\)\s*(?::\s*([^{]+))?\{"
)
IMPORT_RE = re.compile(
    r"""(?:import\s+[^;]*?\s+from\s+|import\s+|require\s*\(\s*)['"]([^'"]+)['"]"""
)
VARIABLE_RE = re.compile(r"^(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$]\w*)")
NON_METHODS = frozenset(
    {"if", "for", "while", "switch", "catch", "constructor", "return"}
)


def parse_symbols(source: str) -> ParsedFileSymbols:
    """Extract top-level functions, class methods, visibility, and imports."""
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
        match_variable = VARIABLE_RE.match(stripped)
        if match_variable and not ARROW_RE.match(stripped):
            names.append(NameSymbol(match_variable.group(1), "variable", lineno))
        symbol = (
            _build_class_method(stripped, current_class, lines, index)
            if current_class
            else _build_module_function(stripped, lines, index)
        )
        if symbol is not None:
            functions.append(symbol)
            names.extend(
                NameSymbol(parameter, "parameter", lineno)
                for parameter in _get_parameter_names(stripped)
            )
    return ParsedFileSymbols(
        language="js_ts",
        functions=functions,
        names=names,
        imports=[match.group(1) for match in IMPORT_RE.finditer(source)],
    )


def _build_module_function(
    stripped: str, lines: List[str], index: int
) -> Optional[FunctionSymbol]:
    match = FUNCTION_RE.match(stripped) or ARROW_RE.match(stripped)
    if not match:
        return None
    exported, name, returns = bool(match.group(1)), match.group(2), match.group(3) or ""
    return FunctionSymbol(
        name=name,
        kind="function",
        owner="",
        is_public=exported and not name.startswith("_"),
        returns_bool=_is_bool_return(returns),
        start_line=index + 1,
        end_line=find_block_end(lines, index),
    )


def _build_class_method(
    stripped: str, owner: str, lines: List[str], index: int
) -> Optional[FunctionSymbol]:
    match = METHOD_RE.match(stripped)
    if not match or match.group(2) in NON_METHODS:
        return None
    visibility, name, returns = (
        match.group(1) or "",
        match.group(2),
        match.group(3) or "",
    )
    return FunctionSymbol(
        name=name.lstrip("#"),
        kind="method",
        owner=owner,
        is_public=visibility != "private" and not name.startswith(("_", "#")),
        returns_bool=_is_bool_return(returns),
        start_line=index + 1,
        end_line=find_block_end(lines, index),
    )


def _is_bool_return(returns: str) -> bool:
    return bool(re.search(r"\bboolean\b", returns))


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
