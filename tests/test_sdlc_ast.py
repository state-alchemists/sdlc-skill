#!/usr/bin/env python3
"""Unit tests for the optional Tree-sitter AST backend (`zrb-sdlc-skill[ast]`)."""

# SPEC: .sdlc/specs/ast-symbols/spec.md
# COVERS: AST:REQ-001, AST:REQ-002, AST:REQ-003, AST:REQ-004, AST:NFR-001, AST:UT-001, AST:UT-002, AST:UT-003, AST:UT-004

from __future__ import annotations

import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.artifacts.symbols.dispatch import parse_file_symbols
from sdlc.artifacts.symbols.treesitter import parse_treesitter_symbols
from sdlc.checks.runner import run_checks
from test_sdlc_checks import _seed_minimal_project


@dataclass
class _FakeNode:
    type: str
    start_byte: int
    end_byte: int
    start_point: Tuple[int, int]
    end_point: Tuple[int, int]
    children: List["_FakeNode"] = field(default_factory=list)
    fields: Dict[str, "_FakeNode"] = field(default_factory=dict)

    def child_by_field_name(self, name: str) -> Optional["_FakeNode"]:
        return self.fields.get(name)


@dataclass
class _FakeTree:
    root_node: _FakeNode


class _FakeParser:
    def __init__(self, tree: _FakeTree) -> None:
        self._tree = tree

    def parse(self, source_bytes: bytes) -> _FakeTree:
        return self._tree


def case_pyproject_declares_optional_ast_extra_without_core_deps():
    """Core `dependencies` stays empty while optional `ast` extra declares Tree-sitter."""
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "dependencies = []" in pyproject, pyproject
    assert "[project.optional-dependencies]" in pyproject, pyproject
    assert (
        "tree-sitter" in pyproject and "tree-sitter-language-pack" in pyproject
    ), pyproject


def case_dispatch_prefers_treesitter_and_falls_back_when_absent():
    """Dispatcher uses Tree-sitter when available and falls back to heuristics when absent."""
    with tempfile.TemporaryDirectory() as tmp:
        ts_path = Path(tmp) / "billing.ts"
        source = (
            "export function isInvoiceValid(\n"
            "  invoiceId: string,\n"
            "): boolean {\n"
            "  return checkState(invoiceId);\n"
            "}\n"
        )
        ts_path.write_text(source, encoding="utf-8")

        fallback = parse_file_symbols(ts_path, parser_loader=lambda _: None)
        assert fallback.language == "js_ts"
        assert fallback.parser_backend == "heuristic"
        assert len(fallback.functions) == 1
        assert fallback.functions[0].calls == ()

        tree = _build_ts_tree(source)
        ast_parsed = parse_file_symbols(
            ts_path,
            parser_loader=lambda grammar: (
                _FakeParser(tree) if grammar == "typescript" else None
            ),
        )
        assert ast_parsed.language == "js_ts"
        assert ast_parsed.parser_backend == "treesitter"
        assert len(ast_parsed.functions) == 1
        func = ast_parsed.functions[0]
        assert (func.name, func.is_public, func.returns_bool) == (
            "isInvoiceValid",
            True,
            True,
        )
        assert (func.start_line, func.end_line) == (1, 5)
        assert func.calls == ("checkState",)


def case_treesitter_extractor_handles_multiline_ts_go_rust_and_java_nodes():
    """Extractor captures functions, owners, visibility, bool returns, names, and imports."""
    go_source = (
        'import "fmt"\n'
        "func (s *Store) IsReady(\n"
        "  ctx Context,\n"
        ") bool {\n"
        "  return true\n"
        "}\n"
    )
    go_tree = _build_go_tree(go_source)
    go_parsed = parse_treesitter_symbols(
        Path("store.go"), go_source, parser_loader=lambda _: _FakeParser(go_tree)
    )
    assert go_parsed is not None
    assert go_parsed.imports == ["fmt"]
    assert len(go_parsed.functions) == 1
    method = go_parsed.functions[0]
    assert (method.owner, method.name, method.is_public, method.returns_bool) == (
        "Store",
        "IsReady",
        True,
        True,
    )
    assert any(
        item.name == "ctx" and item.kind == "parameter" for item in go_parsed.names
    )

    rust_source = "use crate::auth;\npub fn is_valid(token: &str) -> bool { true }\n"
    rust_tree = _build_rust_tree(rust_source)
    rust_parsed = parse_treesitter_symbols(
        Path("auth.rs"), rust_source, parser_loader=lambda _: _FakeParser(rust_tree)
    )
    assert rust_parsed is not None
    assert rust_parsed.imports == ["crate::auth"]
    assert rust_parsed.functions[0].is_public is True
    assert rust_parsed.functions[0].returns_bool is True

    java_source = "class OrderService {\n  public boolean isPaid(String orderId) { return true; }\n}\n"
    java_tree = _build_java_tree(java_source)
    java_parsed = parse_treesitter_symbols(
        Path("OrderService.java"),
        java_source,
        parser_loader=lambda _: _FakeParser(java_tree),
    )
    assert java_parsed is not None
    assert java_parsed.functions[0].owner == "OrderService"
    assert java_parsed.functions[0].is_public is True
    assert java_parsed.functions[0].returns_bool is True
    assert any(
        item.name == "OrderService" and item.kind == "class"
        for item in java_parsed.names
    )


