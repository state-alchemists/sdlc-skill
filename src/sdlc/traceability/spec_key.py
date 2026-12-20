"""Feature Key resolution, spec hygiene, and test-plan resolution."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: SPECSTATUS:REQ-003, VAL:REQ-008, VAL:REQ-009, FIX:REQ-004, IMPORT:REQ-007

from __future__ import annotations

import os
from pathlib import Path

from sdlc.artifacts.imported_from import get_imported_sources
from sdlc.traceability.base import Report, read_file_text
from sdlc.traceability.ears import check_ears_syntax
from sdlc.traceability.files import get_next_id, get_plan_ids
from sdlc.traceability.patterns import FEATURE_KEY_TOKEN_PATTERN
from sdlc.traceability.spec_parse import find_first_existing_path, parse_spec


def check_spec_hygiene(
    root, spec_paths_by_slug, report, reported_slugs=None, config=None
):
    """Parse every spec and validate keys, IDs, and EARS.

    A spec outside `reported_slugs` (the --feature scope) is parsed so its key
    and ids resolve, but contributes no findings.

    Returns (specs_by_slug, slug_by_key).
    """
    specs_by_slug = {}
    slug_by_key = {}
    for slug, spec_path in spec_paths_by_slug.items():
        is_reported = reported_slugs is None or slug in reported_slugs
        spec_report = report if is_reported else Report()
        location = os.path.relpath(spec_path, root)
        spec, feature_key = _parse_one_spec(
            slug, spec_path, location, spec_report, config
        )
        if spec is None:
            continue
        _register_feature_key(feature_key, slug, location, spec_report, slug_by_key)
        _check_spec_ids(spec, slug, location, spec_report)
        _check_spec_status(spec, location, spec_report)
        check_ears_syntax(
            spec["requirement_texts"],
            location,
            spec_report,
            spec["active_ids"],
            set(spec["active_ids"]) | spec["removed_ids"],
        )
        # Here, not in the coverage pass: a legacy test plan's UT-/IT- ids are
        # COVERS targets, so they must be known before tags are resolved.
        resolve_test_plan(root, slug, spec, location, spec_report)
        _check_repeated_plan_ids(spec, spec_report)
        specs_by_slug[slug] = spec
    return specs_by_slug, slug_by_key


def resolve_feature_key(spec, slug, location, report):
    """Return the spec's Feature Key, defaulting from the slug, and report it.

    The slug default is only usable when it is a valid key: `2FA:REQ-001` does
    not parse as key-prefixed, so a digit-led slug could never be traced.
    """
    if spec["feature_key"]:
        return spec["feature_key"]

    declared_token = spec["declared_feature_key_token"]
    spec["feature_key"] = slug.upper()
    if declared_token:
        report.add_error(
            "feature-key",
            "Declared Feature Key '%s' is not a valid key — a key is "
            "[A-Z][A-Z0-9_-]* (uppercase, starting with a letter). "
            "Tags will not resolve until it is fixed." % declared_token,
            "%s:%d" % (location, spec["feature_key_line"]),
            "write the key in uppercase letters, digits, _ or -, starting with a "
            "letter, as in `**Feature Key:** F%s`" % slug.upper(),
        )
    elif FEATURE_KEY_TOKEN_PATTERN.match(spec["feature_key"]):
        report.add_info(
            "feature-key",
            "No '**Feature Key:**' declared; defaulting to '%s'. "
            "Declare one explicitly." % spec["feature_key"],
            location,
        )
    else:
        report.add_error(
            "feature-key",
            "No '**Feature Key:**' declared, and '%s' cannot be one — "
            "a key is [A-Z][A-Z0-9_-]* and may not start with a digit. "
            "Declare one explicitly, e.g. '**Feature Key:** F%s'."
            % (spec["feature_key"], spec["feature_key"]),
            "%s:%d" % (location, spec["feature_key_line"]),
            "add `**Feature Key:** F%s` on the line after the title"
            % spec["feature_key"],
        )
    return spec["feature_key"]


def resolve_test_plan(root, slug, spec, spec_location, report):
    """Locate the feature's test plan and record it on the spec.

    Falls back to the legacy `.sdlc/tests/<slug>/test-plan.md` so its test IDs
    stay valid COVERS targets.
    """
    spec["test_plan_location"] = spec_location
    if spec["test_plan_text"]:
        return

    legacy_path = find_first_existing_path(
        os.path.join(root, ".sdlc", "tests", slug, "test-plan.md"),
        os.path.join(root, "tests", slug, "test-plan.md"),
    )
    if not legacy_path:
        report.add_warning(
            "missing-test-plan",
            "Feature '%s' has no '## Test Plan' section in spec.md." % slug,
            spec_location,
            "add a `## Test Plan` section with one row per requirement: "
            "`| UT-001 | REQ-001 | <test name> | <scenario> |`",
        )
        return

    location = os.path.relpath(legacy_path, root)
    report.add_info(
        "legacy-test-plan",
        "Feature '%s' keeps its test plan at %s — /sdlc-adopt folds it "
        "into spec.md." % (slug, location),
        location,
    )
    spec["test_plan_text"] = read_file_text(legacy_path) or ""
    spec["test_plan_location"] = location
    plan_line_by_id, spec["repeated_plan_ids"] = get_plan_ids(
        spec["test_plan_text"], legacy=True
    )
    spec["test_ids"], spec["plan_lines"] = set(plan_line_by_id), plan_line_by_id
    spec["plan_first_line"] = 1


def get_spec_paths_by_slug(root):
    """Return {slug: spec_path} across the canonical and legacy spec locations."""
    spec_paths_by_slug = {}
    imported = {
        os.path.normpath(os.path.join(root, source))
        for source in get_imported_sources(Path(root))
    }
    for base in (os.path.join(root, ".sdlc", "specs"), os.path.join(root, "specs")):
        if not os.path.isdir(base):
            continue
        for slug in sorted(os.listdir(base)):
            spec_path = os.path.join(base, slug, "spec.md")
            if os.path.normpath(spec_path) in imported:
                continue
            if os.path.exists(spec_path) and slug not in spec_paths_by_slug:
                spec_paths_by_slug[slug] = spec_path
    return spec_paths_by_slug


def get_plan_row_example(spec, requirement_id):
    """Return a test-plan row for `requirement_id` with as many cells as the table.

    The cell count and the placeholders come from the spec's own table header, so
    a spec with five columns is not told to write four.
    """
    header = next(
        (
            line
            for line in spec["test_plan_text"].splitlines()
            if line.lstrip().startswith("|")
        ),
        "",
    )
    names = [cell.strip().lower() for cell in header.strip().strip("|").split("|")]
    names = [name for name in names if name] or ["id", "req", "test name", "scenario"]
    cells = [get_next_id(spec["test_ids"], "UT"), requirement_id]
    cells += ["<%s>" % name for name in names[2:]]
    return "| %s |" % " | ".join(cells)


def _parse_one_spec(slug, spec_path, location, spec_report, config):
    """Read and parse one spec; report read and fence problems. Returns (spec, key)."""
    text = read_file_text(spec_path)
    if text is None:
        spec_report.add_error(
            "read",
            "Could not read spec",
            location,
            "check that the file exists and is readable UTF-8 text",
        )
        return None, None
    spec = parse_spec(text, config)
    if spec["unclosed_fence_line"]:
        spec_report.add_warning(
            "unclosed-fence",
            "Unclosed code fence opened at line %d — everything below it is "
            "ignored, so any requirement, NFR or test-plan row after that "
            "line is invisible to the validator. Close the fence."
            % spec["unclosed_fence_line"],
            "%s:%d" % (location, spec["unclosed_fence_line"]),
            "close the fence opened on line %d with ``` on its own line"
            % spec["unclosed_fence_line"],
        )
    feature_key = resolve_feature_key(spec, slug, location, spec_report)
    return spec, feature_key


def _register_feature_key(feature_key, slug, location, spec_report, slug_by_key):
    """Record a key, or report the collision when another feature already owns it."""
    if feature_key in slug_by_key and slug_by_key[feature_key] != slug:
        spec_report.add_error(
            "key-unique",
            "Feature Key '%s' is also used by feature '%s'."
            % (feature_key, slug_by_key[feature_key]),
            location,
            "give this feature an unused key: `sdlc key claim <KEY> %s`, then put it "
            "in `**Feature Key:**`" % slug,
        )
    else:
        slug_by_key[feature_key] = slug


def _check_repeated_plan_ids(spec, spec_report):
    """duplicate-id — a test-plan ID names one row, reported at the repeat."""
    for test_id, line_number, first_line in spec["repeated_plan_ids"]:
        spec_report.add_error(
            "duplicate-id",
            "Test-plan ID %s is used by a second row (first at line %d). "
            "Give each planned test its own ID." % (test_id, first_line),
            "%s:%d" % (spec["test_plan_location"], line_number),
            "change the ID of the row on line %d to %s, the next free id"
            % (line_number, get_next_id(spec["test_ids"], test_id.split("-")[0])),
        )


def _check_spec_status(spec, location, spec_report):
    """spec-status — the `**Status:**` line holds a value the grammar allows."""
    if spec["status_error"]:
        spec_report.add_error(
            "spec-status",
            spec["status_error"],
            "%s:%d" % (location, spec["status_line"]),
            "write `**Status:** draft`, `**Status:** approved` or "
            "`**Status:** approved YYYY-MM-DD`",
        )


def _check_spec_ids(spec, slug, location, spec_report):
    """Report duplicate, recycled and unrecognised relisted IDs in one spec."""
    for requirement_id in sorted(set(spec["duplicate_ids"])):
        spec_report.add_error(
            "dup-id",
            "ID %s defined more than once (active) in %s." % (requirement_id, slug),
            "%s:%d" % (location, spec["duplicate_ids"][requirement_id]),
            "give the second definition of %s the next free id, %s"
            % (requirement_id, _get_next_free(spec, requirement_id)),
        )
    recycled_ids = spec["removed_ids"] & set(spec["active_ids"])
    for requirement_id in sorted(recycled_ids):
        spec_report.add_error(
            "recycled-id",
            "ID %s is marked REMOVED but also appears active." % requirement_id,
            "%s:%d" % (location, spec["active_ids"][requirement_id]),
            "a retired id is never reused: give the new requirement %s"
            % _get_next_free(spec, requirement_id),
        )
    for requirement_id in sorted(spec["relisted_nfrs"]):
        spec_report.add_info(
            "nfr-relisted",
            "%s is listed twice but under no recognised 'NFRs Validated "
            "Outside Code' heading, so it is NOT exempt from "
            "IMPLEMENTS:/COVERS:." % requirement_id,
            location,
        )


def _get_next_free(spec, requirement_id):
    """Return the next free ID with the same prefix as `requirement_id`."""
    used_ids = set(spec["active_ids"]) | spec["removed_ids"]
    return get_next_id(used_ids, requirement_id.split("-")[0])
