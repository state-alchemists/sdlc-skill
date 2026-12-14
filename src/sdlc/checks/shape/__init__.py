"""Deterministic code-shape gates: one module per rule family."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-004

from sdlc.checks.shape.exempt import find_shape_exemption
from sdlc.checks.shape.files import (
    collect_project_files,
    filter_scanned_files,
    get_changed_files,
    is_matching_scope_pattern,
    list_untracked_files,
    resolve_changed_files,
)
from sdlc.checks.shape.gate import check_code_shape
from sdlc.checks.shape.layout import check_declared_layouts

__all__ = [
    "check_code_shape",
    "check_declared_layouts",
    "collect_project_files",
    "filter_scanned_files",
    "find_shape_exemption",
    "get_changed_files",
    "is_matching_scope_pattern",
    "list_untracked_files",
    "resolve_changed_files",
]
