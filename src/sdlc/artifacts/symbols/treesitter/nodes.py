"""Low-level Tree-sitter syntax-node inspection helpers."""

# SPEC: .sdlc/specs/ast-symbols/spec.md
# IMPLEMENTS: AST:REQ-003, AST:NFR-001

from __future__ import annotations

import re
from typing import Any, List, Optional, Tuple

from sdlc.artifacts.symbols.complexity import compute_brace_complexity
from sdlc.artifacts.symbols.types import NameSymbol

BOOL_TYPE_PATTERN = re.compile(r"\b(?:bool|boolean)\b", re.IGNORECASE)
CALL_NODE_TYPES = frozenset(
    {"call_expression", "method_invocation", "invocation_expression"}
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
    }
)
IDENTIFIER_NODE_TYPES = frozenset(
    {
        "identifier",
        "property_identifier",
        "field_identifier",
        "type_identifier",
        "simple_identifier",
        "private_property_identifier",
    }
)
STRING_NODE_TYPES = frozenset(
    {"string", "string_fragment", "interpreted_string_literal", "raw_string_literal"}
)


def get_node_text(node: Any, source_bytes: bytes) -> str:
    """Slice UTF-8 text covered by a Tree-sitter node."""
    start = getattr(node, "start_byte", 0)
    end = getattr(node, "end_byte", 0)
    return source_bytes[start:end].decode("utf-8", errors="replace")


def get_node_name(node: Any, source_bytes: bytes) -> str:
    """Return the identifier text of `node` via its `name` field or first identifier child."""
    name_child = get_field_child(node, "name")
    if name_child is not None:
        return get_node_text(name_child, source_bytes).strip()
    for child in getattr(node, "children", ()):
        if getattr(child, "type", "") in IDENTIFIER_NODE_TYPES:
            return get_node_text(child, source_bytes).strip()
    return ""


def get_field_child(node: Any, field_name: str) -> Optional[Any]:
    """Safely invoke `node.child_by_field_name(field_name)` when present."""
    getter = getattr(node, "child_by_field_name", None)
    if callable(getter):
        return getter(field_name)
    return None


def is_symbol_public(
    node: Any,
    name: str,
    language: str,
    grammar: str,
    owner: str,
    is_exported: bool,
    source_bytes: bytes,
) -> bool:
    """Determine visibility for a function or method node across supported languages."""
    if language == "js_ts":
        if owner:
            modifiers = _get_modifier_tokens(node, source_bytes)
            return "private" not in modifiers and not name.startswith(("_", "#"))
        return is_exported and not name.startswith("_")
    if language == "go":
        return bool(name and name[0].isupper())
    if language == "rust":
        return any(
            getattr(child, "type", "") == "visibility_modifier"
            for child in getattr(node, "children", ())
        )
    if language == "java_cs":
        modifiers = _get_modifier_tokens(node, source_bytes)
        if grammar == "kotlin":
            return not bool(modifiers & {"private", "protected", "internal"})
        return "public" in modifiers
    return not name.startswith("_")


def is_bool_return_node(node: Any, source_bytes: bytes) -> bool:
    """Return True when the node's declared return type names `bool` or `boolean`."""
    for field_name in ("return_type", "result", "type"):
        field_child = get_field_child(node, field_name)
        if field_child is not None and BOOL_TYPE_PATTERN.search(
            get_node_text(field_child, source_bytes)
        ):
            return True
    return _has_bool_type_child(node, source_bytes)


def collect_called_names(node: Any, source_bytes: bytes) -> Tuple[str, ...]:
    """Collect unique intra-file direct callee names invoked inside `node`."""
    called: List[str] = []
    stack = list(getattr(node, "children", ()))
    while stack:
        current = stack.pop()
        if getattr(current, "type", "") in CALL_NODE_TYPES:
            callee = get_field_child(current, "function") or get_field_child(
                current, "name"
            )
            if (
                callee is not None
                and getattr(callee, "type", "") in IDENTIFIER_NODE_TYPES
            ):
                callee_name = get_node_text(callee, source_bytes).strip()
                if callee_name and callee_name not in called:
                    called.append(callee_name)
        stack.extend(getattr(current, "children", ()))
    return tuple(called)


