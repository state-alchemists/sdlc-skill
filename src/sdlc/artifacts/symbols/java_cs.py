"""Java, C# and Kotlin symbol extraction by line scanning."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from sdlc.artifacts.symbols.braces import find_block_end, merge_signature_line
from sdlc.artifacts.symbols.complexity import compute_brace_complexity
from sdlc.artifacts.symbols.types import FunctionSymbol, NameSymbol, ParsedFileSymbols

CLASS_RE = re.compile(r"\b(?:class|interface|record|enum|object)\s+([A-Za-z_]\w*)")
IMPORT_RE = re.compile(r"^(?:import|using)\s+(?:static\s+)?([A-Za-z_][\w.*]*)\s*;?")
JAVA_METHOD_RE = re.compile(
    r"^(public|protected|private)\s+(?:(?:static|final|async|override|abstract|synchronized|virtual)\s+)*([\w<>[\]?]+)\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?:throws\s+[^{]+)?\{"
)
KOTLIN_FUN_RE = re.compile(
    r"^(?:(public|protected|private|internal)\s+)?(?:(?:override|suspend|inline|open|final)\s+)*fun\s+(?:<[^>]*>\s+)?([A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?::\s*([^{=]+))?\{"
)
PROPERTY_RE = re.compile(
    r"^(?:(?:public|protected|private|internal)\s+)?(?:static\s+)?(?:final\s+)?(?:val|var)\s+([A-Za-z_]\w*)"
)


def parse_symbols(source: str) -> ParsedFileSymbols:
    """Extract Java, C#, and Kotlin methods, complexity, visibility, and imports."""
    lines = source.splitlines()
    functions: List[FunctionSymbol] = []
    names: List[NameSymbol] = []
    imports: List[str] = []
    current_class = ""
    class_end = 0
    for index, line in enumerate(lines):
        lineno = index + 1
        if current_class and lineno > class_end:
            current_class = ""
        stripped = line.strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("*"):
            continue
        match_imp = IMPORT_RE.match(stripped)
        if match_imp:
            imports.append(match_imp.group(1))
            continue
        match_class = CLASS_RE.search(stripped)
        if match_class and "{" in stripped:
            current_class = match_class.group(1)
            names.append(NameSymbol(current_class, "class", lineno))
            class_end = find_block_end(lines, index)
            continue
        match_property = PROPERTY_RE.match(stripped)
        if match_property:
            names.append(NameSymbol(match_property.group(1), "variable", lineno))
        header = merge_signature_line(lines, index)
        symbol, params = _parse_method_header(header, current_class, lines, index)
        if symbol is not None:
            functions.append(symbol)
            names.extend(NameSymbol(param, "parameter", lineno) for param in params)
    return ParsedFileSymbols(
        language="java_cs", functions=functions, names=names, imports=imports
    )


def _parse_method_header(
    header: str, owner: str, lines: List[str], index: int
) -> Tuple[Optional[FunctionSymbol], List[str]]:
    match_kt = KOTLIN_FUN_RE.match(header)
    if match_kt:
        vis = match_kt.group(1) or "public"
        name = match_kt.group(2)
        raw_params = match_kt.group(3)
        returns = (match_kt.group(4) or "").strip()
        return (
            _build_symbol(
                name,
                owner,
                vis == "public",
                returns,
                raw_params,
                lines,
                index,
            ),
            _get_parameter_names(raw_params),
        )
    match_java = JAVA_METHOD_RE.match(header)
    if not match_java:
        return None, []
    vis, returns, name, raw_params = (
        match_java.group(1),
        match_java.group(2),
        match_java.group(3),
        match_java.group(4),
    )
    return (
        _build_symbol(name, owner, vis == "public", returns, raw_params, lines, index),
        _get_parameter_names(raw_params),
    )


def _build_symbol(
    name: str,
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
    params = _get_parameter_names(raw_params)
    bool_params = len(re.findall(r"\b(?:boolean|bool|Boolean)\b", raw_params))
    return FunctionSymbol(
        name=name,
        kind="method" if owner else "function",
        owner=owner,
        is_public=is_public,
        returns_bool=returns.lower() in ("boolean", "bool"),
        start_line=index + 1,
        end_line=end_line,
        param_count=len(params),
        bool_param_count=bool_params,
        cyclomatic=cyclomatic,
        cognitive=cognitive,
        max_nesting=max_nesting,
    )


def _get_parameter_names(parameters: str) -> List[str]:
    """Java/C# write `Type name`; Kotlin writes `name: Type`."""
    names = []
    for raw in parameters.split(","):
        candidate = raw.strip()
        if not candidate:
            continue
        if ":" in candidate:
            candidate = candidate.split(":")[0].strip()
        else:
            candidate = candidate.split()[-1].strip()
        if candidate and candidate != "this" and re.match(r"^[A-Za-z_]\w*$", candidate):
            names.append(candidate)
    return names
