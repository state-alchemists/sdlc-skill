"""Excuse phrases in real comments: the correction a weed replaces."""

# SPEC: .sdlc/specs/garden/spec.md
# IMPLEMENTS: GARDEN:REQ-006

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Tuple

from sdlc.checks.comments import EXEMPT_COMMENT_RE, SINGLE_LINE_COMMENT_RE
from sdlc.checks.finding import CheckReport, ERROR
from sdlc.checks.shape import find_shape_exemption
from sdlc.checks.shape.report import emit
from sdlc.config.schema import EngineConfig

EXCUSE_PHRASE_PATTERN = re.compile(
    r"\b(?:for\s+now|temporarily|temporary|workaround|should\s+be\s+fine|"
    r"probably(?:\s+fine)?|in\s+theory)\b",
    re.IGNORECASE,
)


def check_excuse_comments(
    root: Path,
    engine_config: EngineConfig,
    source_files: List[str],
    report: CheckReport,
) -> None:
    """Flag a comment that excuses the code instead of explaining a constraint."""
    shape = engine_config.shape
    if not shape.enabled or not shape.check_excuse_comments:
        return
    severity = ERROR if shape.severity == "error" else "warning"
    for relative in source_files:
        hits = find_excuse_comments(_read_lines(root, relative))
        if not hits:
            continue
        reason = find_shape_exemption(relative, shape.allow)
        if reason is not None:
            report.add_info(
                "shape-exempt",
                "comment-excuse suppressed (%d hit(s)): %s" % (len(hits), reason),
                relative,
            )
            continue
        for line_number, phrase in hits:
            emit(
                report,
                severity,
                "comment-excuse",
                "Comment excuses the code ('%s'); fix the root cause or record it "
                "with `sdlc weed add`." % phrase,
                "%s:%d" % (relative, line_number),
            )


def find_excuse_comments(lines: List[str]) -> List[Tuple[int, str]]:
    """Return `(line_number, phrase)` for each comment that contains an excuse."""
    hits: List[Tuple[int, str]] = []
    for index, line in enumerate(lines):
        match = SINGLE_LINE_COMMENT_RE.match(line)
        if not match:
            continue
        body = match.group(1).strip()
        if not body or EXEMPT_COMMENT_RE.match(body):
            continue
        excuse = EXCUSE_PHRASE_PATTERN.search(body)
        if excuse:
            hits.append((index + 1, excuse.group(0)))
    return hits


def _read_lines(root: Path, relative: str) -> List[str]:
    """Return the file's lines, or none when it cannot be read."""
    try:
        return (
            (Path(root) / relative)
            .read_text(encoding="utf-8", errors="replace")
            .splitlines()
        )
    except OSError:
        return []
