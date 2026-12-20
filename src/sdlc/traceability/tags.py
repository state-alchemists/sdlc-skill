"""Collecting traceability tags, then checking their targets and their roles."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: VAL:REQ-006, VAL:REQ-012, VAL:REQ-014, VAL:REQ-029..033

from __future__ import annotations

import os

from sdlc.scan_scope import remove_nested_checkouts
from sdlc.traceability.base import (
    COMMENT_CONTINUATION_PATTERN,
    CONFIG_RELATIVE_PATH,
    EXPECTED_ROLE_BY_KIND,
    ROLE_DOC,
    SKIPPED_EXTENSIONS,
    TraceabilityTag,
    read_file_text,
)
from sdlc.traceability.files import (
    get_comment_lines,
    get_file_role,
    is_matching_any_glob,
)
from sdlc.traceability.patterns import ANCHORED_TAG_PATTERNS_BY_KIND, TAG_TOKEN_PATTERN

MAXIMUM_RANGE_SIZE = 1000


def collect_traceability_tags(root, config, report, excluded_patterns=()):
    """Walk the project, returning every traceability tag found in a comment.

    DOC files and generated/vendored globs are skipped; every other file is
    read for comments and classified as source or test.
    """
    skipped_directories = set(config["scan"]["skip_directories"])
    skipped_directories -= set(config["scan"]["scan_directories"])
    maximum_bytes = config["scan"]["max_file_bytes"]
    unowned_patterns = (
        list(excluded_patterns)
        + config["layout"]["generated_globs"]
        + config["layout"]["vendored_globs"]
    )
    tags = []
    for directory_path, directory_names, file_names in os.walk(root):
        directory_names[:] = remove_nested_checkouts(
            directory_path,
            [name for name in directory_names if name not in skipped_directories],
        )
        for file_name in file_names:
            extension = os.path.splitext(file_name)[1].lower()
            if extension in SKIPPED_EXTENSIONS:
                continue
            file_path = os.path.join(directory_path, file_name)
            relative_path = os.path.relpath(file_path, root)
            posix_path = relative_path.replace(os.sep, "/")
            if is_matching_any_glob(posix_path, unowned_patterns):
                continue
            role = get_file_role(relative_path, config)
            if role == ROLE_DOC:
                continue
            file_text = read_file_text(file_path, maximum_bytes, relative_path, report)
            if file_text is None:
                continue
            parsed_tags_by_kind = parse_traceability_tags(
                file_text, extension, config, report, relative_path
            )
            for kind, parsed_tags in parsed_tags_by_kind.items():
                for feature_key, requirement_id in parsed_tags:
                    tags.append(
                        TraceabilityTag(
                            feature_key, requirement_id, kind, relative_path, role
                        )
                    )
    return tags


def parse_traceability_tags(
    file_text, extension, config, report=None, relative_path=""
):
    """Return {kind: [(feature_key_or_None, id), ...]} for one file's tags.

    Only comment text is read, and a tag must OPEN its comment. A tag line that
    ends in a comma continues on the very next comment line; when that line
    cannot be read as IDs the gap is a `tag-continuation` ERROR on `report`,
    never a silent drop.
    """
    tags_by_kind = {"IMPLEMENTS": [], "COVERS": [], "@sdlc": []}
    open_tag = None
    for line_number, comment_text in get_comment_lines(file_text, extension, config):
        body = COMMENT_CONTINUATION_PATTERN.sub("", comment_text, count=1)
        kind, tag_text = _get_tag_opening(body)
        if open_tag and not kind and line_number == open_tag[1] + 1:
            open_tag = _read_continuation(
                open_tag, line_number, body, tags_by_kind, report, relative_path
            )
            continue
        if open_tag:
            _report_unread_continuation(open_tag, report, relative_path)
            open_tag = None
        if kind:
            _add_tokens(
                tags_by_kind[kind], tag_text, (report, relative_path, line_number)
            )
            open_tag = (kind, line_number) if _has_trailing_comma(tag_text) else None
    if open_tag:
        _report_unread_continuation(open_tag, report, relative_path)
    return tags_by_kind


def get_valid_tag_targets(specs_by_slug):
    """Return the set of (feature_key, id) pairs a tag is allowed to reference."""
    valid_targets = set()
    for spec in specs_by_slug.values():
        feature_key = spec["feature_key"]
        for requirement_id in spec["active_ids"]:
            valid_targets.add((feature_key, requirement_id))
        for test_id in spec["test_ids"]:
            valid_targets.add((feature_key, test_id))
    return valid_targets


def check_tag_targets(tags, valid_targets, slug_by_key, report):
    """dangling-tag, unkeyed-tag — every tag is key-namespaced and resolves to a real ID."""
    for feature_key, requirement_id, kind, relative_path, _ in tags:
        if feature_key is None:
            report.add_warning(
                "unkeyed-tag",
                "Unkeyed tag '%s' in %s — re-key as KEY:%s."
                % (requirement_id, kind, requirement_id),
                relative_path,
                _get_unkeyed_fix(requirement_id, valid_targets),
            )
            continue
        if (feature_key, requirement_id) in valid_targets:
            continue
        if feature_key not in slug_by_key:
            report.add_error(
                "dangling-tag",
                "Tag %s:%s (%s) references unknown Feature Key '%s'."
                % (feature_key, requirement_id, kind, feature_key),
                relative_path,
                "use a known Feature Key (%s), or run `sdlc status` when none fits"
                % (", ".join(sorted(slug_by_key)) or "none yet"),
            )
        else:
            report.add_error(
                "dangling-tag",
                "Tag %s:%s (%s) references an ID not defined in feature '%s'."
                % (feature_key, requirement_id, kind, slug_by_key[feature_key]),
                relative_path,
                "cite an ID that feature '%s' defines, or add %s to its spec"
                % (slug_by_key[feature_key], requirement_id),
            )


def check_tag_roles(tags, report, is_enforced=True):
    """tag-role — IMPLEMENTS lives in source, COVERS lives in tests.

    Reported at the tag, nearest the edit that caused it. With the gate relaxed
    the finding is a WARNING and the tag still counts.
    """
    remedy_by_kind = {
        "IMPLEMENTS": "Move it to the source file that implements the "
        "requirement, or list this path under layout.source_overrides",
        "COVERS": "Move it to the test that covers the requirement, or list "
        "this path under layout.test_overrides",
    }
    for tag in tags:
        if not is_misplaced_tag(tag):
            continue
        announce = report.add_error if is_enforced else report.add_warning
        announce(
            "tag-role",
            "%s: %s:%s sits in %s, which is a %s file, so it does not "
            "satisfy %s coverage. %s in %s."
            % (
                tag.kind,
                tag.feature_key or "",
                tag.requirement_id,
                tag.relative_path,
                tag.role,
                "code" if tag.kind == "IMPLEMENTS" else "test",
                remedy_by_kind[tag.kind],
                CONFIG_RELATIVE_PATH,
            ),
            tag.relative_path,
            "move the %s tag into %s, or list %s under layout.%s in %s"
            % (
                tag.kind,
                "a source file" if tag.kind == "IMPLEMENTS" else "a test file",
                tag.relative_path,
                "source_overrides" if tag.kind == "IMPLEMENTS" else "test_overrides",
                CONFIG_RELATIVE_PATH,
            ),
        )


def get_misplaced_hint(paths, kind, file_kind):
    """Return a clause naming where a misplaced tag for a target actually sits."""
    if not paths:
        return ""
    return " (a %s: tag for it exists in %s, which is not a %s file)" % (
        kind,
        ", ".join(sorted(set(paths))),
        file_kind,
    )


def is_misplaced_tag(tag):
    """True when an IMPLEMENTS/COVERS tag sits in the wrong kind of file."""
    expected_role = EXPECTED_ROLE_BY_KIND.get(tag.kind)
    return expected_role is not None and tag.role != expected_role


def _read_continuation(open_tag, line_number, body, tags_by_kind, report, path):
    """Read one continuation line; return the tag still open, or None."""
    leftover = TAG_TOKEN_PATTERN.sub("", body).strip(" \t,;")
    if not TAG_TOKEN_PATTERN.search(body) or leftover:
        _report_unread_continuation(open_tag, report, path, line_number)
        return None
    _add_tokens(tags_by_kind[open_tag[0]], body, (report, path, line_number))
    return (open_tag[0], line_number) if _has_trailing_comma(body) else None


def _report_unread_continuation(open_tag, report, path, found_line=None):
    """tag-continuation — a trailing comma promised IDs the next line lacks."""
    if report is None:
        return
    kind, line_number = open_tag
    report.add_error(
        "tag-continuation",
        "%s tag at line %d ends in a comma, but %s. IDs after the comma "
        "would be dropped: put every ID on that line, or continue on the next "
        "comment line holding only IDs and commas."
        % (
            kind,
            line_number,
            (
                "line %d is not a list of IDs" % found_line
                if found_line
                else "no comment line follows it"
            ),
        ),
        "%s:%d" % (path, found_line or line_number),
        "put every ID on line %d, or continue on the next comment line with IDs "
        "and commas only" % line_number,
    )


def _get_unkeyed_fix(requirement_id, valid_targets):
    """Write `KEY:ID`, naming the key when exactly one spec defines that ID."""
    keys = sorted(key for key, known_id in valid_targets if known_id == requirement_id)
    key = keys[0] if len(keys) == 1 else "KEY"
    return "write the tag as `%s:%s`" % (key, requirement_id)


def _get_tag_opening(body):
    """Return `(kind, text)` when a comment body opens a tag, else `(None, "")`."""
    for kind, pattern in ANCHORED_TAG_PATTERNS_BY_KIND.items():
        match = pattern.match(body)
        if match:
            return kind, match.group(1)
    return None, ""


def _add_tokens(tags, text, where):
    """Append the `(key, id)` of every ID in `text` to `tags`, expanding ranges."""
    for token in TAG_TOKEN_PATTERN.finditer(text):
        key, first, last = token.groups()
        ids = [first] if last is None else _get_range_ids(first, last, where)
        tags.extend((key, requirement_id) for requirement_id in ids)


def _get_range_ids(first, last, where):
    """Return the IDs `REQ-001..005` stands for; a bad range reports and keeps `first`."""
    prefix, _, number = first.partition("-")
    digits = number.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    letter = number[: len(number) - len(digits)]
    if last.isdigit() and 0 <= int(last) - int(digits) < MAXIMUM_RANGE_SIZE:
        return [
            "%s-%s%0*d" % (prefix, letter, len(digits), n)
            for n in range(int(digits), int(last) + 1)
        ]
    report, path, line_number = where
    if report is not None:
        report.add_error(
            "tag-range",
            "%s..%s is not a range: the end must be digits, not below the start, "
            "within %d IDs." % (first, last, MAXIMUM_RANGE_SIZE),
            "%s:%d" % (path, line_number),
            "write the range as `KEY:REQ-001..005`: same prefix, only digits after "
            "`..`, the end not below the start",
        )
    return [first]


def _has_trailing_comma(text):
    """True when a tag's text ends in a comma, which promises a next line of IDs."""
    return text.rstrip().endswith(",")
