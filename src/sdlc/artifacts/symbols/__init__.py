"""Multi-language symbol extraction: one parser per language, one dispatcher."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from sdlc.artifacts.symbols.dispatch import parse_file_symbols
from sdlc.artifacts.symbols.types import FunctionSymbol, NameSymbol, ParsedFileSymbols

__all__ = ["FunctionSymbol", "NameSymbol", "ParsedFileSymbols", "parse_file_symbols"]
