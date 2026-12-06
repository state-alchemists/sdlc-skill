"""Optional Tree-sitter CST/AST symbol backend (`zrb-sdlc-skill[ast]`)."""

# SPEC: .sdlc/specs/ast-symbols/spec.md
# IMPLEMENTS: AST:REQ-002, AST:REQ-003, AST:NFR-001

from sdlc.artifacts.symbols.treesitter.extract import parse_treesitter_symbols
from sdlc.artifacts.symbols.treesitter.loader import (
    get_treesitter_language,
    is_treesitter_available,
    load_treesitter_parser,
)

__all__ = [
    "get_treesitter_language",
    "is_treesitter_available",
    "load_treesitter_parser",
    "parse_treesitter_symbols",
]
