"""Tree-sitter CST/AST walker producing `ParsedFileSymbols` across languages."""

# SPEC: .sdlc/specs/ast-symbols/spec.md
# IMPLEMENTS: AST:REQ-002, AST:REQ-003, AST:NFR-001

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, List, Optional

from sdlc.artifacts.symbols.treesitter.loader import (
    get_treesitter_language,
    load_treesitter_parser,
)
from sdlc.artifacts.symbols.treesitter.nodes import (
    STRING_NODE_TYPES,
    collect_called_names,
    collect_nested_variables,
    compute_node_complexity,
    get_field_child,
    get_node_name,
    get_node_text,
    is_bool_return_node,
    is_symbol_public,
    strip_quotes,
)
from sdlc.artifacts.symbols.treesitter.parameters import (
    collect_parameter_names,
    collect_parameters,
)
from sdlc.artifacts.symbols.types import FunctionSymbol, NameSymbol, ParsedFileSymbols

CONTAINER_TYPES = frozenset(
    {
        "class_declaration",
        "class",
        "interface_declaration",
        "record_declaration",
        "enum_declaration",
        "struct_item",
        "trait_item",
        "impl_item",
        "object_declaration",
        "type_spec",
    }
)
FUNCTION_TYPES = frozenset(
    {
        "function_declaration",
        "function_definition",
        "method_definition",
        "method_declaration",
        "function_item",
    }
)
IMPORT_TYPES = frozenset(
    {
        "import_statement",
        "import_spec",
        "use_declaration",
        "import_declaration",
        "using_directive",
        "import_header",
    }
)
VARIABLE_TYPES = frozenset(
    {"variable_declarator", "var_spec", "let_declaration", "property_declaration"}
)


def parse_treesitter_symbols(
    file_path: Path,
    source: str,
    parser_loader: Optional[Callable[[str], Optional[Any]]] = None,
) -> Optional[ParsedFileSymbols]:
    """Parse `source` with Tree-sitter when available; return None to fall back."""
    language_info = get_treesitter_language(file_path.suffix)
    if language_info is None:
        return None
    language, grammar = language_info
    loader = parser_loader or load_treesitter_parser
    try:
        parser = loader(grammar)
    except Exception:
        # An optional backend must never break the gate: a raising loader falls back.
        return None
    if parser is None:
        return None
    source_bytes = source.encode("utf-8", errors="replace")
    try:
        tree = parser.parse(source_bytes)
    except Exception:
        return None
    root_node = getattr(tree, "root_node", None)
    if root_node is None:
        return None
    functions: List[FunctionSymbol] = []
    names: List[NameSymbol] = []
    imports: List[str] = []
    _walk_syntax_node(
        root_node, language, grammar, source_bytes, "", False, functions, names, imports
    )
    return ParsedFileSymbols(
        language=language,
        functions=functions,
        names=names,
        imports=imports,
        parser_backend="treesitter",
    )


def _walk_syntax_node(
    node: Any,
    language: str,
    grammar: str,
    source_bytes: bytes,
    owner: str,
    is_exported: bool,
    functions: List[FunctionSymbol],
    names: List[NameSymbol],
    imports: List[str],
) -> None:
    node_type = getattr(node, "type", "")
    if node_type == "export_statement":
        for child in getattr(node, "children", ()):
            _walk_syntax_node(
                child,
                language,
                grammar,
                source_bytes,
                owner,
                True,
                functions,
                names,
                imports,
            )
        return
    if node_type in IMPORT_TYPES:
        _collect_import_node(node, source_bytes, imports)
        return
    if node_type in CONTAINER_TYPES:
        next_owner = _collect_container_node(node, source_bytes, names) or owner
        for child in getattr(node, "children", ()):
            _walk_syntax_node(
                child,
                language,
                grammar,
                source_bytes,
                next_owner,
                False,
                functions,
                names,
                imports,
            )
        return
    if node_type in FUNCTION_TYPES:
        _collect_function_node(
            node, language, grammar, source_bytes, owner, is_exported, functions, names
        )
        names.extend(
            collect_nested_variables(
                node, source_bytes, FUNCTION_TYPES, CONTAINER_TYPES, VARIABLE_TYPES
            )
        )
        return
    if node_type in VARIABLE_TYPES:
        _collect_variable_node(
            node, language, grammar, source_bytes, owner, is_exported, functions, names
        )
        return
    for child in getattr(node, "children", ()):
        _walk_syntax_node(
            child,
            language,
            grammar,
            source_bytes,
            owner,
            is_exported,
            functions,
            names,
            imports,
        )


