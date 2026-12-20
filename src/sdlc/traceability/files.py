"""Classifying a file, and reading only real comments out of it."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: VAL:REQ-012, VAL:REQ-013, VAL:REQ-015, VAL:REQ-021

from __future__ import annotations

import fnmatch
import os
import re

from sdlc.traceability.base import (
    BLOCK_COMMENT_PAIRS_BY_EXTENSION,
    FALLBACK_LINE_COMMENT_LEADERS,
    LINE_COMMENT_LEADERS_BY_EXTENSION,
    ROLE_DOC,
    ROLE_SOURCE,
    ROLE_TEST,
    UNSCANNED_EXTENSIONS,
)
from sdlc.traceability.patterns import (
    CODE_FENCE_PATTERN,
    SKIP_MARKERS_BY_EXTENSION,
    SKIP_MARKER_ESCAPE,
    TEST_PLAN_LIST_ID_PATTERN,
    TEST_PLAN_ROW_ID_PATTERN,
)


def get_file_role(relative_path, config):
    """Classify a scanned file as source, test, or never-scanned.

    ROLE_DOC covers documentation, prose and data; those are never read, so a
    misplaced tag is always "the wrong kind of file", never "unclassifiable".
    """
    posix_path = relative_path.replace(os.sep, "/")
    if os.path.splitext(posix_path)[1].lower() in UNSCANNED_EXTENSIONS:
        return ROLE_DOC
    layout = config["layout"]
    if is_matching_any_glob(posix_path, layout["source_overrides"]):
        return ROLE_SOURCE
    if is_matching_any_glob(posix_path, layout["test_overrides"]):
        return ROLE_TEST
    return ROLE_TEST if is_test_path(posix_path, layout) else ROLE_SOURCE


def is_test_path(posix_path, layout):
    """True when a path names a test by directory, path fragment, or filename stem."""
    directory_names = set(posix_path.split("/")[:-1])
    if directory_names & set(layout["test_directory_names"]):
        return True
    if any(fragment in posix_path for fragment in layout["test_path_fragments"]):
        return True
    stem = posix_path.rsplit("/", 1)[-1]
    if "." in stem:
        stem = stem.rsplit(".", 1)[0]
    return any(
        fnmatch.fnmatch(stem, pattern) for pattern in layout["test_stem_patterns"]
    )


def is_matching_any_glob(posix_path, patterns):
    """True when the path matches any of the globs, by full path or by name."""
    base_name = posix_path.rsplit("/", 1)[-1]
    return any(
        fnmatch.fnmatch(posix_path, pattern) or fnmatch.fnmatch(base_name, pattern)
        for pattern in patterns
    )


def scan_code_fences(text):
    """Return (text with fences blanked, line number of an unclosed fence).

    An unclosed fence blanks everything after it (a missed example costs less
    than an invented tag); its line number is returned so the caller can warn.
    """
    lines = text.splitlines()
    open_marker = None
    open_line_number = None
    for index, line in enumerate(lines):
        fence_match = CODE_FENCE_PATTERN.match(line)
        if open_marker is None:
            if fence_match:
                open_marker = fence_match.group(1)
                open_line_number = index + 1
                lines[index] = ""
            continue
        if (
            fence_match
            and fence_match.group(1)[0] == open_marker[0]
            and len(fence_match.group(1)) >= len(open_marker)
            and not fence_match.group(2)
        ):
            open_marker = None
            open_line_number = None
        lines[index] = ""
    return "\n".join(lines), open_line_number


def get_heading_title(heading):
    """Return a heading's text without its `#` marks, for comparison."""
    return heading.lstrip("#").strip().lower()


def get_declared_heading_match(text, extra_headings):
    """Return a match for the first project-declared heading found, or None."""
    for declared in extra_headings:
        title = re.escape(get_heading_title(declared))
        match = re.search(r"^#{2,4}\s+%s\s*$" % title, text, re.M | re.I)
        if match:
            return match
    return None


def get_comment_texts(file_text, extension, config):
    """Return the comment text of every line, one entry per line that has one."""
    return [text for _, text in get_comment_lines(file_text, extension, config)]


def get_comment_lines(file_text, extension, config):
    """Return `(line_number, comment_text)` for every line that holds a comment.

    Not a lexer: one left-to-right pass that skips string literals. Block state
    carries across lines. A Python docstring is a string, so a header inside one
    does not count (ANNOTATION.md puts it after the docstring). The line number
    lets a caller tell a continuation (the next line) from a distant comment.
    """
    line_leaders, block_pairs = get_comment_syntax(extension, config)
    comment_lines = []
    close_marker = None
    for line_number, line in enumerate(file_text.splitlines(), 1):
        while line:
            if close_marker:
                body, found, remainder = line.partition(close_marker)
                comment_lines.append((line_number, body))
                if not found:
                    break
                close_marker, line = None, remainder
                continue
            opener, offset, marker_length = get_first_comment_opener(
                line, line_leaders, block_pairs
            )
            if opener is None:
                break
            if opener == "line":
                comment_lines.append((line_number, line[offset + marker_length :]))
                break
            close_marker = opener
            line = line[offset + marker_length :]
    return comment_lines


