"""Collecting traceability tags, then checking their targets and their roles."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: VAL:REQ-006, VAL:REQ-014

from __future__ import annotations

import os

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
    get_comment_texts,
    get_file_role,
    is_matching_any_glob,
)
from sdlc.traceability.patterns import ANCHORED_TAG_PATTERNS_BY_KIND, TAG_TOKEN_PATTERN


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
        directory_names[:] = [
            name for name in directory_names if name not in skipped_directories
        ]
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
            parsed_tags_by_kind = parse_traceability_tags(file_text, extension, config)
            for kind, parsed_tags in parsed_tags_by_kind.items():
                for feature_key, requirement_id in parsed_tags:
                    tags.append(
                        TraceabilityTag(
                            feature_key, requirement_id, kind, relative_path, role
                        )
                    )
    return tags


def parse_traceability_tags(file_text, extension, config):
    """Return {kind: [(feature_key_or_None, id), ...]} for one file's tags.

    Only comment text is read, and a tag must OPEN its comment.
    """
    tags_by_kind = {"IMPLEMENTS": [], "COVERS": [], "@sdlc": []}
    for comment_text in get_comment_texts(file_text, extension, config):
        body = COMMENT_CONTINUATION_PATTERN.sub("", comment_text, count=1)
        for kind, pattern in ANCHORED_TAG_PATTERNS_BY_KIND.items():
            match = pattern.match(body)
            if not match:
                continue
            for token in TAG_TOKEN_PATTERN.finditer(match.group(1)):
                tags_by_kind[kind].append((token.group(1), token.group(2)))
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
            )
        else:
            report.add_error(
                "dangling-tag",
                "Tag %s:%s (%s) references an ID not defined in feature '%s'."
                % (feature_key, requirement_id, kind, slug_by_key[feature_key]),
                relative_path,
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
