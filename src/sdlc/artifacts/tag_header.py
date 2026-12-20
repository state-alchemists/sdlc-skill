"""Find, merge, wrap and place a traceability header in a file's text."""

# SPEC: .sdlc/specs/sdlc-tag/spec.md
# IMPLEMENTS: TAG:REQ-002, TAG:REQ-003, TAG:REQ-004, TAG:REQ-005, TAG:REQ-007

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set, Tuple

from sdlc.artifacts.id_ranges import build_id_tokens, get_range_ids

DEFAULT_WIDTH = 88
OPENING_PATTERN = re.compile(r"^(SPEC|IMPLEMENTS|COVERS):\s*(.*)$")
COMMENT_LEAD_PATTERN = re.compile(r"^[\s*#/\-!;%]*")
TOKEN_PATTERN = re.compile(
    r"(?:([A-Z][A-Z0-9_-]*):)?([A-Z][A-Z0-9]*-[A-Z]?\d+)(?:\.\.(\d+))?"
)
CLOSER_PATTERN = re.compile(r"\s*(\*/|-->|\]\]|-\})\s*$")
ENCODING_PATTERN = re.compile(r"coding[:=]|-\*-|frozen_string_literal")
LICENCE_PATTERN = re.compile(r"copyright|licen[sc]e|spdx", re.I)
SQL_DIRECTIVE_PATTERN = re.compile(r"^\s*--\s*(\+goose|\+migrate|migrate:)")
XML_PROLOG_PREFIXES = ("<?xml", "<!DOCTYPE", "<!doctype")
XML_LIKE = {
    ".xml",
    ".xsl",
    ".xslt",
    ".svg",
    ".plist",
    ".html",
    ".htm",
    ".xaml",
    ".xhtml",
}
SCRIPT_ANCHORED = {".vue", ".svelte", ".astro"}
DOCSTRING_ANCHORED = {".ex", ".exs", ".clj", ".cljs", ".rkt"}
COMMENT_STARTS = ("#", "//", "--", "/*", "*", "<!--", "-->", "{-")
NO_COMMENT_EXTENSIONS = {".json", ".geojson", ".csv", ".tsv", ".lock", ".ipynb"}


class TagHeaderError(ValueError):
    """A header that cannot be written safely; the message says why."""


@dataclass(frozen=True)
class CommentSyntax:
    line: Optional[str] = None
    block: Optional[Tuple[str, str]] = None


@dataclass(frozen=True)
class HeaderResult:
    text: str
    line: int
    header: List[str]
    changed: bool


@dataclass(frozen=True)
class Span:
    kind: str
    first: int
    last: int


def apply_tag_header(
    text: str,
    kind: str,
    ids: Sequence[str],
    syntax: CommentSyntax,
    comment_lines: List[Tuple[int, str]],
    extension: str,
    width: int = DEFAULT_WIDTH,
) -> HeaderResult:
    """Return `text` with `ids` merged into its `kind` header, or a new header placed.

    `comment_lines` is `(line number, comment text)` per commented line, as the
    validator reads them. Raises TagHeaderError when the file is not safe to edit.
    """
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    texts = dict(comment_lines)
    spans = _find_spans(texts)
    # An unreadable IMPLEMENTS/COVERS line of either kind refuses the edit.
    _read_ids(lines, [span for span in spans if span.kind != "SPEC"], texts)
    own = [span for span in spans if span.kind == kind]
    present = set(_read_ids(lines, own, texts))
    if own and set(ids) <= present:
        # Nothing to add: leave the header as the user laid it out.
        return HeaderResult(
            text, own[0].first + 1, lines[own[0].first : own[0].last + 1], False
        )
    tokens = build_id_tokens(present | set(ids))
    if own:
        out, first, header = _build_merged_header(
            lines, own, kind, tokens, syntax, width
        )
    else:
        out, first, header = _insert_header(
            lines, spans, kind, tokens, syntax, width, (extension, text, texts)
        )
    ending = newline if text.endswith("\n") or not text else ""
    result = newline.join(out) + ending
    return HeaderResult(result, first + 1, header, result != text)


