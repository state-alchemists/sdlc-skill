"""Multi-language over-commenting GATE: narrator/restating comments & comment density."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:NFR-001, GARDEN:REQ-006

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional, Set, Tuple

from sdlc.checks.finding import CheckReport, ERROR, WARNING
from sdlc.checks.shape import find_shape_exemption
from sdlc.checks.shape.report import emit
from sdlc.config.schema import EngineConfig
from sdlc.traceability.files import is_inside_string_literal

SINGLE_LINE_COMMENT_RE = re.compile(r"^\s*(?:#|//)\s*(.+?)\s*$")
EXEMPT_COMMENT_RE = re.compile(
    r"^(?:SPEC:|IMPLEMENTS:|COVERS:|@sdlc(?:-adr)?\b|!|-\*-|coding[:=]|"
    r"noqa\b|type:\s*ignore|pylint:|pyright:|mypy:|ruff:|lazy:|"
    r"eslint-disable|@ts-|nolint|go:generate|go:build|copyright\b|license\b|"
    r"spdx-license-identifier|pragma:)",
    re.IGNORECASE,
)
NARRATOR_COMMENT_RE = re.compile(
    r"^(?:increment|decrement|return|returns|returning|set|sets|setting|"
    r"get|gets|getting|loop|loops|looping|iterate|iterates|iterating|"
    r"initiali[sz]e|initiali[sz]es|create|creates|check\s+if|checks\s+if|"
    r"assign|assigns|call|calls|import|imports|define|defines)\b",
    re.IGNORECASE,
)
WORD_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
STOPWORDS = frozenset(
    {
        "the",
        "a",
        "an",
        "to",
        "of",
        "in",
        "on",
        "for",
        "with",
        "from",
        "by",
        "is",
        "are",
        "be",
        "if",
        "it",
        "this",
        "that",
        "and",
        "or",
        "as",
        "at",
        "def",
        "return",
        "const",
        "let",
        "var",
        "func",
        "function",
        "true",
        "false",
        "none",
        "null",
        "self",
        "cls",
        "new",
    }
)
MIN_CODE_LINES_FOR_RATIO = 25

EXCUSE_PHRASE_PATTERN = re.compile(
    r"\b(?:for\s+now|temporarily|temporary|workaround|should\s+be\s+fine|"
    r"probably(?:\s+fine)?|in\s+theory)\b",
    re.IGNORECASE,
)


def check_over_commenting(
    root: Path,
    engine_config: EngineConfig,
    source_files: List[str],
    report: CheckReport,
) -> None:
    """Flag restating narrator comments and excessive non-tag comment density."""
    shape = engine_config.shape
    if not shape.enabled or (
        not shape.check_restating_comments and shape.max_comment_ratio is None
    ):
        return
    severity = ERROR if shape.severity == "error" else WARNING
    for rel in source_files:
        reason = find_shape_exemption(rel, shape.allow)
        try:
            lines = (
                (root / rel).read_text(encoding="utf-8", errors="replace").splitlines()
            )
        except OSError:
            continue
        restating_hits, comment_lines, code_lines = scan_comment_lines(lines)
        if shape.check_restating_comments and restating_hits:
            _report_restating(rel, restating_hits, reason, severity, report)
        if (
            shape.max_comment_ratio is not None
            and code_lines >= MIN_CODE_LINES_FOR_RATIO
        ):
            _report_density(
                rel,
                comment_lines,
                code_lines,
                shape.max_comment_ratio,
                reason,
                severity,
                report,
            )


def scan_comment_lines(lines: List[str]) -> Tuple[List[Tuple[int, str]], int, int]:
    """Return `(restating_hits, non_tag_comment_count, code_line_count)`."""
    restating: List[Tuple[int, str]] = []
    comment_count = 0
    code_count = 0
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        match = SINGLE_LINE_COMMENT_RE.match(line)
        if not match:
            code_count += 1
            continue
        body = match.group(1).strip()
        if not body or EXEMPT_COMMENT_RE.match(body):
            continue
        comment_count += 1
        next_code = _find_next_code_line(lines, idx + 1)
        if next_code and _is_restating_comment(body, next_code):
            restating.append((idx + 1, body))
    return restating, comment_count, code_count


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
    """Return `(line_number, phrase)` for line or block comments with an excuse."""
    hits = _find_line_excuse_comments(lines)
    hits.extend(_find_block_excuse_comments(lines))
    return sorted(hits)


def _find_line_excuse_comments(lines: List[str]) -> List[Tuple[int, str]]:
    """Return excuse hits from `#` and `//` comments."""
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


def _find_block_excuse_comments(lines: List[str]) -> List[Tuple[int, str]]:
    """Return excuse hits from C-style `/* ... */` comments, including multi-line."""
    hits: List[Tuple[int, str]] = []
    text = "\n".join(lines)
    offset = 0
    while True:
        start = text.find("/*", offset)
        if start == -1:
            break
        line_start = text.rfind("\n", 0, start) + 1
        line_end = text.find("\n", start)
        line_text = text[line_start : len(text) if line_end == -1 else line_end]
        if is_inside_string_literal(line_text, start - line_start):
            offset = start + 2
            continue
        end = text.find("*/", start + 2)
        if end == -1:
            break
        excuse = EXCUSE_PHRASE_PATTERN.search(text[start + 2 : end])
        if excuse:
            hits.append((text.count("\n", 0, start) + 1, excuse.group(0)))
        offset = end + 2
    return hits


def _report_restating(
    rel: str,
    restating_hits: List[Tuple[int, str]],
    reason: Optional[str],
    severity: str,
    report: CheckReport,
) -> None:
    if reason is not None:
        report.add_info(
            "shape-exempt",
            "comment-restating suppressed (%d hit(s)): %s"
            % (len(restating_hits), reason),
            rel,
        )
        return
    for lineno, text in restating_hits:
        _emit(
            report,
            severity,
            "comment-restating",
            "Comment restates the code ('%s'); explain why or delete it." % text[:60],
            "%s:%d" % (rel, lineno),
        )


def _report_density(
    rel: str,
    comment_lines: int,
    code_lines: int,
    limit: float,
    reason: Optional[str],
    severity: str,
    report: CheckReport,
) -> None:
    ratio = comment_lines / float(code_lines)
    if ratio <= limit:
        return
    if reason is not None:
        report.add_info(
            "shape-exempt",
            "comment-density suppressed (%.0f%% > %.0f%%): %s"
            % (ratio * 100, limit * 100, reason),
            rel,
        )
        return
    _emit(
        report,
        severity,
        "comment-density",
        "Non-tag comment ratio is %.0f%% (%d comments / %d code lines, limit %.0f%%)."
        % (ratio * 100, comment_lines, code_lines, limit * 100),
        rel,
    )


def _find_next_code_line(lines: List[str], start: int) -> str:
    for idx in range(start, min(start + 2, len(lines))):
        stripped = lines[idx].strip()
        if stripped and not SINGLE_LINE_COMMENT_RE.match(lines[idx]):
            return stripped
    return ""


def _is_restating_comment(comment_body: str, next_code: str) -> bool:
    if NARRATOR_COMMENT_RE.match(comment_body):
        return True
    comment_tokens = _extract_meaningful_tokens(comment_body)
    if len(comment_tokens) < 3:
        return False
    code_tokens = _extract_meaningful_tokens(next_code)
    if not code_tokens:
        return False
    overlap = len(comment_tokens & code_tokens) / float(len(comment_tokens))
    return overlap >= 0.7


def _extract_meaningful_tokens(text: str) -> Set[str]:
    tokens: Set[str] = set()
    for raw in WORD_TOKEN_RE.findall(text):
        for part in re.sub(r"([a-z])([A-Z])", r"\1_\2", raw).lower().split("_"):
            if len(part) >= 2 and part not in STOPWORDS:
                tokens.add(part)
    return tokens


def _emit(
    report: CheckReport, severity: str, check: str, message: str, location: str
) -> None:
    if severity == ERROR:
        report.add_error(check, message, location)
    else:
        report.add_warning(check, message, location)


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
