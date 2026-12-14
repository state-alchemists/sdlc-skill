"""Zero-dependency cyclomatic, cognitive, and nesting complexity analyzers."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from __future__ import annotations

import ast
import re
from typing import List, Tuple

from sdlc.artifacts.symbols.braces import strip_inline_quotes

BRACE_BRANCH_RE = re.compile(
    r"\b(?:if|else\s+if|for|while|case|catch|match)\b|&&|\|\||\?\s*[^:?]+\s*:"
)
BRACE_NEST_RE = re.compile(r"\b(?:if|for|while|switch|try|catch|match)\b")
ELSE_IF_RE = re.compile(r"\belse\s+if\b")


def compute_python_complexity(
    func_node: ast.AST, scope_nested: bool = True
) -> Tuple[int, int, int]:
    """Return `(cyclomatic, cognitive, max_nesting)` for one Python AST function."""
    state = [1, 0, 0]  # [cyclomatic, cognitive, max_nesting]
    for stmt in getattr(func_node, "body", ()):
        _walk_python_stmt(stmt, 0, scope_nested, state)
    return state[0], state[1], state[2]


def compute_brace_complexity(
    lines: List[str], start_index: int, end_line: int
) -> Tuple[int, int, int]:
    """Estimate `(cyclomatic, cognitive, max_nesting)` for a brace-delimited function."""
    cyclomatic = 1
    cognitive = 0
    max_nesting = 0
    brace_depth = 0
    seen_open = False
    for idx in range(start_index, min(end_line, len(lines))):
        cleaned = strip_inline_quotes(lines[idx])
        if idx > start_index:
            nesting = max(0, brace_depth - 1)
            branches = BRACE_BRANCH_RE.findall(cleaned)
            if branches:
                cyclomatic += len(branches)
                cognitive += len(branches) + (
                    nesting
                    if BRACE_NEST_RE.search(cleaned) and not ELSE_IF_RE.search(cleaned)
                    else 0
                )
            if BRACE_NEST_RE.search(cleaned):
                max_nesting = max(max_nesting, nesting + 1)
        for ch in cleaned:
            if ch == "{":
                brace_depth += 1
                seen_open = True
            elif ch == "}" and seen_open:
                brace_depth = max(0, brace_depth - 1)
    return cyclomatic, cognitive, max_nesting


def _walk_python_stmt(
    node: ast.AST, depth: int, scope_nested: bool, state: List[int]
) -> None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        if scope_nested:
            return
        for child in getattr(node, "body", ()):
            _walk_python_stmt(child, depth + 1, scope_nested, state)
        return
    if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While)):
        _add_branch(depth, state)
        _count_bool_ops(getattr(node, "test", None), state)
        _walk_children_list(getattr(node, "body", ()), depth + 1, scope_nested, state)
        _walk_orelse(node, depth, scope_nested, state)
        return
    if isinstance(node, ast.Try):
        _walk_try_node(node, depth, scope_nested, state)
        return
    if isinstance(node, (ast.With, ast.AsyncWith)):
        _walk_children_list(node.body, depth, scope_nested, state)
        return
    _count_expr_complexity(node, depth, state)


def _walk_try_node(
    node: ast.Try, depth: int, scope_nested: bool, state: List[int]
) -> None:
    _walk_children_list(node.body, depth, scope_nested, state)
    for handler in node.handlers:
        _add_branch(depth, state)
        _walk_children_list(handler.body, depth + 1, scope_nested, state)
    _walk_children_list(node.orelse, depth, scope_nested, state)
    _walk_children_list(node.finalbody, depth, scope_nested, state)


def _walk_orelse(
    node: ast.AST, depth: int, scope_nested: bool, state: List[int]
) -> None:
    orelse = getattr(node, "orelse", ())
    if not orelse:
        return
    if len(orelse) == 1 and isinstance(orelse[0], ast.If):
        # elif stays at the same nesting depth as its parent if.
        _walk_python_stmt(orelse[0], depth, scope_nested, state)
        return
    state[1] += 1
    _walk_children_list(orelse, depth + 1, scope_nested, state)


def _walk_children_list(
    nodes: object, depth: int, scope_nested: bool, state: List[int]
) -> None:
    for child in nodes:  # type: ignore[union-attr]
        _walk_python_stmt(child, depth, scope_nested, state)


def _add_branch(depth: int, state: List[int]) -> None:
    state[0] += 1
    state[1] += 1 + depth
    if depth + 1 > state[2]:
        state[2] = depth + 1


def _count_bool_ops(expr: object, state: List[int]) -> None:
    if expr is None or not isinstance(expr, ast.AST):
        return
    for sub in ast.walk(expr):
        if isinstance(sub, ast.BoolOp):
            extra = max(0, len(sub.values) - 1)
            state[0] += extra
            state[1] += extra


def _count_expr_complexity(node: ast.AST, depth: int, state: List[int]) -> None:
    for sub in ast.walk(node):
        if isinstance(sub, ast.IfExp):
            state[0] += 1
            state[1] += 1 + depth
        elif isinstance(sub, ast.comprehension):
            clauses = 1 + len(sub.ifs)
            state[0] += clauses
            state[1] += clauses
        elif isinstance(sub, ast.BoolOp):
            extra = max(0, len(sub.values) - 1)
            state[0] += extra
            state[1] += extra