def _collect_container_node(
    node: Any, source_bytes: bytes, names: List[NameSymbol]
) -> str:
    node_type = getattr(node, "type", "")
    if node_type == "impl_item":
        type_child = get_field_child(node, "type")
        if type_child is not None:
            return get_node_text(type_child, source_bytes).strip().split("<", 1)[0]
        return ""
    container_name = get_node_name(node, source_bytes)
    if container_name:
        line = getattr(node, "start_point", (0, 0))[0] + 1
        names.append(NameSymbol(container_name, "class", line))
    return container_name


def _collect_function_node(
    node: Any,
    language: str,
    grammar: str,
    source_bytes: bytes,
    owner: str,
    is_exported: bool,
    functions: List[FunctionSymbol],
    names: List[NameSymbol],
) -> None:
    name = get_node_name(node, source_bytes)
    if not name or name == "constructor":
        return
    resolved_owner = _resolve_function_owner(node, language, owner, source_bytes)
    functions.append(
        _build_function_symbol(
            node, name, resolved_owner, language, grammar, is_exported, source_bytes
        )
    )
    names.extend(collect_parameter_names(node, source_bytes))


def _collect_variable_node(
    node: Any,
    language: str,
    grammar: str,
    source_bytes: bytes,
    owner: str,
    is_exported: bool,
    functions: List[FunctionSymbol],
    names: List[NameSymbol],
) -> None:
    value_child = get_field_child(node, "value")
    if value_child is not None and getattr(value_child, "type", "") == "arrow_function":
        name = get_node_name(node, source_bytes)
        if name:
            functions.append(
                _build_function_symbol(
                    value_child,
                    name,
                    owner,
                    language,
                    grammar,
                    is_exported,
                    source_bytes,
                )
            )
            names.extend(collect_parameter_names(value_child, source_bytes))
        return
    variable_name = get_node_name(node, source_bytes)
    if variable_name:
        line = getattr(node, "start_point", (0, 0))[0] + 1
        names.append(NameSymbol(variable_name, "variable", line))


def _collect_import_node(node: Any, source_bytes: bytes, imports: List[str]) -> None:
    source_child = get_field_child(node, "source") or get_field_child(node, "path")
    if source_child is not None:
        cleaned = strip_quotes(get_node_text(source_child, source_bytes))
        if cleaned:
            imports.append(cleaned)
        return
    for child in getattr(node, "children", ()):
        if getattr(child, "type", "") in STRING_NODE_TYPES:
            cleaned = strip_quotes(get_node_text(child, source_bytes))
            if cleaned:
                imports.append(cleaned)
            return
    raw = get_node_text(node, source_bytes).strip().rstrip(";")
    parts = raw.split(None, 1)
    if len(parts) == 2 and parts[1].strip():
        imports.append(parts[1].strip())


def _build_function_symbol(
    node: Any,
    name: str,
    owner: str,
    language: str,
    grammar: str,
    is_exported: bool,
    source_bytes: bytes,
) -> FunctionSymbol:
    start_line = getattr(node, "start_point", (0, 0))[0] + 1
    end_line = getattr(node, "end_point", (0, 0))[0] + 1
    cyclomatic, cognitive, max_nesting = compute_node_complexity(
        source_bytes, start_line, end_line
    )
    params, bool_params = collect_parameters(node, source_bytes)
    return FunctionSymbol(
        name=name.lstrip("#"),
        kind="method" if owner else "function",
        owner=owner,
        is_public=is_symbol_public(
            node, name, language, grammar, owner, is_exported, source_bytes
        ),
        returns_bool=is_bool_return_node(node, source_bytes),
        start_line=start_line,
        end_line=end_line,
        calls=collect_called_names(node, source_bytes),
        param_count=len(params),
        bool_param_count=bool_params,
        cyclomatic=cyclomatic,
        cognitive=cognitive,
        max_nesting=max_nesting,
    )


def _resolve_function_owner(
    node: Any, language: str, owner: str, source_bytes: bytes
) -> str:
    if owner:
        return owner
    if language == "go" and getattr(node, "type", "") == "method_declaration":
        receiver = get_field_child(node, "receiver")
        if receiver is not None:
            text = get_node_text(receiver, source_bytes).strip("() ")
            tokens = text.split()
            if tokens:
                return tokens[-1].lstrip("*")
    return ""
