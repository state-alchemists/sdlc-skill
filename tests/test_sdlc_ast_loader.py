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
from typing import Any, List, Optional, Tuple
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.artifacts.symbols.dispatch import parse_file_symbols
from sdlc.artifacts.symbols.treesitter import parse_treesitter_symbols
from sdlc.artifacts.symbols.treesitter.loader import (
    get_grammar_candidates,
    get_treesitter_language,
    load_treesitter_parser,
)
from sdlc.artifacts.symbols.treesitter.nodes import is_bool_return_node
from sdlc.checks.finding import CheckReport
from sdlc.checks.opinions.complexity import check_complexity_limits
from sdlc.config.loader import load_engine_config
from test_sdlc_ast import _FakeNode, _FakeParser, _FakeTree, _make_span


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


def case_treesitter_extracts_bool_parameters_for_all_supported_languages():
    """Tree-sitter populates `bool_param_count` across JS/TS, Go, Rust, Java, C#, and Kotlin."""
    cases = [
        ("loader.js", *_build_js_bool_case(), 2, 1),
        ("loader.ts", *_build_ts_bool_case(), 4, 2),
        ("loader.go", *_build_go_bool_case(), 3, 2),
        ("loader.rs", *_build_rust_bool_case(), 2, 1),
        ("Loader.java", *_build_java_bool_case(), 3, 2),
        ("Loader.cs", *_build_csharp_bool_case(), 3, 2),
        ("Loader.kt", *_build_kotlin_bool_case(), 3, 2),
    ]
    for filename, source, tree, expected_params, expected_bools in cases:
        parsed = parse_treesitter_symbols(
            Path(filename), source, parser_loader=lambda _: _FakeParser(tree)
        )
        assert parsed is not None and len(parsed.functions) == 1, (filename, parsed)
        func = parsed.functions[0]
        assert func.param_count == expected_params, (filename, func)
        assert func.bool_param_count == expected_bools, (filename, func)

    ts_source, ts_tree = _build_ts_bool_case()
    ts_parsed = parse_treesitter_symbols(
        Path("loader.ts"), ts_source, parser_loader=lambda _: _FakeParser(ts_tree)
    )
    assert ts_parsed is not None
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / ".sdlc").mkdir()
        (root / ".sdlc" / "config.json").write_text(
            '{"opinions": {"complexity": {"enabled": true, "forbid_bool_parameters": true}}}\n',
            encoding="utf-8",
        )
        cfg, errors = load_engine_config(root)
        assert not errors, errors
        report = CheckReport()
        check_complexity_limits(cfg, ["loader.ts"], {"loader.ts": ts_parsed}, report)
        assert any(
            f.check == "complexity-bool-param" and "loadUser" in f.message
            for f in report.findings
        ), report.findings


def _build_js_bool_case() -> Tuple[str, _FakeTree]:
    source = "export function loadUser(id, forceRefresh = false) { return id; }\n"
    params = [
        _make_span(source, "id", "identifier"),
        _make_span(
            source,
            "forceRefresh = false",
            "assignment_pattern",
            fields={
                "left": _make_span(source, "forceRefresh", "identifier"),
                "right": _make_span(source, "false", "false"),
            },
        ),
    ]
    return source, _wrap_fn(
        source, "loadUser", "function_declaration", "formal_parameters", params
    )


def _build_ts_bool_case() -> Tuple[str, _FakeTree]:
    source = (
        "export function loadUser(boolName: string, forceRefresh: boolean, "
        "dryRun?: boolean | undefined, options: { enabled: boolean }) {}\n"
    )
    params = _typed_params(
        source,
        "pattern",
        [
            (
                "boolName: string",
                "required_parameter",
                "boolName",
                ": string",
                "type_annotation",
            ),
            (
                "forceRefresh: boolean",
                "required_parameter",
                "forceRefresh",
                ": boolean",
                "type_annotation",
            ),
            (
                "dryRun?: boolean | undefined",
                "optional_parameter",
                "dryRun",
                ": boolean | undefined",
                "type_annotation",
            ),
            (
                "options: { enabled: boolean }",
                "required_parameter",
                "options",
                ": { enabled: boolean }",
                "type_annotation",
            ),
        ],
    )
    return source, _wrap_fn(
        source, "loadUser", "function_declaration", "formal_parameters", params
    )


