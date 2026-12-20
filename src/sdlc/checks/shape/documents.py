"""Document length and optional line-citation checks across the project docs."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, List, Set

from sdlc.checks.finding import CheckReport
from sdlc.checks.shape.exempt import find_shape_exemption
from sdlc.checks.shape.files import count_lines, to_relative
from sdlc.checks.shape.report import emit, get_allow_fix
from sdlc.scan_scope import remove_nested_checkouts

ROOT_DOCS = ("README.md", "AGENTS.md")
EXCLUDED_DOC_FILENAMES = frozenset({"CONVENTIONS.md", "ANNOTATION.md"})
LINE_CITATION_RE = re.compile(r"`([A-Za-z0-9_./-]+\.[A-Za-z0-9]{1,6}:\d+(?:-\d+)?)`")
FENCE_RE = re.compile(r"^\s*```")


def check_document_sizes(
    root: Path, docs_root: str, lines_cfg: Any, severity: str, report: CheckReport
) -> None:
    """Report documents over their length limit, and optional line citations.

    A spec carries its own test plan, so it answers to `max_spec_lines`; every
    other document answers to `max_document_lines`.
    """
    document_limit = getattr(lines_cfg, "max_document_lines", None)
    spec_limit = getattr(lines_cfg, "max_spec_lines", document_limit)
    forbid_citations = getattr(lines_cfg, "forbid_line_citations_in_docs", False)
    allow = getattr(lines_cfg, "allow", {})
    if document_limit is None and spec_limit is None and not forbid_citations:
        return
    for relative in _collect_document_paths(root, docs_root):
        reason = find_shape_exemption(relative, allow)
        is_spec = _is_spec_document(relative)
        limit = spec_limit if is_spec else document_limit
        if limit is not None:
            _check_one_document_length(
                root, relative, limit, reason, severity, report, is_spec
            )
        if forbid_citations and reason is None:
            _check_doc_line_citations(root, relative, severity, report)


def _is_spec_document(relative: str) -> bool:
    """True for `.sdlc/specs/<slug>/spec.md`; deltas and reports are documents."""
    return relative.startswith(".sdlc/specs/") and relative.endswith("/spec.md")


def _check_one_document_length(
    root: Path,
    relative: str,
    limit: int,
    reason: Any,
    severity: str,
    report: CheckReport,
    is_spec: bool = False,
) -> None:
    line_count = count_lines(root / relative)
    if line_count is None or line_count <= limit:
        return
    if reason is not None:
        report.add_info(
            "shape-exempt",
            "doc-length suppressed (%d > %d lines): %s" % (line_count, limit, reason),
            relative,
        )
        return
    emit(
        report,
        severity,
        "doc-length",
        "%s has %d lines (limit %d)."
        % ("Spec" if is_spec else "Document", line_count, limit),
        relative,
        get_allow_fix("lines", relative, "split the document by topic"),
    )


def _check_doc_line_citations(
    root: Path, relative: str, severity: str, report: CheckReport
) -> None:
    try:
        lines = (
            (root / relative).read_text(encoding="utf-8", errors="replace").splitlines()
        )
    except OSError:
        return
    fenced = False
    for number, line in enumerate(lines, start=1):
        if FENCE_RE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        for match in LINE_CITATION_RE.finditer(line):
            emit(
                report,
                severity,
                "doc-line-citation",
                "Document cites a line number ('%s'); cite a symbol name instead so it does not drift."
                % match.group(1),
                "%s:%d" % (relative, number),
                "replace '%s' on line %d with the name of the symbol it points to"
                % (match.group(1), number),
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
            candidates.extend(_find_markdown_files(folder))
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


def _find_markdown_files(folder: Path) -> List[Path]:
    """Return every `.md` file below `folder`, skipping nested checkouts."""
    found: List[Path] = []
    for current, dirnames, filenames in os.walk(str(folder)):
        dirnames[:] = remove_nested_checkouts(current, dirnames)
        found.extend(Path(current) / name for name in filenames if name.endswith(".md"))
    return sorted(found)
