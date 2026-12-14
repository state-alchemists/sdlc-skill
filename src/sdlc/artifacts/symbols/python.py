"""Python symbol extraction over the standard `ast` module."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import ast
import os
from typing import List, Optional, Set, Tuple, Union

from sdlc.artifacts.symbols.complexity import compute_python_complexity
from sdlc.artifacts.symbols.types import FunctionSymbol, NameSymbol, ParsedFileSymbols


def parse_symbols(
    source: str, filename: str = "", scope_nested: bool = True
) -> ParsedFileSymbols:
    """Extract module and class functions, visibility via `__all__`, complexity, and imports."""
    try:
        tree = ast.parse(source, filename=filename)
    except (SyntaxError, ValueError):
        return ParsedFileSymbols(language="python", parser_backend="ast")
    exported = _get_module_all(tree)
    functions: List[FunctionSymbol] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(
                _build_module_function(node, exported, scope_nested=scope_nested)
            )
        elif isinstance(node, ast.ClassDef):
            functions.extend(_build_class_methods(node, scope_nested=scope_nested))
    return ParsedFileSymbols(
        language="python",
        functions=functions,
        names=_get_name_symbols(tree),
        imports=_get_imports(tree, filename),
        exported_names=exported,
        parser_backend="ast",
    )


def _build_module_function(
    node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
    exported: Optional[Set[str]],
    scope_nested: bool = True,
) -> FunctionSymbol:
    is_public = (
        node.name in exported if exported is not None else not node.name.startswith("_")
    )
    return _build_function_record(
        node, "function", "", is_public, scope_nested=scope_nested
    )


def _build_class_methods(
    node: ast.ClassDef, scope_nested: bool = True
) -> List[FunctionSymbol]:
    methods: List[FunctionSymbol] = []
    for item in node.body:
        if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        methods.append(
            _build_function_record(
                item,
                "method",
                node.name,
                not item.name.startswith("_"),
                scope_nested=scope_nested,
            )
        )
    return methods


def _build_function_record(
    node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
    kind: str,
    owner: str,
    is_public: bool,
    scope_nested: bool = True,
) -> FunctionSymbol:
    cyclomatic, cognitive, max_nesting = compute_python_complexity(
        node, scope_nested=scope_nested
    )
    params = [
        arg for arg in _get_function_arguments(node) if arg.arg not in ("self", "cls")
    ]
    bool_params = sum(1 for arg in params if _is_bool_annotation(arg.annotation))
    return FunctionSymbol(
        name=node.name,
        kind=kind,
        owner=owner,
        is_public=is_public,
        returns_bool=_is_bool_annotation(node.returns),
        start_line=node.lineno,
        end_line=getattr(node, "end_lineno", node.lineno) or node.lineno,
        calls=_get_called_names(node),
        decorators=_get_decorator_names(node),
        param_count=len(params),
        bool_param_count=bool_params,
        cyclomatic=cyclomatic,
        cognitive=cognitive,
        max_nesting=max_nesting,
    )


def _get_decorator_names(
    node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
) -> Tuple[str, ...]:
    names: List[str] = []
    for dec in node.decorator_list:
        if isinstance(dec, ast.Name):
            names.append(dec.id)
        elif isinstance(dec, ast.Attribute):
            names.append(dec.attr)
        elif isinstance(dec, ast.Call):
            if isinstance(dec.func, ast.Name):
                names.append(dec.func.id)
            elif isinstance(dec.func, ast.Attribute):
                names.append(dec.func.attr)
    return tuple(names)


def _get_module_all(tree: ast.Module) -> Optional[Set[str]]:
    for node in tree.body:
        value = None
        if isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
                value = node.value
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == "__all__":
                value = node.value
        if isinstance(value, (ast.List, ast.Tuple)):
            return {
                element.value
                for element in value.elts
                if isinstance(element, ast.Constant) and isinstance(element.value, str)
            }
    return None


def _get_imports(tree: ast.Module, filename: str = "") -> List[str]:
    imports: List[str] = []
    package_parts = _get_package_parts(filename)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.extend(_resolve_import_from(node, package_parts))
    return imports


def _resolve_import_from(node: ast.ImportFrom, package_parts: List[str]) -> List[str]:
    if not node.level:
        return [node.module] if node.module else []
    up = max(0, node.level - 1)
    base = package_parts[: len(package_parts) - up] if up <= len(package_parts) else []
    if node.module:
        return [".".join(base + [node.module])] if base else [node.module]
    resolved: List[str] = []
    for alias in node.names:
        if alias.name != "*":
            resolved.append(".".join(base + [alias.name]) if base else alias.name)
    return resolved


def _get_package_parts(filename: str) -> List[str]:
    if not filename:
        return []
    norm = filename.replace("\\", "/")
    if "/src/" in norm:
        norm = norm.split("/src/", 1)[1]
    elif norm.startswith("src/"):
        norm = norm[4:]
    directory = os.path.dirname(norm).strip("/")
    return [part for part in directory.split("/") if part] if directory else []


def _is_bool_annotation(node: Optional[ast.AST]) -> bool:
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
    """Collect class, parameter and local-variable names for naming and glossary gates."""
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
    """Record a name that naming/glossary can check, skipping `self`, `cls`, and `_`."""
    if not name or name in ("self", "cls") or name.startswith("_"):
        return
    names.append(NameSymbol(name=name, kind=kind, start_line=line))
