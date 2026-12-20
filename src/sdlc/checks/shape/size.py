"""File line/byte size, line width, function length, requirement density, and spec limits."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

import ast
import collections
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from sdlc.artifacts.symbols import ParsedFileSymbols
from sdlc.checks.finding import CheckReport
from sdlc.checks.shape.exempt import find_shape_exemption
from sdlc.checks.shape.files import count_lines
from sdlc.checks.shape.report import emit, get_allow_fix


def check_file_sizes(
    root: Path,
    scanned: List[Tuple[str, str]],
    lines_cfg: Any,
    severity: str,
    report: CheckReport,
) -> None:
    """Report source/test files over their line caps, and lines over `max_line_length`."""
    if not getattr(lines_cfg, "enabled", True):
        return
    src_limit = getattr(lines_cfg, "max_file_lines", None)
    test_limit = getattr(lines_cfg, "max_test_file_lines", src_limit)
    exclude_doc = getattr(lines_cfg, "exclude_module_docstring", False)
    col_limit = getattr(lines_cfg, "max_line_length", None)
    allow = getattr(lines_cfg, "allow", {})
    for relative, role in scanned:
        path = root / relative
        limit = test_limit if role == "test" else src_limit
        check_id = "test-file-length" if role == "test" else "file-length"
        if limit is not None:
            _check_one_file_lines(
                path, relative, limit, check_id, exclude_doc, allow, severity, report
            )
        if col_limit is not None:
            _check_one_file_line_widths(
                path, relative, col_limit, allow, severity, report
            )


def check_file_byte_sizes(
    root: Path,
    scanned: List[Tuple[str, str]],
    size_cfg: Any,
    severity: str,
    report: CheckReport,
) -> None:
    """Report source and test files exceeding byte size thresholds."""
    if not getattr(size_cfg, "enabled", True):
        return
    src_bytes = getattr(size_cfg, "max_file_bytes", None)
    test_bytes = getattr(size_cfg, "max_test_file_bytes", src_bytes)
    allow = getattr(size_cfg, "allow", {})
    for relative, role in scanned:
        limit = test_bytes if role == "test" else src_bytes
        if limit is None:
            continue
        try:
            actual = os.path.getsize(root / relative)
        except OSError:
            continue
        if actual <= limit:
            continue
        reason = find_shape_exemption(relative, allow)
        if reason is not None:
            report.add_info(
                "shape-exempt",
                "file-size-bytes suppressed (%d > %d bytes): %s"
                % (actual, limit, reason),
                relative,
            )
            continue
        emit(
            report,
            severity,
            "file-size-bytes",
            "File size is %d bytes (limit %d bytes); split by responsibility."
            % (actual, limit),
            relative,
            get_allow_fix("file_size", relative, "split it by responsibility"),
        )


def check_function_sizes(
    symbols_by_path: Dict[str, ParsedFileSymbols],
    lines_cfg: Any,
    severity: str,
    report: CheckReport,
) -> None:
    """Report functions longer than `max_function_lines`."""
    if not getattr(lines_cfg, "enabled", True):
        return
    limit = getattr(lines_cfg, "max_function_lines", None)
    if limit is None:
        return
    allow = getattr(lines_cfg, "allow", {})
    for relative, parsed in sorted(symbols_by_path.items()):
        reason = find_shape_exemption(relative, allow)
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
                get_allow_fix("lines", relative, "extract focused helpers"),
            )


def check_requirements_per_file(
    tags: List[Any], org_cfg: Any, severity: str, report: CheckReport
) -> None:
    """Report source files that implement more than `max_requirements_per_file` IDs."""
    limit = getattr(org_cfg, "max_requirements_per_file", None)
    if limit is None:
        return
    allow = getattr(org_cfg, "allow", {})
    requirements: Dict[str, Set[Tuple[str, str]]] = collections.defaultdict(set)
    for tag in tags:
        if tag.kind == "IMPLEMENTS" and tag.role == "source" and tag.feature_key:
            requirements[tag.relative_path].add((tag.feature_key, tag.requirement_id))
    for relative, ids in sorted(requirements.items()):
        if len(ids) <= limit:
            continue
        reason = find_shape_exemption(relative, allow)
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
            get_allow_fix("organization", relative, "move some into another file"),
        )


def check_spec_sizes(
    specs_by_slug: Dict[str, Dict[str, Any]],
    org_cfg: Any,
    severity: str,
    report: CheckReport,
    only_feature: Optional[str],
) -> None:
    """Report specs carrying more than `max_requirements_per_spec` active requirements."""
    limit = getattr(org_cfg, "max_requirements_per_spec", None)
    if limit is None:
        return
    allow = getattr(org_cfg, "allow", {})
    for slug, spec in sorted(specs_by_slug.items()):
        if only_feature and slug != only_feature:
            continue
        active = [
            req_id for req_id in spec.get("active_ids", ()) if req_id.startswith("REQ-")
        ]
        if len(active) <= limit:
            continue
        relative = ".sdlc/specs/%s/spec.md" % slug
        reason = find_shape_exemption(relative, allow)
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
            get_allow_fix("organization", relative, "split the spec by capability"),
        )


def _check_one_file_lines(
    path: Path,
    relative: str,
    limit: int,
    check_id: str,
    exclude_doc: bool,
    allow: Dict[str, str],
    severity: str,
    report: CheckReport,
) -> None:
    line_count = (
        _count_lines_without_docstring(path)
        if exclude_doc and relative.endswith(".py")
        else count_lines(path)
    )
    if line_count is None or line_count <= limit:
        return
    reason = find_shape_exemption(relative, allow)
    if reason is not None:
        report.add_info(
            "shape-exempt",
            "%s suppressed (%d > %d lines): %s" % (check_id, line_count, limit, reason),
            relative,
        )
        return
    emit(
        report,
        severity,
        check_id,
        "File has %d lines (limit %d); split by responsibility." % (line_count, limit),
        relative,
        get_allow_fix("lines", relative, "split it by responsibility"),
    )


def _check_one_file_line_widths(
    path: Path,
    relative: str,
    col_limit: int,
    allow: Dict[str, str],
    severity: str,
    report: CheckReport,
) -> None:
    if find_shape_exemption(relative, allow) is not None:
        return
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return
    over = [
        (idx + 1, len(line)) for idx, line in enumerate(lines) if len(line) > col_limit
    ]
    if not over:
        return
    first_line, first_len = over[0]
    emit(
        report,
        severity,
        "line-length",
        "%d line(s) exceed %d characters (first at line %d with %d chars)."
        % (len(over), col_limit, first_line, first_len),
        "%s:%d" % (relative, first_line),
        "wrap line %d (and the other %d) at %d characters, or run the formatter"
        % (first_line, len(over) - 1, col_limit),
    )


def _count_lines_without_docstring(path: Path) -> Optional[int]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    lines = text.splitlines()
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return len(lines)
    if not tree.body:
        return len(lines)
    first = tree.body[0]
    if (
        isinstance(first, ast.Expr)
        and isinstance(first.value, ast.Constant)
        and isinstance(first.value.value, str)
        and getattr(first, "end_lineno", None) is not None
    ):
        end = int(first.end_lineno)
        sep = 1 if end < len(lines) and lines[end].strip() == "" else 0
        return max(0, len(lines) - end - sep)
    return len(lines)
