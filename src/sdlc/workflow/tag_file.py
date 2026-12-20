"""`sdlc tag`: read the project's facts, then write or merge one traceability header."""

# SPEC: .sdlc/specs/sdlc-tag/spec.md
# IMPLEMENTS: TAG:REQ-001, TAG:REQ-006, TAG:REQ-007, TAG:REQ-008, TAG:REQ-009

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sdlc.artifacts.id_ranges import get_range_ids
from sdlc.artifacts.tag_header import (
    DEFAULT_WIDTH,
    CommentSyntax,
    TagHeaderError,
    apply_tag_header,
    get_refusal_for_extension,
)
from sdlc.checks.finding import CheckReport
from sdlc.checks.traceability import run_traceability_check
from sdlc.config.loader import load_engine_config
from sdlc.traceability.base import (
    LINE_COMMENT_LEADERS_BY_EXTENSION,
    BLOCK_COMMENT_PAIRS_BY_EXTENSION,
    ROLE_DOC,
    ROLE_TEST,
    SKIPPED_EXTENSIONS,
)
from sdlc.traceability.files import get_comment_lines, get_comment_syntax, get_file_role
from sdlc.traceability.tags import get_valid_tag_targets, parse_traceability_tags

Outcome = Tuple[bool, str, Dict[str, Any]]
ID_ARGUMENT_PATTERN = re.compile(
    r"^(?:([A-Z][A-Z0-9_-]*):)?([A-Z][A-Z0-9]*-[A-Z]?\d+)(?:\.\.(\S*))?$"
)
BLOCK_ONLY_EXTENSIONS = {".css", ".scss", ".less", ".styl"}
SCRIPT_EXTENSIONS = {".vue", ".svelte", ".astro"}
AMBIGUOUS_EXTENSIONS = {".m", ".h", ".pl", ".t", ".sc", ".res"}
KIND_BY_ROLE = {"implements": "IMPLEMENTS", "covers": "COVERS"}


def write_file_header(
    root: Path,
    file_argument: str,
    id_arguments: List[str],
    role: Optional[str] = None,
    dry_run: bool = False,
) -> Outcome:
    """Write, merge or preview one header; refuse, writing nothing, when unsafe."""
    engine_config, _ = load_engine_config(root)
    context = run_traceability_check(root, CheckReport(), raw_config=engine_config.raw)
    config = context.validator_config
    path = Path(file_argument)
    path = (path if path.is_absolute() else Path.cwd() / path).resolve()
    try:
        relative = path.relative_to(root.resolve()).as_posix()
    except ValueError:
        return _fail("%s is outside the project." % file_argument)
    extension = os.path.splitext(relative)[1].lower()
    problem = _find_file_problem(path, relative, extension, config)
    if problem:
        return _fail(problem)
    ids, problem = _resolve_ids(
        id_arguments, get_valid_tag_targets(context.specs_by_slug)
    )
    if problem:
        return _fail(problem)
    syntax = _get_syntax(extension, config)
    if isinstance(syntax, str):
        return _fail(syntax)
    file_role = get_file_role(relative, config)
    kind = KIND_BY_ROLE.get(role or "") or (
        "COVERS" if file_role == ROLE_TEST else "IMPLEMENTS"
    )
    width = engine_config.opinions.lines.max_line_length or DEFAULT_WIDTH
    return _write_header(
        path,
        relative,
        extension,
        config,
        (kind, ids, syntax, width, file_role),
        dry_run,
    )


def _find_file_problem(
    path: Path, relative: str, extension: str, config
) -> Optional[str]:
    if not path.is_file():
        return "%s is not a file." % relative
    refusal = get_refusal_for_extension(extension)
    if refusal or extension in SKIPPED_EXTENSIONS:
        return (
            refusal or "%s is a binary format and cannot carry a comment." % extension
        )
    if get_file_role(relative, config) == ROLE_DOC:
        return "%s is documentation: the validator never scans it for tags." % relative
    return None


