"""File length, function length, requirement density, and spec size limits."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

import collections
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from sdlc.artifacts.symbols import ParsedFileSymbols
from sdlc.checks.finding import CheckReport
from sdlc.checks.shape.exempt import find_shape_exemption
from sdlc.checks.shape.files import count_lines
from sdlc.checks.shape.report import emit
from sdlc.config.schema import ShapeConfig


def check_file_sizes(
    root: Path,
    scanned: List[Tuple[str, str]],
    shape: ShapeConfig,
    severity: str,
    report: CheckReport,
) -> None:
    """Report source and test files longer than `max_file_lines`."""
    limit = shape.max_file_lines
    if limit is None:
        return
    for relative, _ in scanned:
        line_count = count_lines(root / relative)
        if line_count is None or line_count <= limit:
            continue
        reason = find_shape_exemption(relative, shape.allow)
        if reason is not None:
            report.add_info(
                "shape-exempt",
                "file-length suppressed (%d > %d lines): %s"
                % (line_count, limit, reason),
                relative,
            )
            continue
        emit(
            report,
            severity,
            "file-length",
            "File has %d lines (limit %d); split by responsibility."
            % (line_count, limit),
            relative,
        )


def check_function_sizes(
    symbols_by_path: Dict[str, ParsedFileSymbols],
    shape: ShapeConfig,
    severity: str,
    report: CheckReport,
) -> None:
    """Report functions longer than `max_function_lines`."""
    limit = shape.max_function_lines
    if limit is None:
        return
    for relative, parsed in sorted(symbols_by_path.items()):
        reason = find_shape_exemption(relative, shape.allow)
        for symbol in parsed.functions:
            length = symbol.get_line_count()
            if length <= limit:
                continue
            location = "%s:%d" % (relative, symbol.start_line)
            if reason is not None:
                report.add_info(
                    "shape-exempt",
                    "function-length suppressed (%s=%d > %d): %s"
                    % (symbol.name, length, limit, reason),
                    location,
                )
                continue
            label = (
                "%s.%s" % (symbol.owner, symbol.name) if symbol.owner else symbol.name
            )
            emit(
                report,
                severity,
                "function-length",
                "Function '%s' has %d lines (limit %d); extract focused helpers."
                % (label, length, limit),
                location,
            )


def check_requirements_per_file(
    tags: List[Any], shape: ShapeConfig, severity: str, report: CheckReport
) -> None:
    """Report source files that implement more than `max_requirements_per_file` IDs."""
    limit = shape.max_requirements_per_file
    if limit is None:
        return
    requirements: Dict[str, Set[Tuple[str, str]]] = collections.defaultdict(set)
    for tag in tags:
        if tag.kind == "IMPLEMENTS" and tag.role == "source" and tag.feature_key:
            requirements[tag.relative_path].add((tag.feature_key, tag.requirement_id))
    for relative, ids in sorted(requirements.items()):
        if len(ids) <= limit:
            continue
        reason = find_shape_exemption(relative, shape.allow)
        if reason is not None:
            report.add_info(
                "shape-exempt",
                "file-requirements suppressed (%d > %d IDs): %s"
                % (len(ids), limit, reason),
                relative,
            )
            continue
        emit(
            report,
            severity,
            "file-requirements",
            "Source file implements %d distinct requirements (limit %d)."
            % (len(ids), limit),
            relative,
        )


def check_spec_sizes(
    specs_by_slug: Dict[str, Dict[str, Any]],
    shape: ShapeConfig,
    severity: str,
    report: CheckReport,
    only_feature: Optional[str],
) -> None:
    """Report specs carrying more than `max_requirements_per_spec` active requirements."""
    limit = shape.max_requirements_per_spec
    if limit is None:
        return
    for slug, spec in sorted(specs_by_slug.items()):
        if only_feature and slug != only_feature:
            continue
        active = [
            req_id for req_id in spec.get("active_ids", ()) if req_id.startswith("REQ-")
        ]
        if len(active) <= limit:
            continue
        relative = ".sdlc/specs/%s/spec.md" % slug
        reason = find_shape_exemption(relative, shape.allow)
        if reason is not None:
            report.add_info(
                "shape-exempt",
                "spec-size suppressed (%d > %d REQs): %s"
                % (len(active), limit, reason),
                relative,
            )
            continue
        emit(
            report,
            severity,
            "spec-size",
            "Spec defines %d active requirements (limit %d); split by capability."
            % (len(active), limit),
            relative,
        )
