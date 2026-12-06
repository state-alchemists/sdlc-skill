#!/usr/bin/env python3
"""Loader and dispatch tests for the optional Tree-sitter AST backend."""

# SPEC: .sdlc/specs/ast-symbols/spec.md
# COVERS: AST:REQ-002, AST:REQ-003, AST:UT-005, AST:UT-006, AST:UT-007

from __future__ import annotations

import importlib.machinery
import sys
import tempfile
import types
from pathlib import Path
from typing import Any, List, Optional
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.artifacts.symbols.dispatch import parse_file_symbols
from sdlc.artifacts.symbols.treesitter.loader import (
    get_grammar_candidates,
    get_treesitter_language,
    load_treesitter_parser,
)
from sdlc.artifacts.symbols.treesitter.nodes import is_bool_return_node
from test_sdlc_ast import _FakeNode, _make_span


def case_a_csharp_file_uses_the_language_pack_grammar_name():
    """`.cs` maps to `csharp`, and both provider spellings are tried before giving up."""
    assert get_treesitter_language(".cs") == ("java_cs", "csharp")
    assert get_grammar_candidates("csharp") == ("csharp", "c_sharp")
    assert get_grammar_candidates("go") == ("go",)


def case_a_provider_that_raises_is_treated_as_unavailable():
    """A provider raising for a grammar it lacks never escapes: the gate falls back."""

    class _ProviderError(Exception):
        """Stands in for tree_sitter_language_pack's `DownloadError`."""

    calls: List[str] = []

    def _raising_parser(name: str) -> Optional[Any]:
        calls.append(name)
        raise _ProviderError("Language %r is not in the download manifest" % name)

    fake_module = types.ModuleType("tree_sitter_language_pack")
    fake_module.__spec__ = importlib.machinery.ModuleSpec(
        "tree_sitter_language_pack", loader=None
    )
    fake_module.get_parser = _raising_parser
    with mock.patch.dict(sys.modules, {"tree_sitter_language_pack": fake_module}):
        assert load_treesitter_parser("csharp") is None
        assert calls == ["csharp", "c_sharp"], calls

        with tempfile.TemporaryDirectory() as tmp:
            cs_path = Path(tmp) / "Store.cs"
            cs_path.write_text("public class Store { }\n", encoding="utf-8")
            parsed = parse_file_symbols(cs_path, parser_loader=_raising_parser)
            assert parsed.parser_backend == "heuristic", parsed.parser_backend
            assert parsed.language == "java_cs", parsed.language


def case_a_bool_return_is_read_when_the_grammar_names_no_field():
    """C# and Kotlin expose no return-type field, so direct children are read instead."""
    source = "bool Add(string name) { return true; }"
    add_node = _FakeNode(
        "method_declaration",
        0,
        len(source),
        (0, 0),
        (0, len(source)),
        children=[
            _make_span(source, "bool", "predefined_type"),
            _make_span(source, "Add", "identifier"),
            _make_span(source, "string name", "parameter_list"),
            _make_span(source, "{ return true; }", "block"),
        ],
    )
    assert is_bool_return_node(add_node, source.encode("utf-8"))

    reset_source = "void Reset(boolean flag) { }"
    reset_node = _FakeNode(
        "method_declaration",
        0,
        len(reset_source),
        (0, 0),
        (0, len(reset_source)),
        children=[
            _make_span(reset_source, "void", "predefined_type"),
            _make_span(reset_source, "Reset", "identifier"),
            _make_span(reset_source, "boolean flag", "parameter_list"),
            _make_span(reset_source, "{ }", "block"),
        ],
    )
    assert not is_bool_return_node(reset_node, reset_source.encode("utf-8"))


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
