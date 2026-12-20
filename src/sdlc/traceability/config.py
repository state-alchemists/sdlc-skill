"""`.sdlc/config.json` defaults, merging, validation, and legacy-path detection."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: VAL:REQ-016, VAL:REQ-017, VAL:REQ-018, VAL:REQ-022, VAL:REQ-023, VAL:REQ-025

from __future__ import annotations

import json
import os

from sdlc.traceability.base import (
    CONFIG_LIST_FIELDS,
    CONFIG_RELATIVE_PATH,
    DEFAULT_DOCS_ROOT,
    DEFAULT_GENERATED_GLOBS,
    DEFAULT_TEST_DIRECTORY_NAMES,
    DEFAULT_TEST_PATH_FRAGMENTS,
    DEFAULT_TEST_STEM_PATTERNS,
    DOCS_ROOT_NAME,
    MAX_SCANNED_BYTES,
    SKIPPED_DIRECTORIES,
    read_file_text,
)
from sdlc.traceability.patterns import (
    CORROBORATED_LEGACY_STEERING_NAMES,
    LEGACY_REQUIREMENT_NAMES,
    LEGACY_SCHEME_REFERENCE_PATTERN,
    LEGACY_SPEC_NAMES,
    UNAMBIGUOUS_LEGACY_STEERING_NAMES,
)


def load_config(root, report):
    """Return the project configuration, merged over the built-in defaults.

    Absent config is normal: the defaults cover conventional layouts. Malformed
    config is an ERROR naming the key, since silently ignoring a layout
    declaration would report a project's real tags as missing.
    """
    config = get_default_config()
    config_path = os.path.join(root, CONFIG_RELATIVE_PATH)
    if not os.path.exists(config_path):
        return config

    raw_text = read_file_text(config_path)
    if raw_text is None:
        report_config(report, "Could not read the file.")
        return config
    try:
        declared = json.loads(raw_text)
    except ValueError as error:
        report_config(report, "The file is not valid JSON: %s" % error)
        return config
    if not isinstance(declared, dict):
        report_config(report, "Must hold a JSON object.")
        return config

    engine_dict_sections = frozenset(
        "shape naming opinions ratchet allow agent commands gates".split()
    )
    for section_name, section in sorted(declared.items()):
        if section_name in engine_dict_sections:
            if not isinstance(section, dict):
                report_config(report, "Section '%s' must be an object." % section_name)
        elif section_name == "languages":
            if not is_list_of_strings(section):
                report_config(report, "Section 'languages' must be a list of strings.")
        elif section_name not in config:
            report_config(
                report,
                "Unknown section '%s' -- known sections are %s."
                % (section_name, ", ".join(sorted(config))),
                report.add_warning,
            )
        elif not isinstance(section, dict):
            report_config(report, "Section '%s' must be an object." % section_name)
        else:
            merge_config_section(config, section_name, section, report)
    return config


def report_config(report, message, announce=None):
    """Report a config problem, located at .sdlc/config.json (ERROR by default)."""
    (announce or report.add_error)("config", message, CONFIG_RELATIVE_PATH)


def get_default_config():
    """Return a fresh copy of the built-in defaults, safe for the caller to edit."""
    return {
        "layout": {
            "docs_root": DEFAULT_DOCS_ROOT,
            "test_directory_names": list(DEFAULT_TEST_DIRECTORY_NAMES),
            "test_stem_patterns": list(DEFAULT_TEST_STEM_PATTERNS),
            "test_path_fragments": list(DEFAULT_TEST_PATH_FRAGMENTS),
            "source_overrides": [],
            "test_overrides": [],
            "generated_globs": list(DEFAULT_GENERATED_GLOBS),
            "vendored_globs": [],
        },
        "headings": {
            "test_plan": [],
            "outside_code": [],
            "outside_code_functional": [],
        },
        "comments": {},
        "gate": {"enforce_tag_roles": True},
        "scan": {
            "skip_directories": sorted(SKIPPED_DIRECTORIES),
            "scan_directories": [],
            "max_file_bytes": MAX_SCANNED_BYTES,
        },
    }


def merge_config_section(config, section_name, section, report):
    """Merge one declared section into `config`, reporting anything unusable.

    Lists EXTEND the defaults, so a config stays short and keeps working when
    the defaults grow.
    """
    for key, value in sorted(section.items()):
        name = "%s.%s" % (section_name, key)
        if section_name == "comments":
            merge_comment_declaration(config, key, value, report)
        elif key in CONFIG_LIST_FIELDS.get(section_name, ()):
            if not is_list_of_strings(value):
                report_config(report, "%s must be a list of strings." % name)
                continue
            current = config[section_name][key]
            current.extend(item for item in value if item not in current)
        elif name == DOCS_ROOT_NAME:
            docs_root = parse_docs_root(value)
            if docs_root is None:
                report_config(
                    report,
                    "%s must be a relative directory path inside the project, "
                    "such as `_docs` or `.sdlc/docs`." % name,
                )
                continue
            config["layout"]["docs_root"] = docs_root
        elif name == "gate.enforce_tag_roles":
            if isinstance(value, bool):
                config["gate"]["enforce_tag_roles"] = value
            else:
                report_config(report, "%s must be true or false." % name)
        elif name == "scan.max_file_bytes":
            if isinstance(value, int) and not isinstance(value, bool) and value > 0:
                config["scan"]["max_file_bytes"] = value
            else:
                report_config(report, "%s must be a positive integer." % name)
        else:
            report_config(report, "Unknown key '%s'." % name, report.add_warning)


def parse_docs_root(value):
    """Return `value` as a project-relative directory path, or None if unusable.

    A root outside the project would point a reader at a tree this repository
    does not own, and `..` would make the canonical target of a legacy artifact
    ambiguous. Backslashes are normalised so a Windows-authored config works.
    """
    if not isinstance(value, str) or os.path.isabs(value):
        return None
    parts = value.replace("\\", "/").strip().strip("/").split("/")
    if not parts or any(part in ("", ".", "..") for part in parts):
        return None
    return os.path.join(*parts)


def merge_comment_declaration(config, extension, declaration, report):
    """Record a project-declared comment syntax for one file extension."""
    if not extension.startswith("."):
        report_config(
            report,
            "Comment key '%s' must be a file extension starting with a dot."
            % extension,
        )
        return
    if not isinstance(declaration, dict):
        report_config(
            report,
            "comments['%s'] must be an object with 'line' and/or 'block'." % extension,
        )
        return
    line_leaders = declaration.get("line", [])
    block_pairs = declaration.get("block", [])
    if not is_list_of_strings(line_leaders):
        report_config(
            report, "comments['%s'].line must be a list of strings." % extension
        )
        return
    if not is_list_of_pairs(block_pairs):
        report_config(
            report,
            "comments['%s'].block must be a list of [open, close] string pairs."
            % extension,
        )
        return
    config["comments"][extension] = {
        "line": list(line_leaders),
        "block": [tuple(pair) for pair in block_pairs],
    }


def is_list_of_strings(value):
    """Return True when `value` is a list holding only strings."""
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def is_list_of_pairs(value):
    """Return True when `value` is a list of two-string lists or tuples."""
    return isinstance(value, list) and all(
        isinstance(pair, (list, tuple))
        and len(pair) == 2
        and all(isinstance(item, str) for item in pair)
        for pair in value
    )


def check_legacy_layout(root, report, config):
    """legacy-layout WARNING — SDLC artifacts still sitting at pre-`.sdlc/` paths."""
    for label, legacy_path, canonical_path in get_legacy_artifacts(root, config):
        if os.path.exists(os.path.join(root, canonical_path)):
            continue
        report.add_warning(
            "legacy-layout",
            "Legacy %s at %s — run /sdlc-adopt to consolidate under .sdlc/."
            % (label, legacy_path),
            legacy_path,
            "run /sdlc-init, then /sdlc-adopt to consolidate under .sdlc/",
        )


def get_legacy_artifacts(root, config):
    """Yield (label, legacy_path, canonical_path) per legacy artifact found.

    Matched on the exact file names /sdlc-init writes. A steering document's
    target is `layout.docs_root`: one already at `docs` has no legacy documents.
    `specs/` beside `.specify/` is Spec Kit's, imported, never moved.
    """
    docs_root = os.path.normpath(config["layout"]["docs_root"])
    if docs_root != "docs" and has_legacy_steering_documents(root):
        yield "steering docs", "docs", docs_root

    adr_directory = os.path.join("docs", "adr")
    if docs_root != "docs" and any(
        name.startswith("ADR-") and name.endswith(".md")
        for name in get_entry_names(root, adr_directory)
    ):
        yield "ADRs", adr_directory, os.path.join(docs_root, "adr")
    if LEGACY_REQUIREMENT_NAMES & set(get_entry_names(root, "requirements")):
        yield "requirements", "requirements", os.path.join(".sdlc", "requirements")

    is_speckit = os.path.isdir(os.path.join(root, ".specify"))
    if not is_speckit and has_slug_directory_holding(root, "specs", LEGACY_SPEC_NAMES):
        yield "specs", "specs", os.path.join(".sdlc", "specs")
    if has_slug_directory_holding(root, "reviews", prefix="report-"):
        yield "reviews", "reviews", os.path.join(".sdlc", "reviews")

    rules_text = read_file_text(os.path.join(root, "rules.md"))
    if rules_text and "RULE-" in rules_text:
        yield "rules", "rules.md", os.path.join(".sdlc", "rules.md")


def has_legacy_steering_documents(root):
    """True when `docs/` holds steering documents this project actually wrote.

    A weak name (`architecture.md`) counts only when its text cross-references
    the scheme.
    """
    entry_names = set(get_entry_names(root, "docs"))
    if UNAMBIGUOUS_LEGACY_STEERING_NAMES & entry_names:
        return True
    for name in sorted(CORROBORATED_LEGACY_STEERING_NAMES & entry_names):
        document_text = read_file_text(os.path.join(root, "docs", name))
        if document_text and LEGACY_SCHEME_REFERENCE_PATTERN.search(document_text):
            return True
    return False


def has_slug_directory_holding(root, base, names=None, prefix=None):
    """True when any `base/<slug>/` holds one of `names` or a `prefix`*.md file."""
    for slug in get_entry_names(root, base):
        entry_names = get_entry_names(root, os.path.join(base, slug))
        if names and names & set(entry_names):
            return True
        if prefix and any(
            name.startswith(prefix) and name.endswith(".md") for name in entry_names
        ):
            return True
    return False


def get_entry_names(root, relative_path):
    """Return the exact entry names in a directory, or [] when it is absent."""
    try:
        return os.listdir(os.path.join(root, relative_path))
    except OSError:
        return []