def collect_parameter_names(node: Any, source_bytes: bytes) -> List[NameSymbol]:
    """Extract parameter `NameSymbol`s from a function or method node."""
    params_node = get_field_child(node, "parameters") or get_field_child(
        node, "function_value_parameters"
    )
    if params_node is None:
        return []
    found: List[NameSymbol] = []
    for child in getattr(params_node, "children", ()):
        child_type = getattr(child, "type", "")
        if child_type in IDENTIFIER_NODE_TYPES:
            candidate = get_node_text(child, source_bytes).strip()
        elif child_type in PARAMETER_NODE_TYPES:
            candidate = _get_parameter_identifier(child, source_bytes)
        else:
            continue
        if candidate and candidate not in ("self", "this", "_"):
            line = getattr(child, "start_point", (0, 0))[0] + 1
            found.append(NameSymbol(candidate, "parameter", line))
    return found


def collect_nested_variables(
    node: Any,
    source_bytes: bytes,
    function_types: Any,
    container_types: Any,
    variable_types: Any,
) -> List[NameSymbol]:
    """Collect local variable declarations inside a function body."""
    found: List[NameSymbol] = []
    stack = list(getattr(node, "children", ()))
    while stack:
        current = stack.pop()
        ctype = getattr(current, "type", "")
        if ctype in function_types or ctype in container_types:
            continue
        if ctype in variable_types:
            val = get_field_child(current, "value")
            if val is None or getattr(val, "type", "") != "arrow_function":
                vname = get_node_name(current, source_bytes)
                if vname:
                    line = getattr(current, "start_point", (0, 0))[0] + 1
                    found.append(NameSymbol(vname, "variable", line))
        stack.extend(getattr(current, "children", ()))
    return found


def compute_node_complexity(
    source_bytes: bytes, start_line: int, end_line: int
) -> Tuple[int, int, int]:
    """Estimate `(cyclomatic, cognitive, max_nesting)` for a syntax node span."""
    lines = source_bytes.decode("utf-8", errors="replace").splitlines()
    return compute_brace_complexity(lines, max(0, start_line - 1), end_line)


def strip_quotes(text: str) -> str:
    """Remove surrounding single, double, or backtick quotes."""
    cleaned = text.strip()
    if (
        len(cleaned) >= 2
        and cleaned[0] == cleaned[-1]
        and cleaned[0] in ("'", '"', "`")
    ):
        return cleaned[1:-1]
    return cleaned


def _get_modifier_tokens(node: Any, source_bytes: bytes) -> set:
    tokens = set()
    for child in getattr(node, "children", ()):
        child_type = getattr(child, "type", "")
        if "modifier" in child_type or child_type in (
            "accessibility_modifier",
            "public",
            "private",
            "protected",
        ):
            tokens.update(get_node_text(child, source_bytes).split())
    return tokens


def _get_parameter_identifier(parameter_node: Any, source_bytes: bytes) -> str:
    name_child = get_field_child(parameter_node, "name") or get_field_child(
        parameter_node, "pattern"
    )
    if name_child is not None:
        return get_node_text(name_child, source_bytes).strip().lstrip(".")
    for child in getattr(parameter_node, "children", ()):
        if getattr(child, "type", "") in IDENTIFIER_NODE_TYPES:
            return get_node_text(child, source_bytes).strip()
    return ""


def _has_bool_type_child(node: Any, source_bytes: bytes) -> bool:
    """Match a bool return type from direct children, for grammars that name no field."""
    for child in getattr(node, "children", ()):
        child_type = getattr(child, "type", "")
        if "parameter" in child_type:
            continue
        if not child_type.endswith("_type") and child_type not in IDENTIFIER_NODE_TYPES:
            continue
        if BOOL_TYPE_PATTERN.search(get_node_text(child, source_bytes)):
            return True
    return False
