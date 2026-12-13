"""Document length across the SDLC artifact tree."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

from pathlib import Path
from typing import List, Set

from sdlc.checks.finding import CheckReport
from sdlc.checks.shape.exempt import find_shape_exemption
from sdlc.checks.shape.files import count_lines, to_relative
from sdlc.checks.shape.report import emit
from sdlc.config.schema import ShapeConfig

ROOT_DOCS = ("README.md", "AGENTS.md")
EXCLUDED_DOC_FILENAMES = frozenset({"CONVENTIONS.md", "ANNOTATION.md"})


def check_document_sizes(
    root: Path, docs_root: str, shape: ShapeConfig, severity: str, report: CheckReport
) -> None:
    """Report SDLC documents longer than `max_document_lines`."""
    limit = shape.max_document_lines
    if limit is None:
        return
    for relative in _collect_document_paths(root, docs_root):
        line_count = count_lines(root / relative)
        if line_count is None or line_count <= limit:
            continue
        reason = find_shape_exemption(relative, shape.allow)
        if reason is not None:
            report.add_info(
                "shape-exempt",
                "doc-length suppressed (%d > %d lines): %s"
                % (line_count, limit, reason),
                relative,
            )
            continue
        emit(
            report,
            severity,
            "doc-length",
            "Document has %d lines (limit %d)." % (line_count, limit),
            relative,
        )


def _collect_document_paths(root: Path, docs_root: str) -> List[str]:
    candidates: List[Path] = [
        root / name for name in ROOT_DOCS if (root / name).is_file()
    ]
    for folder in (
        root / ".sdlc" / "specs",
        root / ".sdlc" / "requirements",
        root / ".sdlc" / "reviews",
        root / docs_root,
    ):
        if folder.is_dir():
            candidates.extend(sorted(folder.rglob("*.md")))
    seen: Set[str] = set()
    paths: List[str] = []
    for path in candidates:
        if path.name in EXCLUDED_DOC_FILENAMES or "templates" in path.parts:
            continue
        relative = to_relative(root, path)
        if relative not in seen:
            seen.add(relative)
            paths.append(relative)
    return paths
