"""Multi-language dependency-direction (`Code Layout` Depends on) & import-cycle GATE."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-004, CLI:NFR-001

from __future__ import annotations

import collections
import os
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from sdlc.artifacts.layout import get_code_layout_dependencies
from sdlc.checks.finding import CheckReport, ERROR, WARNING
from sdlc.checks.shape import find_shape_exemption
from sdlc.artifacts.symbols import ParsedFileSymbols
from sdlc.checks.traceability import TraceabilityContext
from sdlc.config.schema import EngineConfig


def check_architecture_layers(
    root: Path,
    engine_config: EngineConfig,
    context: TraceabilityContext,
    source_files: List[str],
    symbols_by_path: Dict[str, ParsedFileSymbols],
    report: CheckReport,
    only_feature: Optional[str] = None,
) -> None:
    """Enforce declared `Code Layout` dependency direction and detect import cycles."""
    shape = engine_config.shape
    if not shape.enabled or not (
        shape.enforce_layout_dependencies or shape.check_import_cycles
    ):
        return
    severity = ERROR if shape.severity == "error" else WARNING
    graph = build_internal_import_graph(source_files, symbols_by_path)
    if shape.check_import_cycles:
        _report_import_cycles(graph, shape.allow, severity, report)
    if shape.enforce_layout_dependencies:
        _report_layout_dependency_violations(
            root, context, graph, shape.allow, severity, report, only_feature
        )


def build_internal_import_graph(
    source_files: List[str], symbols_by_path: Dict[str, ParsedFileSymbols]
) -> Dict[str, Set[str]]:
    """Build adjacency map of `source_rel_path -> {imported_internal_rel_paths}`."""
    module_index = _build_module_index(source_files)
    graph: Dict[str, Set[str]] = {rel: set() for rel in source_files}
    for rel in source_files:
        parsed = symbols_by_path.get(rel)
        if parsed is None:
            continue
        for imp in parsed.imports:
            resolved = _resolve_internal_import(rel, imp, parsed.language, module_index)
            if resolved and resolved != rel:
                graph[rel].add(resolved)
    return graph


def _report_import_cycles(
    graph: Dict[str, Set[str]],
    allow: Dict[str, str],
    severity: str,
    report: CheckReport,
) -> None:
    visited: Set[str] = set()
    reported_cycles: Set[Tuple[str, ...]] = set()
    for start in sorted(graph):
        if start in visited:
            continue
        _walk_import_cycles(start, graph, visited, [], set(), reported_cycles)
    for cycle in sorted(reported_cycles):
        location = cycle[0]
        if find_shape_exemption(location, allow) is not None:
            continue
        chain = " -> ".join(list(cycle) + [cycle[0]])
        _emit(
            report,
            severity,
            "import-cycle",
            "Circular internal import detected: %s." % chain,
            location,
        )


def _report_layout_dependency_violations(
    root: Path,
    context: TraceabilityContext,
    graph: Dict[str, Set[str]],
    allow: Dict[str, str],
    severity: str,
    report: CheckReport,
    only_feature: Optional[str],
) -> None:
    for slug, spec in sorted(context.specs_by_slug.items()):
        if only_feature and slug != only_feature:
            continue
        spec_path = Path(spec["path"])
        try:
            spec_text = spec_path.read_text(encoding="utf-8")
        except OSError:
            continue
        deps_by_row = get_code_layout_dependencies(spec_text)
        if len(deps_by_row) < 2:
            continue
        rows = sorted(deps_by_row.keys(), key=len, reverse=True)
        for src_file, targets in sorted(graph.items()):
            src_row = _find_layout_row(src_file, rows)
            if src_row is None or find_shape_exemption(src_file, allow) is not None:
                continue
            allowed = _resolve_allowed_rows(src_row, deps_by_row[src_row], rows)
            for dst_file in sorted(targets):
                dst_row = _find_layout_row(dst_file, rows)
                if dst_row is None or dst_row == src_row or dst_row in allowed:
                    continue
                _emit(
                    report,
                    severity,
                    "layout-dependency",
                    "'%s' (%s) imports '%s' (%s), which is not listed in Code Layout `Depends on`."
                    % (src_file, src_row, dst_file, dst_row),
                    src_file,
                )


def _build_module_index(source_files: List[str]) -> Dict[str, str]:
    index: Dict[str, str] = {}
    for rel in source_files:
        norm = rel.replace("\\", "/")
        stem = os.path.splitext(norm)[0]
        index[norm] = norm
        index[stem] = norm
        if stem.endswith("/__init__"):
            pkg = stem[: -len("/__init__")]
            index[pkg] = norm
            index[pkg.replace("/", ".")] = norm
        dotted = stem.replace("/", ".")
        index[dotted] = norm
        if dotted.startswith("src."):
            short = dotted[4:]
            index[short] = norm
            if short.endswith(".__init__"):
                index[short[: -len(".__init__")]] = norm
    return index


def _resolve_internal_import(
    src_rel: str, raw_import: str, language: str, module_index: Dict[str, str]
) -> Optional[str]:
    if language == "python":
        return module_index.get(raw_import)
    if language == "js_ts" and raw_import.startswith("."):
        base_dir = os.path.dirname(src_rel)
        joined = os.path.normpath(os.path.join(base_dir, raw_import)).replace("\\", "/")
        for candidate in (joined, joined + "/index"):
            if candidate in module_index:
                return module_index[candidate]
    if language == "go":
        parts = raw_import.strip("/").split("/")
        for idx in range(len(parts)):
            suffix = "/".join(parts[idx:])
            for key, target in module_index.items():
                if key.startswith(suffix + "/") and target.endswith(".go"):
                    return target
    return None


def _walk_import_cycles(
    node: str,
    graph: Dict[str, Set[str]],
    visited: Set[str],
    stack: List[str],
    on_stack: Set[str],
    reported: Set[Tuple[str, ...]],
) -> None:
    visited.add(node)
    stack.append(node)
    on_stack.add(node)
    for neighbor in sorted(graph.get(node, ())):
        if neighbor in on_stack:
            idx = stack.index(neighbor)
            cycle = tuple(stack[idx:])
            min_idx = cycle.index(min(cycle))
            canonical = cycle[min_idx:] + cycle[:min_idx]
            reported.add(canonical)
        elif neighbor not in visited:
            _walk_import_cycles(neighbor, graph, visited, stack, on_stack, reported)
    stack.pop()
    on_stack.remove(node)


def _find_layout_row(rel: str, rows_longest_first: List[str]) -> Optional[str]:
    for row in rows_longest_first:
        if row.endswith("/") and rel.startswith(row):
            return row
        if rel == row:
            return row
    return None


def _resolve_allowed_rows(
    src_row: str, declared_deps: List[str], all_rows: List[str]
) -> Set[str]:
    allowed: Set[str] = {src_row}
    for dep in declared_deps:
        for row in all_rows:
            if (
                row == dep
                or row.endswith("/" + dep)
                or row.rstrip("/").endswith("/" + dep.rstrip("/"))
            ):
                allowed.add(row)
    return allowed


def _emit(
    report: CheckReport, severity: str, check: str, message: str, location: str
) -> None:
    if severity == ERROR:
        report.add_error(check, message, location)
    else:
        report.add_warning(check, message, location)