def _resolve_ids(
    arguments: List[str], valid_targets
) -> Tuple[List[str], Optional[str]]:
    """Expand ranges and key each ID; return `(ids, problem)`."""
    ids: List[str] = []
    undefined: List[str] = []
    for argument in arguments:
        match = ID_ARGUMENT_PATTERN.match(argument)
        spread = match and (
            get_range_ids(match.group(2), match.group(3))
            if match.group(3) is not None
            else [match.group(2)]
        )
        if not match or spread is None:
            return [], "%s is not an ID or a valid range (KEY:REQ-001..005)." % argument
        for bare in spread:
            keys = sorted(k for k, known in valid_targets if known == bare)
            key = match.group(1) or (keys[0] if len(keys) == 1 else "")
            if (key, bare) in valid_targets:
                ids.append("%s:%s" % (key, bare))
            elif not match.group(1) and len(keys) > 1:
                undefined.append(
                    "%s (defined by %s; write KEY:%s)" % (bare, ", ".join(keys), bare)
                )
            else:
                undefined.append("%s:%s" % (key, bare) if key else bare)
    if undefined:
        return [], "No spec defines: %s." % ", ".join(undefined)
    return list(dict.fromkeys(ids)), None


def _get_syntax(extension: str, config) -> Any:
    """Return the CommentSyntax to write with, or a refusal message."""
    declared = config["comments"].get(extension)
    known = (
        declared
        or extension in LINE_COMMENT_LEADERS_BY_EXTENSION
        or extension in BLOCK_COMMENT_PAIRS_BY_EXTENSION
    )
    if not known or (extension in AMBIGUOUS_EXTENSIONS and not declared):
        return (
            "The comment syntax of '%s' files is not declared; add it under "
            "comments in .sdlc/config.json." % extension
        )
    leaders, pairs = get_comment_syntax(extension, config)
    if extension in SCRIPT_EXTENSIONS:
        return CommentSyntax(line="//")
    if leaders and extension not in BLOCK_ONLY_EXTENSIONS:
        return CommentSyntax(line=leaders[0])
    return CommentSyntax(block=tuple(pairs[0]))


def _write_header(path, relative, extension, config, plan, dry_run) -> Outcome:
    kind, ids, syntax, width, file_role = plan
    try:
        text = path.read_bytes().decode("utf-8")
        comment_lines = get_comment_lines(text, extension, config)
        result = apply_tag_header(
            text, kind, ids, syntax, comment_lines, extension, width
        )
    except UnicodeDecodeError:
        return _fail("%s is not UTF-8 text." % relative)
    except TagHeaderError as error:
        return _fail("%s: %s" % (relative, error))
    if not _is_read_back(text, result.text, extension, config, kind, ids):
        return _fail(
            "%s: the validator would not read the new header; nothing written."
            % relative
        )
    shown = "\n".join("  " + line for line in result.header)
    verb = (
        "would write" if dry_run else ("tagged" if result.changed else "already tagged")
    )
    message = "%s %s at line %d:\n%s" % (verb, relative, result.line, shown)
    if kind == "IMPLEMENTS" and file_role == ROLE_TEST:
        message += (
            "\nnote: %s is a test file; sdlc check will report a tag-role ERROR."
            % relative
        )
    if result.changed and not dry_run:
        path.write_bytes(result.text.encode("utf-8"))
    payload = {
        "path": relative,
        "kind": kind,
        "ids": ids,
        "line": result.line,
        "changed": result.changed and not dry_run,
        "dry_run": dry_run,
    }
    return True, message, payload


def _is_read_back(
    before: str, after: str, extension: str, config, kind: str, ids
) -> bool:
    """True when the validator reads every requested and every earlier ID of `kind`."""

    def read(text: str) -> set:
        tags = parse_traceability_tags(text, extension, config)
        return {"%s:%s" % (key, item) if key else item for key, item in tags[kind]}

    return (read(before) | set(ids)) <= read(after)


def _fail(message: str) -> Outcome:
    return False, message, {}
