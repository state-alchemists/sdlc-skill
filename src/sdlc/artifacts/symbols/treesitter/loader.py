"""Lazy loader for optional Tree-sitter grammars (`zrb-sdlc-skill[ast]`)."""

# SPEC: .sdlc/specs/ast-symbols/spec.md
# IMPLEMENTS: AST:REQ-001, AST:REQ-002, AST:NFR-001

from __future__ import annotations

import importlib
import importlib.util
from typing import Any, Dict, Optional, Tuple

GRAMMAR_BY_EXTENSION: Dict[str, Tuple[str, str]] = {
    ".js": ("js_ts", "javascript"),
    ".jsx": ("js_ts", "javascript"),
    ".mjs": ("js_ts", "javascript"),
    ".cjs": ("js_ts", "javascript"),
    ".ts": ("js_ts", "typescript"),
    ".tsx": ("js_ts", "tsx"),
    ".go": ("go", "go"),
    ".rs": ("rust", "rust"),
    ".java": ("java_cs", "java"),
    ".cs": ("java_cs", "csharp"),
    ".kt": ("java_cs", "kotlin"),
    ".kts": ("java_cs", "kotlin"),
}
PROVIDER_MODULES: Tuple[str, ...] = (
    "tree_sitter_language_pack",
    "tree_sitter_languages",
)
# Providers disagree on grammar names (`csharp` in tree_sitter_language_pack,
# `c_sharp` in tree_sitter_languages); try each spelling before giving up.
GRAMMAR_ALIASES: Dict[str, Tuple[str, ...]] = {
    "csharp": ("csharp", "c_sharp"),
}


def get_treesitter_language(suffix: str) -> Optional[Tuple[str, str]]:
    """Return `(canonical_language, grammar_name)` for a file extension, or None."""
    return GRAMMAR_BY_EXTENSION.get(suffix.lower())


def get_grammar_candidates(grammar_name: str) -> Tuple[str, ...]:
    """Return the provider grammar names to try for `grammar_name`, preferred first."""
    return GRAMMAR_ALIASES.get(grammar_name, (grammar_name,))


def is_treesitter_available() -> bool:
    """Return True when an optional Tree-sitter grammar provider is installed."""
    return any(
        importlib.util.find_spec(module_name) is not None
        for module_name in PROVIDER_MODULES
    )


def load_treesitter_parser(grammar_name: str) -> Optional[Any]:
    """Load and return a Tree-sitter parser for `grammar_name`, or None if absent."""
    for module_name in PROVIDER_MODULES:
        if importlib.util.find_spec(module_name) is None:
            continue
        for candidate in get_grammar_candidates(grammar_name):
            parser = _load_from_provider(module_name, candidate)
            if parser is not None:
                return parser
    return None


def _load_from_provider(module_name: str, grammar_name: str) -> Optional[Any]:
    try:
        provider = importlib.import_module(module_name)
        factory = getattr(provider, "get_parser", None)
        if not callable(factory):
            return None
        return factory(grammar_name)
    except Exception:
        # A provider raises its own exception types for a grammar it does not carry
        # (`DownloadError` in tree_sitter_language_pack is not an ImportError), and
        # this backend is optional: any failure means "not available here".
        return None