def get_refusal_for_extension(extension: str) -> Optional[str]:
    """Return why a file of this extension cannot carry a header, else None."""
    if extension in NO_COMMENT_EXTENSIONS:
        return (
            "a %s file cannot carry a comment; tag the code that loads it "
            "(ANNOTATION.md, Formats that cannot carry a comment)" % extension
        )
    return None


def _find_spans(texts: Dict[int, str]) -> List[Span]:
    """Locate each `SPEC:`/`IMPLEMENTS:`/`COVERS:` tag and its continuation lines."""
    spans: List[Span] = []
    consumed: Set[int] = set()
    for number in sorted(texts):
        if number in consumed:
            continue
        body = COMMENT_LEAD_PATTERN.sub("", texts[number])
        opening = OPENING_PATTERN.match(body)
        if not opening:
            continue
        last = number
        while opening.group(1) != "SPEC" and body.rstrip().endswith(","):
            body = COMMENT_LEAD_PATTERN.sub("", texts.get(last + 1, "-"))
            if OPENING_PATTERN.match(body) or not _is_ids_only(body):
                break
            last += 1
            consumed.add(last)
        spans.append(Span(opening.group(1), number - 1, last - 1))
    return spans


def _is_ids_only(body: str) -> bool:
    return bool(TOKEN_PATTERN.search(body)) and not TOKEN_PATTERN.sub("", body).strip(
        " \t,;"
    )


def _read_ids(lines: List[str], own: List[Span], texts: Dict[int, str]) -> List[str]:
    """Return the IDs already in the header lines, ranges expanded."""
    found: List[str] = []
    for span in own:
        for index in range(span.first, span.last + 1):
            body = COMMENT_LEAD_PATTERN.sub("", texts[index + 1])
            opening = OPENING_PATTERN.match(body)
            chunk = opening.group(2) if opening else body
            if TOKEN_PATTERN.sub("", chunk).strip(" \t,;"):
                raise TagHeaderError(
                    "line %d holds more than IDs (prose, or a typo): %r; "
                    "edit it by hand" % (index + 1, lines[index].strip())
                )
            for key, bare, end in TOKEN_PATTERN.findall(chunk):
                ids = get_range_ids(bare, end) if end else [bare]
                if ids is None:
                    raise TagHeaderError(
                        "line %d holds an invalid range %s..%s" % (index + 1, bare, end)
                    )
                found += [("%s:%s" % (key, item)) if key else item for item in ids]
    return found


def _build_merged_header(lines, own, kind, tokens, syntax, width):
    """Rebuild the first `kind` header in place and drop any repeats of it."""
    first = own[0]
    opening = lines[first.first]
    prefix = opening[: opening.find(kind + ":")]
    closer = CLOSER_PATTERN.search(opening)
    last_closer = CLOSER_PATTERN.search(lines[first.last])
    suffix = closer.group(0) if closer else ""
    budget = width - len(prefix) - len(suffix)
    body = _build_id_lines(kind, tokens, budget)
    rebuilt = [prefix + item + suffix for item in body]
    if not closer and last_closer:
        rebuilt[-1] += last_closer.group(0)
    dropped = {n for span in own[1:] for n in range(span.first, span.last + 1)}
    out: List[str] = []
    for index, line in enumerate(lines):
        if index == first.first:
            out += rebuilt
        elif not (first.first < index <= first.last or index in dropped):
            out.append(line)
    return out, first.first, rebuilt


def _insert_header(lines, spans, kind, tokens, syntax, width, source):
    """Place a new header beside the tags the file has, else at its anchor."""
    header = _build_header_lines(kind, tokens, syntax, width)
    if spans:
        index = max(span.last for span in spans) + 1
        padded = (False, False)
    else:
        index = _find_anchor(lines, syntax, *source)
        padded = (
            index > 0 and lines[index - 1].strip() != "",
            index < len(lines) and lines[index].strip() != "",
        )
    out = lines[:index] + [""] * padded[0] + header + [""] * padded[1] + lines[index:]
    return out, index + int(padded[0]), header


