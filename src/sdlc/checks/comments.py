"""Multi-language over-commenting GATE: narrator/restating comments & comment density."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:NFR-001, GARDEN:REQ-006

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from sdlc.checks.finding import CheckReport, get_finding_severity
from sdlc.checks.opinions.comment_scan import (
    extract_python_comment_lines,
    find_block_excuse_comments,
)
from sdlc.checks.shape import find_shape_exemption
from sdlc.checks.shape.report import emit, get_allow_fix
from sdlc.config.schema import EngineConfig

SINGLE_LINE_COMMENT_RE = re.compile(r"^\s*(?:#|//|--)\s*(.+?)\s*$")
RUSTDOC_LINE_RE = re.compile(r"^\s*//[/!]")
EXEMPT_COMMENT_RE = re.compile(
    r"^(?:SPEC:|IMPLEMENTS:|COVERS:|@sdlc(?:-adr)?\b|!|-\*-|coding[:=]|"
    r"noqa\b|type:\s*ignore|pylint:|pyright:|mypy:|ruff:|lazy:|"
    r"eslint-disable|@ts-|nolint|go:generate|go:build|copyright\b|license\b|"
    r"spdx-license-identifier|pragma:|safety:|fmt:|isort:|black:|cspell:|noinspection)",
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
    "the a an to of in on for with from by is are be if it this that and or as at "
    "def return const let var func function true false none null self cls new".split()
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
    cfg = engine_config.opinions.comments
    if not cfg.enabled or (
        not cfg.check_restating_comments and cfg.max_comment_ratio is None
    ):
        return
    severity = get_finding_severity(cfg.severity)
    for rel in source_files:
        reason = find_shape_exemption(rel, cfg.allow)
        lines = _read_lines(root, rel)
        if not lines:
            continue
        restating_hits, comment_lines, code_lines = scan_comment_lines(
            lines, is_python=rel.endswith(".py")
        )
        if cfg.check_restating_comments and restating_hits:
            _report_restating(rel, restating_hits, reason, severity, report)
        if cfg.max_comment_ratio is not None and code_lines >= MIN_CODE_LINES_FOR_RATIO:
            _report_density(
                rel,
                comment_lines,
                code_lines,
                cfg.max_comment_ratio,
                reason,
                severity,
                report,
            )


def scan_comment_lines(
    lines: List[str], is_python: bool = False
) -> Tuple[List[Tuple[int, str]], int, int]:
    """Return `(restating_hits, non_tag_comment_count, code_line_count)`."""
    if is_python:
        py_comments = extract_python_comment_lines(lines)
        if py_comments is not None:
            return _scan_python_comments(lines, py_comments)
    restating: List[Tuple[int, str]] = []
    comment_count = 0
    code_count = 0
    for idx, line in enumerate(lines):
        if not line.strip() or RUSTDOC_LINE_RE.match(line):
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
    cfg = engine_config.opinions.comments
    if not cfg.enabled or not cfg.check_excuse_comments:
        return
    severity = get_finding_severity(cfg.severity)
    for relative in source_files:
        hits = find_excuse_comments(
            _read_lines(root, relative), is_python=relative.endswith(".py")
        )
        if not hits:
            continue
        reason = find_shape_exemption(relative, cfg.allow)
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
                "fix the code the comment apologises for, or record it with "
                "`sdlc weed add`, then delete the comment",
            )


def find_excuse_comments(
    lines: List[str], is_python: bool = False
) -> List[Tuple[int, str]]:
    """Return `(line_number, phrase)` for line or block comments with an excuse."""
    if is_python:
        py_comments = extract_python_comment_lines(lines)
        if py_comments is not None:
            return _find_python_excuse_comments(py_comments)
    hits = _find_line_excuse_comments(lines)
    hits.extend(find_block_excuse_comments(lines, EXCUSE_PHRASE_PATTERN))
    return sorted(hits)


def _scan_python_comments(
    lines: List[str], py_comments: Dict[int, str]
) -> Tuple[List[Tuple[int, str]], int, int]:
    restating: List[Tuple[int, str]] = []
    comment_count = 0
    code_count = 0
    for idx, line in enumerate(lines):
        lineno = idx + 1
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#") and lineno in py_comments:
            body = py_comments[lineno]
            if not body or EXEMPT_COMMENT_RE.match(body):
                continue
            comment_count += 1
            next_code = _find_next_code_line(lines, idx + 1)
            if next_code and _is_restating_comment(body, next_code):
                restating.append((lineno, body))
        else:
            code_count += 1
    return restating, comment_count, code_count


def _find_python_excuse_comments(py_comments: Dict[int, str]) -> List[Tuple[int, str]]:
    hits: List[Tuple[int, str]] = []
    for lineno, body in sorted(py_comments.items()):
        if body and not EXEMPT_COMMENT_RE.match(body):
            excuse = EXCUSE_PHRASE_PATTERN.search(body)
            if excuse:
                hits.append((lineno, excuse.group(0)))
    return hits


def _find_line_excuse_comments(lines: List[str]) -> List[Tuple[int, str]]:
    hits: List[Tuple[int, str]] = []
    for index, line in enumerate(lines):
        if RUSTDOC_LINE_RE.match(line):
            continue
        match = SINGLE_LINE_COMMENT_RE.match(line)
        if not match:
            continue
        body = match.group(1).strip()
        if body and not EXEMPT_COMMENT_RE.match(body):
            excuse = EXCUSE_PHRASE_PATTERN.search(body)
            if excuse:
                hits.append((index + 1, excuse.group(0)))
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
        emit(
            report,
            severity,
            "comment-restating",
            "Comment restates the code ('%s'); explain why or delete it." % text[:60],
            "%s:%d" % (rel, lineno),
            "delete the comment, or rewrite it to say why the code does it",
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
    emit(
        report,
        severity,
        "comment-density",
        "Non-tag comment ratio is %.0f%% (%d comments / %d code lines, limit %.0f%%)."
        % (ratio * 100, comment_lines, code_lines, limit * 100),
        rel,
        get_allow_fix("comments", rel, "delete comments that restate the code"),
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
    return (len(comment_tokens & code_tokens) / float(len(comment_tokens))) >= 0.7


def _extract_meaningful_tokens(text: str) -> Set[str]:
    tokens: Set[str] = set()
    for raw in WORD_TOKEN_RE.findall(text):
        for part in re.sub(r"([a-z])([A-Z])", r"\1_\2", raw).lower().split("_"):
            if len(part) >= 2 and part not in STOPWORDS:
                tokens.add(part)
    return tokens


def _read_lines(root: Path, relative: str) -> List[str]:
    try:
        return (
            (Path(root) / relative)
            .read_text(encoding="utf-8", errors="replace")
            .splitlines()
        )
    except OSError:
        return []