def _build_go_bool_case() -> Tuple[str, _FakeTree]:
    source = "func LoadUser(ctx Context, dryRun, force bool) {}\n"
    bool_type = _make_span(source, "bool", "type_identifier")
    params = _typed_params(
        source,
        "name",
        [("ctx Context", "parameter_declaration", "ctx", "Context", "type_identifier")],
    ) + [
        _make_span(
            source,
            "dryRun, force bool",
            "parameter_declaration",
            children=[
                _make_span(source, "dryRun", "identifier"),
                _make_span(source, "force", "identifier"),
                bool_type,
            ],
            fields={
                "name": _make_span(source, "dryRun", "identifier"),
                "type": bool_type,
            },
        )
    ]
    return source, _wrap_fn(
        source, "LoadUser", "function_declaration", "parameter_list", params
    )


def _build_rust_bool_case() -> Tuple[str, _FakeTree]:
    source = "pub fn load_user(&self, id: &str, force_refresh: bool) {}\n"
    params = [_make_span(source, "&self", "self_parameter")] + _typed_params(
        source,
        "pattern",
        [
            ("id: &str", "parameter", "id", "&str", "reference_type"),
            (
                "force_refresh: bool",
                "parameter",
                "force_refresh",
                "bool",
                "primitive_type",
            ),
        ],
    )
    return source, _wrap_fn(source, "load_user", "function_item", "parameters", params)


def _build_java_bool_case() -> Tuple[str, _FakeTree]:
    source = (
        "public void loadUser(String id, boolean forceRefresh, Boolean dryRun) {}\n"
    )
    params = _typed_params(
        source,
        "name",
        [
            ("String id", "formal_parameter", "id", "String", "type_identifier"),
            (
                "boolean forceRefresh",
                "formal_parameter",
                "forceRefresh",
                "boolean",
                "boolean_type",
            ),
            (
                "Boolean dryRun",
                "formal_parameter",
                "dryRun",
                "Boolean",
                "type_identifier",
            ),
        ],
    )
    return source, _wrap_fn(
        source, "loadUser", "method_declaration", "formal_parameters", params
    )


def _build_csharp_bool_case() -> Tuple[str, _FakeTree]:
    source = "public void LoadUser(string id, bool forceRefresh, bool? dryRun) {}\n"
    params = _typed_params(
        source,
        "name",
        [
            ("string id", "parameter", "id", "string", "predefined_type"),
            (
                "bool forceRefresh",
                "parameter",
                "forceRefresh",
                "bool",
                "predefined_type",
            ),
            ("bool? dryRun", "parameter", "dryRun", "bool?", "nullable_type"),
        ],
    )
    return source, _wrap_fn(
        source, "LoadUser", "method_declaration", "parameter_list", params
    )


def _build_kotlin_bool_case() -> Tuple[str, _FakeTree]:
    source = "fun loadUser(id: String, forceRefresh: Boolean, dryRun: Boolean?) {}\n"
    params = [
        _make_span(
            source,
            text,
            "parameter",
            children=[
                _make_span(source, pname, "simple_identifier"),
                _make_span(source, ptype, ptype_kind),
            ],
        )
        for text, pname, ptype, ptype_kind in (
            ("id: String", "id", "String", "user_type"),
            ("forceRefresh: Boolean", "forceRefresh", "Boolean", "user_type"),
            ("dryRun: Boolean?", "dryRun", "Boolean?", "nullable_type"),
        )
    ]
    param_list = _make_span(
        source,
        "(id: String, forceRefresh: Boolean, dryRun: Boolean?)",
        "function_value_parameters",
        children=params,
    )
    fn_node = _make_span(
        source,
        source.strip(),
        "function_declaration",
        children=[_make_span(source, "loadUser", "simple_identifier"), param_list],
    )
    return source, _FakeTree(
        _make_span(source, source, "source_file", children=[fn_node])
    )


def _typed_params(
    source: str, name_field: str, specs: List[Tuple[str, str, str, str, str]]
) -> List[_FakeNode]:
    return [
        _make_span(
            source,
            text,
            node_type,
            fields={
                name_field: _make_span(source, name, "identifier"),
                "type": _make_span(source, type_text, type_kind),
            },
        )
        for text, node_type, name, type_text, type_kind in specs
    ]


def _wrap_fn(
    source: str,
    name: str,
    fn_type: str,
    params_type: str,
    params: List[_FakeNode],
) -> _FakeTree:
    start = source.index("(")
    end = source.index(")") + 1
    params_node = _make_span(source, source[start:end], params_type, children=params)
    fn_node = _make_span(
        source,
        source.strip(),
        fn_type,
        fields={
            "name": _make_span(source, name, "identifier"),
            "parameters": params_node,
        },
    )
    return _FakeTree(_make_span(source, source, "program", children=[fn_node]))


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
