"""Tree-sitter parameter name and boolean-parameter extraction across languages."""

# SPEC: .sdlc/specs/ast-symbols/spec.md
# IMPLEMENTS: AST:REQ-003, AST:NFR-001

from __future__ import annotations

from typing import Any, List, Optional, Tuple

from sdlc.artifacts.symbols.treesitter.nodes import (
    IDENTIFIER_NODE_TYPES,
    get_field_child,
    get_node_text,
)
from sdlc.artifacts.symbols.types import NameSymbol

PARAMETER_LIST_NODE_TYPES = frozenset(
    {
        "formal_parameters",
        "parameter_list",
        "parameters",
        "function_value_parameters",
    }
)
PARAMETER_NODE_TYPES = frozenset(
    {
        "formal_parameter",
        "required_parameter",
        "optional_parameter",
        "parameter_declaration",
        "parameter",
        "simple_parameter",
        "spread_parameter",
        "assignment_pattern",
    }
)
TYPED_CHILD_NODE_TYPES = frozenset(
    {
        "type_annotation",
        "type_identifier",
        "boolean_type",
        "primitive_type",
        "predefined_type",
        "user_type",
        "nullable_type",
    }
)
BOOL_TYPE_NAMES = frozenset({"bool", "boolean", "system.boolean", "java.lang.boolean"})
NULLABLE_UNION_NAMES = frozenset({"null", "undefined"})
PARAM_MODIFIERS = frozenset(
    {"final", "const", "ref", "out", "in", "params", "vararg", "readonly", "mut"}
)


def collect_parameter_names(node: Any, source_bytes: bytes) -> List[NameSymbol]:
    """Extract parameter `NameSymbol`s from a function or method node."""
    return collect_parameters(node, source_bytes)[0]


def collect_parameters(node: Any, source_bytes: bytes) -> Tuple[List[NameSymbol], int]:
    """Return `(parameter_names, bool_param_count)` for a function or method node."""
    params_node = _find_parameters_node(node)
    if params_node is None:
        return [], 0
    found: List[NameSymbol] = []
    bool_count = 0
    for child in getattr(params_node, "children", ()):
        child_type = getattr(child, "type", "")
        if child_type in IDENTIFIER_NODE_TYPES:
            candidates = [get_node_text(child, source_bytes).strip()]
            is_bool = False
        elif child_type in PARAMETER_NODE_TYPES:
            candidates = _get_parameter_identifiers(child, source_bytes)
            is_bool = _is_bool_parameter_node(child, candidates, source_bytes)
        else:
            continue
        line = getattr(child, "start_point", (0, 0))[0] + 1
        for candidate in candidates:
            if candidate and candidate not in ("self", "this", "_"):
                found.append(NameSymbol(candidate, "parameter", line))
                if is_bool:
                    bool_count += 1
    return found, bool_count


def _find_parameters_node(node: Any) -> Optional[Any]:
    params_node = get_field_child(node, "parameters") or get_field_child(
        node, "function_value_parameters"
    )
    if params_node is not None:
        return params_node
    for child in getattr(node, "children", ()):
        if getattr(child, "type", "") in PARAMETER_LIST_NODE_TYPES:
            return child
    return None


def _get_parameter_identifiers(parameter_node: Any, source_bytes: bytes) -> List[str]:
    node_type = getattr(parameter_node, "type", "")
    if node_type == "parameter_declaration":
        type_child = get_field_child(parameter_node, "type")
        grouped = [
            get_node_text(child, source_bytes).strip()
            for child in getattr(parameter_node, "children", ())
            if getattr(child, "type", "") == "identifier" and child is not type_child
        ]
        if len(grouped) > 1:
            return grouped
    name_child = (
        get_field_child(parameter_node, "name")
        or get_field_child(parameter_node, "pattern")
        or get_field_child(parameter_node, "left")
    )
    if name_child is not None:
        name = get_node_text(name_child, source_bytes).strip().lstrip(".")
        return [name] if name else []
    for child in getattr(parameter_node, "children", ()):
        child_type = getattr(child, "type", "")
        if child_type in IDENTIFIER_NODE_TYPES:
            name = get_node_text(child, source_bytes).strip()
            return [name] if name else []
        if child_type == "variable_declarator":
            inner = get_field_child(child, "name")
            if inner is not None:
                name = get_node_text(inner, source_bytes).strip()
                return [name] if name else []
    return []


def _is_bool_parameter_node(
    parameter_node: Any, param_names: List[str], source_bytes: bytes
) -> bool:
    type_child = get_field_child(parameter_node, "type")
    if type_child is not None:
        return _is_bool_type_text(get_node_text(type_child, source_bytes))
    typed_children = [
        child
        for child in getattr(parameter_node, "children", ())
        if getattr(child, "type", "").endswith("_type")
        or getattr(child, "type", "") in TYPED_CHILD_NODE_TYPES
    ]
    if typed_children:
        return any(
            _is_bool_type_text(get_node_text(child, source_bytes))
            for child in typed_children
        )
    default_child = get_field_child(parameter_node, "right") or get_field_child(
        parameter_node, "value"
    )
    if default_child is not None:
        return get_node_text(default_child, source_bytes).strip() in ("true", "false")
    return _is_bool_parameter_text(
        get_node_text(parameter_node, source_bytes), param_names
    )


def _is_bool_parameter_text(raw_text: str, param_names: List[str]) -> bool:
    cleaned = raw_text.strip()
    if not cleaned:
        return False
    lhs = cleaned
    if "=" in cleaned:
        lhs, rhs = cleaned.split("=", 1)
        if ":" not in lhs and len(lhs.split()) <= 1:
            return rhs.strip() in ("true", "false")
    if ":" in lhs:
        return _is_bool_type_text(lhs.split(":", 1)[1])
    name_set = set(param_names)
    remaining = []
    for token in lhs.replace(",", " ").split():
        bare = token.lstrip(".&*").rstrip("?")
        if bare in name_set or token.lower() in PARAM_MODIFIERS:
            continue
        remaining.append(token)
    return _is_bool_type_text(" ".join(remaining))


def _is_bool_type_text(type_text: str) -> bool:
    cleaned = type_text.strip().lstrip(":").strip()
    if not cleaned:
        return False
    parts: List[str] = []
    for raw_part in cleaned.split("|"):
        tokens = raw_part.strip().split()
        while tokens and tokens[0].lower() in PARAM_MODIFIERS:
            tokens.pop(0)
        if not tokens:
            return False
        normalized = " ".join(tokens).lstrip("&*.").rstrip("?.").lower()
        parts.append(normalized)
    return any(part in BOOL_TYPE_NAMES for part in parts) and all(
        part in BOOL_TYPE_NAMES or part in NULLABLE_UNION_NAMES for part in parts
    )