def _build_header_lines(kind, tokens, syntax, width) -> List[str]:
    """Write the header in the file's comment syntax, wrapped to `width`."""
    if syntax.line:
        prefix = syntax.line if syntax.line.endswith(" ") else syntax.line + " "
        return [
            prefix + item for item in _build_id_lines(kind, tokens, width - len(prefix))
        ]
    opener, closer = syntax.block  # type: ignore[misc]
    body = _build_id_lines(kind, tokens, width - len(opener) - len(closer) - 2)
    if len(body) == 1:
        return ["%s %s %s" % (opener, body[0], closer)]
    pad = " * " if opener == "/*" else "  "
    return [opener] + [pad + item for item in body] + [closer]


def _build_id_lines(kind: str, tokens: Sequence[str], budget: int) -> List[str]:
    """Pack `KIND: a, b,` lines, breaking only after a comma."""
    words = [token + "," for token in tokens[:-1]] + [tokens[-1]]
    lines = [kind + ":"]
    for word in words:
        bare = lines[-1] == kind + ":"
        if bare or len(lines[-1]) + 1 + len(word) <= budget:
            lines[-1] += " " + word
        else:
            lines.append("  " + word)
    return lines


def _find_anchor(lines, syntax, extension, text, texts) -> int:
    """Return the index a new header goes at, per the placement rules in ANNOTATION.md."""
    if extension == ".php":
        return _find_line(lines, "<?php", "a <?php line") + 1
    if extension == ".astro" and lines and lines[0].strip() == "---":
        return 1  # the component script is the frontmatter fence
    if extension in SCRIPT_ANCHORED:
        return _find_line(lines, "<script", "a <script block") + 1
    if extension in DOCSTRING_ANCHORED:
        raise TagHeaderError(
            "%s needs its header after the module docstring; place it by hand "
            "(`sdlc rules placement-anchors` says where)" % extension
        )
    index = 1 if lines and lines[0].startswith("#!") else 0
    while index < min(2, len(lines)) and _is_encoding_line(lines[index]):
        index += 1
    index = _find_licence_end(lines, index, texts)
    if extension == ".py":
        return max(index, _get_docstring_end(text))
    while index < len(lines) and _is_preamble(lines[index], extension):
        index += 1
    return index


def _find_line(lines: List[str], marker: str, label: str) -> int:
    for index, line in enumerate(lines):
        if line.lstrip().startswith(marker):
            return index
    raise TagHeaderError("no %s to place the header after" % label)


def _is_encoding_line(line: str) -> bool:
    return line.lstrip().startswith("#") and bool(ENCODING_PATTERN.search(line))


def _is_preamble(line: str, extension: str) -> bool:
    if extension in XML_LIKE:
        return line.lstrip().startswith(XML_PROLOG_PREFIXES)
    if extension == ".sql":
        return bool(SQL_DIRECTIVE_PATTERN.match(line))
    return extension in (".hs", ".lhs") and line.lstrip().startswith("{-#")


def _find_licence_end(lines, index, texts) -> int:
    """Return the index after a leading licence or copyright comment block."""
    end = index
    while end < len(lines) and lines[end].lstrip().startswith(COMMENT_STARTS):
        end += 1
    block = " ".join(texts.get(number + 1, "") for number in range(index, end))
    return end if end > index and LICENCE_PATTERN.search(block) else index


def _get_docstring_end(text: str) -> int:
    """Return the line the Python module docstring ends on, or 0 when it has none."""
    try:
        tree = ast.parse(text)
    except SyntaxError as error:
        raise TagHeaderError("cannot read the file as Python: %s" % error.msg)
    first = tree.body[0] if tree.body else None
    value = getattr(first, "value", None)
    if isinstance(first, ast.Expr) and isinstance(getattr(value, "value", None), str):
        return int(first.end_lineno or 0)
    return 0
