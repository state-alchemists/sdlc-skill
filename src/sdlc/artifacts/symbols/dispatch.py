"""Route a file to the parser for its extension."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003, AST:REQ-002

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Optional

from sdlc.artifacts.symbols.go import parse_symbols as parse_go_symbols
from sdlc.artifacts.symbols.java_cs import parse_symbols as parse_java_cs_symbols
from sdlc.artifacts.symbols.javascript import parse_symbols as parse_javascript_symbols
from sdlc.artifacts.symbols.python import parse_symbols as parse_python_symbols
from sdlc.artifacts.symbols.rust import parse_symbols as parse_rust_symbols
from sdlc.artifacts.symbols.treesitter import parse_treesitter_symbols
from sdlc.artifacts.symbols.types import (
    GO_EXTS,
    JAVA_CS_EXTS,
    JAVASCRIPT_EXTS,
    RUST_EXTS,
    ParsedFileSymbols,
)


def parse_file_symbols(
    file_path: Path,
    parser_loader: Optional[Callable[[str], Optional[Any]]] = None,
    scope_nested: bool = True,
) -> ParsedFileSymbols:
    """Extract functions, methods, visibility, bool returns, and imports from a source file."""
    try:
        source = file_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ParsedFileSymbols(language="unknown", parser_backend="other")
    suffix = file_path.suffix.lower()
    if suffix == ".py":
        return parse_python_symbols(source, str(file_path), scope_nested=scope_nested)
    treesitter_result = parse_treesitter_symbols(
        file_path, source, parser_loader=parser_loader
    )
    if treesitter_result is not None:
        return treesitter_result
    if suffix in GO_EXTS:
        return parse_go_symbols(source)
    if suffix in JAVASCRIPT_EXTS:
        return parse_javascript_symbols(source)
    if suffix in RUST_EXTS:
        return parse_rust_symbols(source)
    if suffix in JAVA_CS_EXTS:
        return parse_java_cs_symbols(source)
    return ParsedFileSymbols(language="other", parser_backend="other")
