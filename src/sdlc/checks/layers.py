"""Multi-language dependency-direction (config layers or spec Code Layout) & import-cycle GATE."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-004, CLI:NFR-001

from __future__ import annotations

import collections
import fnmatch
import os
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from sdlc.artifacts.layout import get_code_layout_dependencies
from sdlc.artifacts.symbols import ParsedFileSymbols
from sdlc.checks.finding import CheckReport, get_finding_severity
from sdlc.checks.opinions.import_resolve import (
    build_module_index,
    resolve_internal_imports,
)
from sdlc.checks.shape import find_shape_exemption
from sdlc.checks.shape.report import emit, get_allow_fix
from sdlc.checks.traceability import TraceabilityContext
from sdlc.config.schema import EngineConfig, LayerRuleConfig


def check_architecture_layers(
    root: Path,
    engine_config: EngineConfig,
    context: TraceabilityContext,
    source_files: List[str],
    symbols_by_path: Dict[str, ParsedFileSymbols],
    report: CheckReport,
    only_feature: Optional[str] = None,
    scope_files: Optional[Set[str]] = None,
) -> None:
    """Enforce declared config/spec layer dependencies and detect import cycles."""
    org = engine_config.opinions.organization
    if not org.enabled or not (
        org.enforce_layout_dependencies or org.check_import_cycles or org.layers
    ):
        return
    severity = get_finding_severity(org.severity)
    graph = build_internal_import_graph(source_files, symbols_by_path)
    if org.check_import_cycles:
        _report_import_cycles(graph, org.allow, scope_files, severity, report)
    if org.layers:
        _report_config_layer_violations(
            org.layers, graph, org.allow, scope_files, severity, report
        )
    if org.enforce_layout_dependencies:
        _report_layout_dependency_violations(
            context, graph, org.allow, scope_files, severity, report, only_feature
        )


def build_internal_import_graph(
    source_files: List[str], symbols_by_path: Dict[str, ParsedFileSymbols]
) -> Dict[str, Set[str]]:
    """Build adjacency map of `source_rel_path -> {imported_internal_rel_paths}`."""
    module_index, dir_files = build_module_index(source_files)
    graph: Dict[str, Set[str]] = {rel: set() for rel in source_files}
    for rel in source_files:
        parsed = symbols_by_path.get(rel)
        if parsed is None:
            continue
        for imp in parsed.imports:
            for resolved in resolve_internal_imports(
                rel, imp, parsed.language, module_index, dir_files
            ):
                if resolved and resolved != rel:
                    graph[rel].add(resolved)
    return graph


def _report_import_cycles(
    graph: Dict[str, Set[str]],
    allow: Dict[str, str],
    scope_files: Optional[Set[str]],
    severity: str,
    report: CheckReport,
) -> None:
    visited: Set[str] = set()
    reported_cycles: Set[Tuple[str, ...]] = set()
    for start in sorted(graph):
        if start not in visited:
            _walk_import_cycles(start, graph, visited, [], set(), reported_cycles)
    for cycle in sorted(reported_cycles):
        if scope_files is not None and not any(node in scope_files for node in cycle):
            continue
        location = cycle[0]
        if find_shape_exemption(location, allow) is not None:
            continue
        chain = " -> ".join(list(cycle) + [cycle[0]])
        emit(
            report,
            severity,
            "import-cycle",
            "Circular internal import detected: %s." % chain,
            location,
            "break the cycle: move what %s shares into a module both can import"
            % cycle[0],
        )


def _report_config_layer_violations(
    layers: Tuple[LayerRuleConfig, ...],
    graph: Dict[str, Set[str]],
    allow: Dict[str, str],
    scope_files: Optional[Set[str]],
    severity: str,
    report: CheckReport,
) -> None:
    allowed_by_name = {
        layer.name: set(layer.depends_on) | {layer.name} for layer in layers
    }
    for src_file, targets in sorted(graph.items()):
        if scope_files is not None and src_file not in scope_files:
            continue
        if find_shape_exemption(src_file, allow) is not None:
            continue
        src_layer = _find_config_layer(src_file, layers)
        if src_layer is None:
            continue
        allowed = allowed_by_name[src_layer]
        for dst_file in sorted(targets):
            dst_layer = _find_config_layer(dst_file, layers)
            if dst_layer is None or dst_layer in allowed:
                continue
            emit(
                report,
                severity,
                "layer-dependency",
                "'%s' (layer %s) imports '%s' (layer %s), which is not in depends_on."
                % (src_file, src_layer, dst_file, dst_layer),
                src_file,
                "remove the import of %s, or add layer %s to the depends_on of "
                "layer %s in opinions.organization.layers"
                % (dst_file, dst_layer, src_layer),
            )


def _report_layout_dependency_violations(
    context: TraceabilityContext,
    graph: Dict[str, Set[str]],
    allow: Dict[str, str],
    scope_files: Optional[Set[str]],
    severity: str,
    report: CheckReport,
    only_feature: Optional[str],
) -> None:
    for slug, spec in sorted(context.specs_by_slug.items()):
        if only_feature and slug != only_feature:
            continue
        try:
            spec_text = Path(spec["path"]).read_text(encoding="utf-8")
        except OSError:
            continue
        deps_by_row = get_code_layout_dependencies(spec_text)
        if len(deps_by_row) < 2:
            continue
        rows = sorted(deps_by_row.keys(), key=len, reverse=True)
        for src_file, targets in sorted(graph.items()):
            if scope_files is not None and src_file not in scope_files:
                continue
            src_row = _find_layout_row(src_file, rows)
            if src_row is None or find_shape_exemption(src_file, allow) is not None:
                continue
            allowed = _resolve_allowed_rows(src_row, deps_by_row[src_row], rows)
            for dst_file in sorted(targets):
                dst_row = _find_layout_row(dst_file, rows)
                if dst_row is None or dst_row == src_row or dst_row in allowed:
                    continue
                emit(
                    report,
                    severity,
                    "layout-dependency",
                    "'%s' (%s) imports '%s' (%s), which is not listed in Code Layout `Depends on`."
                    % (src_file, src_row, dst_file, dst_row),
                    src_file,
                    "add `%s` to the `Depends on` cell of the `%s` row in the spec's "
                    "`## Code Layout`, or remove the import" % (dst_row, src_row),
                )


def _find_config_layer(rel: str, layers: Tuple[LayerRuleConfig, ...]) -> Optional[str]:
    for layer in layers:
        for pattern in layer.paths:
            norm = pattern.replace("\\", "/")
            if norm.endswith("/**") and rel.startswith(norm[:-2]):
                return layer.name
            if norm.endswith("/") and rel.startswith(norm):
                return layer.name
            if fnmatch.fnmatchcase(rel, norm):
                return layer.name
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
            reported.add(cycle[min_idx:] + cycle[:min_idx])
        elif neighbor not in visited:
            _walk_import_cycles(neighbor, graph, visited, stack, on_stack, reported)
    stack.pop()
    on_stack.remove(node)


def _find_layout_row(rel: str, rows_longest_first: List[str]) -> Optional[str]:
    for row in rows_longest_first:
        if (row.endswith("/") and rel.startswith(row)) or rel == row:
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