def get_table_row_ids(text, row_pattern, first_line=1):
    """Return `(id, line_number)` for every table row whose FIRST cell is an ID.

    `first_line` is the file line of the first line of `text`. Prose, a later
    column and a header row never match, so a mention is not a definition.
    """
    found = []
    for offset, line in enumerate(text.splitlines()):
        match = row_pattern.match(line)
        if match:
            found.append((match.group(1), first_line + offset))
    return found


def get_plan_ids(plan_text, first_line=1, legacy=False):
    """Return `(first_line_by_id, repeats)` for a plan's table rows (and, in a
    `legacy` plan file, list items); `repeats` holds `(id, line, first_line)`."""
    first_line_by_id, repeats = {}, []
    rows = get_table_row_ids(plan_text, TEST_PLAN_ROW_ID_PATTERN, first_line)
    if legacy:
        rows += get_table_row_ids(plan_text, TEST_PLAN_LIST_ID_PATTERN, first_line)
    for test_id, line_number in sorted(rows, key=lambda row: row[1]):
        if test_id in first_line_by_id:
            repeats.append((test_id, line_number, first_line_by_id[test_id]))
        else:
            first_line_by_id[test_id] = line_number
    return first_line_by_id, repeats


def get_next_id(used_ids, prefix):
    """Return the ID one above the highest `<prefix>-N` in `used_ids`, as `REQ-006`."""
    numbers = [
        int(match.group(1))
        for match in (re.match(r"%s-(\d+)$" % re.escape(prefix), i) for i in used_ids)
        if match
    ]
    return "%s-%03d" % (prefix, max(numbers, default=0) + 1)


def get_first_comment_opener(line, line_leaders, block_pairs):
    """Return (opener, offset, marker_length) for the first comment on a line.

    `opener` is "line" for a line comment, the closing marker for a block
    comment, or None when the line holds no comment. A marker inside a quoted
    span is skipped, so the earliest marker returned is one that really opens
    a comment.
    """
    best = (None, len(line), 0)
    for leader in line_leaders:
        offset = line.find(leader)
        while offset != -1:
            if not is_inside_string_literal(line, offset):
                if offset < best[1]:
                    best = ("line", offset, len(leader))
                break
            offset = line.find(leader, offset + 1)
    for open_marker, close_marker in block_pairs:
        offset = line.find(open_marker)
        while offset != -1:
            if not is_inside_string_literal(line, offset):
                if offset < best[1]:
                    best = (close_marker, offset, len(open_marker))
                break
            offset = line.find(open_marker, offset + 1)
    return best if best[0] is not None else (None, 0, 0)


def is_inside_string_literal(line, offset):
    """True when `offset` sits inside a quoted span earlier on the same line.

    An approximation, not a lexer: it rejects a comment marker inside an
    ordinary string without tokenising the language.
    """
    return any(start < offset < end for start, end in get_string_literal_spans(line))


def get_string_literal_spans(line):
    """Return (start, end) for every quoted span that opens AND closes on the line.

    One pass with a single active quote, so the apostrophe in `"it's here"`
    belongs to that string. A quote with no partner on the line opens nothing,
    so Rust's `&'a str` and Lisp's `'(a b)` keep their trailing comments.
    """
    spans = []
    index = 0
    while index < len(line):
        character = line[index]
        if character == "\\":
            index += 2
            continue
        if character in ('"', "'"):
            closing_index = get_closing_quote_index(line, index)
            if closing_index is not None:
                spans.append((index, closing_index))
                index = closing_index + 1
                continue
        index += 1
    return spans


def get_closing_quote_index(line, start):
    """Return the index of the quote closing the one at `start`, or None."""
    quote = line[start]
    index = start + 1
    while index < len(line):
        if line[index] == "\\":
            index += 2
            continue
        if line[index] == quote:
            return index
        index += 1
    return None


def get_comment_syntax(extension, config):
    """Return (line_leaders, block_pairs) for a file extension.

    An unknown extension falls back to a generous leader set.
    """
    declared = config["comments"].get(extension)
    if declared:
        return list(declared["line"]), list(declared["block"])
    line_leaders = list(LINE_COMMENT_LEADERS_BY_EXTENSION.get(extension, ()))
    block_pairs = list(BLOCK_COMMENT_PAIRS_BY_EXTENSION.get(extension, ()))
    if not line_leaders and not block_pairs:
        return list(FALLBACK_LINE_COMMENT_LEADERS), []
    return line_leaders, block_pairs


def get_skip_markers(file_text, extension):
    """Return [(line_number, marker_name)] for every marker that switches a test off.

    A line carrying `skipped-cover-ok` is building that marker on purpose and is
    not counted — the escape the prompt invariants use for the same reason.
    """
    markers_by_name = SKIP_MARKERS_BY_EXTENSION.get(extension, ())
    markers = []
    for name, pattern in markers_by_name:
        for match in pattern.finditer(file_text):
            line_start = file_text.rfind("\n", 0, match.start()) + 1
            line_end = file_text.find("\n", match.start())
            line = file_text[line_start : line_end if line_end != -1 else None]
            if SKIP_MARKER_ESCAPE in line:
                continue
            markers.append((file_text.count("\n", 0, match.start()) + 1, name))
    return sorted(markers)
