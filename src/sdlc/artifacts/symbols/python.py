"""Python symbol extraction over the standard `ast` module."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import ast
from typing import List, Optional, Set, Tuple, Union

from sdlc.artifacts.symbols.types import FunctionSymbol, NameSymbol, ParsedFileSymbols


def parse_symbols(source: str, filename: str = "") -> ParsedFileSymbols:
    """Extract module and class functions, visibility via `__all__`, and imports."""
    try:
        tree = ast.parse(source, filename=filename)
    except (SyntaxError, ValueError):
        # `ast.parse` raises ValueError, not SyntaxError, when the text holds a NUL byte.
        return ParsedFileSymbols(language="python", parser_backend="ast")
    exported = _get_module_all(tree)
    functions: List[FunctionSymbol] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(_build_module_function(node, exported))
        elif isinstance(node, ast.ClassDef):
            functions.extend(_build_class_methods(node))
    return ParsedFileSymbols(
        language="python",
        functions=functions,
        names=_get_name_symbols(tree),
        imports=_get_imports(tree),
        exported_names=exported,
        parser_backend="ast",
    )


def _build_module_function(
    node: Union[ast.FunctionDef, ast.AsyncFunctionDef], exported: Optional[Set[str]]
) -> FunctionSymbol:
    is_public = (
        node.name in exported if exported is not None else not node.name.startswith("_")
    )
    return FunctionSymbol(
        name=node.name,
        kind="function",
        owner="",
        is_public=is_public,
        returns_bool=_is_bool_return(node.returns),
        start_line=node.lineno,
        end_line=getattr(node, "end_lineno", node.lineno) or node.lineno,
        calls=_get_called_names(node),
    )


def _build_class_methods(node: ast.ClassDef) -> List[FunctionSymbol]:
    methods: List[FunctionSymbol] = []
    for item in node.body:
        if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        methods.append(
            FunctionSymbol(
                name=item.name,
                kind="method",
                owner=node.name,
                is_public=not item.name.startswith("_"),
                returns_bool=_is_bool_return(item.returns),
                start_line=item.lineno,
                end_line=getattr(item, "end_lineno", item.lineno) or item.lineno,
                calls=_get_called_names(item),
            )
        )
    return methods


def _get_module_all(tree: ast.Module) -> Optional[Set[str]]:
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if not isinstance(target, ast.Name) or target.id != "__all__":
                continue
            if isinstance(node.value, (ast.List, ast.Tuple)):
                return {
                    element.value
                    for element in node.value.elts
                    if isinstance(element, ast.Constant)
                    and isinstance(element.value, str)
                }
    return None


def _get_imports(tree: ast.Module) -> List[str]:
    imports: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    return imports


def _is_bool_return(node: Optional[ast.AST]) -> bool:
    if isinstance(node, ast.Name):
        return node.id == "bool"
    if isinstance(node, ast.Constant):
        return node.value == "bool"
    return False


def _get_called_names(func_node: ast.AST) -> Tuple[str, ...]:
    names: List[str] = []
    for node in ast.walk(func_node):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id not in names:
                names.append(node.func.id)
    return tuple(names)


def _get_name_symbols(tree: ast.Module) -> List[NameSymbol]:
    """Collect class, parameter and local-variable names for the glossary gate."""
    names: List[NameSymbol] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            _add_name(names, node.name, "class", node.lineno)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for argument in _get_function_arguments(node):
                _add_name(
                    names,
                    argument.arg,
                    "parameter",
                    getattr(argument, "lineno", node.lineno),
                )
            for child in ast.walk(node):
                if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Store):
                    _add_name(names, child.id, "variable", child.lineno)
    return names


def _get_function_arguments(node: ast.AST) -> List[ast.arg]:
    """Every declared parameter, including `*args` and `**kwargs`."""
    arguments = (
        list(node.args.posonlyargs) + list(node.args.args) + list(node.args.kwonlyargs)
    )
    for extra in (node.args.vararg, node.args.kwarg):
        if extra is not None:
            arguments.append(extra)
    return arguments


def _add_name(names: List[NameSymbol], name: str, kind: str, line: int) -> None:
    """Record a name that the glossary could check, skipping `self`, `cls`, and `_`."""
    if not name or name in ("self", "cls") or name.startswith("_"):
        return
    names.append(NameSymbol(name=name, kind=kind, start_line=line))