def case_check_emits_ast_backend_info_only_when_heuristics_run():
    """Whole-project check emits one `ast-backend` INFO for non-Python heuristic runs only."""
    with tempfile.TemporaryDirectory() as tmp:
        py_root = Path(tmp) / "py_only"
        _seed_minimal_project(
            py_root, shape_config={"enabled": True, "max_function_lines": 50}
        )
        py_report = run_checks(py_root, with_map_checkers=False)
        assert not any(f.check == "ast-backend" for f in py_report.findings)

        ts_root = Path(tmp) / "with_ts"
        _seed_minimal_project(
            ts_root, shape_config={"enabled": True, "max_function_lines": 50}
        )
        (ts_root / "app" / "client.ts").write_text(
            "export function getStatus(): number { return 200; }\n", encoding="utf-8"
        )
        ts_report = run_checks(ts_root, with_map_checkers=False)
        ast_hints = [f for f in ts_report.findings if f.check == "ast-backend"]
        assert len(ast_hints) == 1, ts_report.findings
        assert "zrb-sdlc-skill[ast]" in ast_hints[0].message


def _make_span(source: str, substring: str, node_type: str, **kwargs) -> _FakeNode:
    start = source.index(substring)
    end = start + len(substring)
    start_line = source.count("\n", 0, start)
    end_line = source.count("\n", 0, end)
    return _FakeNode(
        type=node_type,
        start_byte=start,
        end_byte=end,
        start_point=(start_line, 0),
        end_point=(end_line, 0),
        **kwargs,
    )


def _build_ts_tree(source: str) -> _FakeTree:
    name_node = _make_span(source, "isInvoiceValid", "identifier")
    param_id = _make_span(source, "invoiceId", "identifier")
    param_node = _make_span(
        source, "invoiceId: string", "required_parameter", fields={"pattern": param_id}
    )
    params_node = _make_span(
        source, "(\n  invoiceId: string,\n)", "formal_parameters", children=[param_node]
    )
    ret_node = _make_span(source, ": boolean", "type_annotation")
    callee = _make_span(source, "checkState", "identifier")
    call = _make_span(
        source, "checkState(invoiceId)", "call_expression", fields={"function": callee}
    )
    fn_node = _make_span(
        source,
        "function isInvoiceValid(\n  invoiceId: string,\n): boolean {\n  return checkState(invoiceId);\n}",
        "function_declaration",
        children=[call],
        fields={"name": name_node, "parameters": params_node, "return_type": ret_node},
    )
    export_node = _make_span(
        source, source.strip(), "export_statement", children=[fn_node]
    )
    return _FakeTree(_make_span(source, source, "program", children=[export_node]))


def _build_go_tree(source: str) -> _FakeTree:
    imp_path = _make_span(source, '"fmt"', "interpreted_string_literal")
    imp_node = _make_span(
        source, 'import "fmt"', "import_spec", fields={"path": imp_path}
    )
    recv = _make_span(source, "(s *Store)", "parameter_list")
    name = _make_span(source, "IsReady", "field_identifier")
    ctx_id = _make_span(source, "ctx", "identifier")
    param = _make_span(
        source, "ctx Context", "parameter_declaration", fields={"name": ctx_id}
    )
    params = _make_span(
        source, "(\n  ctx Context,\n)", "parameter_list", children=[param]
    )
    result = _make_span(source, "bool", "type_identifier")
    method = _make_span(
        source,
        "func (s *Store) IsReady(\n  ctx Context,\n) bool {\n  return true\n}",
        "method_declaration",
        fields={"receiver": recv, "name": name, "parameters": params, "result": result},
    )
    return _FakeTree(
        _make_span(source, source, "source_file", children=[imp_node, method])
    )


def _build_rust_tree(source: str) -> _FakeTree:
    use_node = _make_span(source, "use crate::auth;", "use_declaration")
    vis = _make_span(source, "pub", "visibility_modifier")
    name = _make_span(source, "is_valid", "identifier")
    ret = _make_span(source, "bool", "primitive_type")
    fn_node = _make_span(
        source,
        "pub fn is_valid(token: &str) -> bool { true }",
        "function_item",
        children=[vis],
        fields={"name": name, "return_type": ret},
    )
    return _FakeTree(
        _make_span(source, source, "source_file", children=[use_node, fn_node])
    )


def _build_java_tree(source: str) -> _FakeTree:
    cls_name = _make_span(source, "OrderService", "identifier")
    mods = _make_span(source, "public", "modifiers")
    ret = _make_span(source, "boolean", "boolean_type")
    method_name = _make_span(source, "isPaid", "identifier")
    method = _make_span(
        source,
        "public boolean isPaid(String orderId) { return true; }",
        "method_declaration",
        children=[mods],
        fields={"name": method_name, "type": ret},
    )
    cls = _make_span(
        source,
        source.strip(),
        "class_declaration",
        children=[method],
        fields={"name": cls_name},
    )
    return _FakeTree(_make_span(source, source, "program", children=[cls]))


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
