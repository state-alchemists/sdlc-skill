"""Feature Key resolution, spec hygiene, and test-plan resolution."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: SPECSTATUS:REQ-003, VAL:REQ-008, VAL:REQ-009

from __future__ import annotations

import os

from sdlc.traceability.base import Report, read_file_text
from sdlc.traceability.ears import check_ears_syntax
from sdlc.traceability.files import get_plan_ids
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
        check_ears_syntax(spec["requirement_texts"], location, spec_report)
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
            location,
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
            location,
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
    spec["test_ids"] = set(plan_line_by_id)


def _parse_one_spec(slug, spec_path, location, spec_report, config):
    """Read and parse one spec; report read and fence problems. Returns (spec, key)."""
    text = read_file_text(spec_path)
    if text is None:
        spec_report.add_error("read", "Could not read spec", location)
        return None, None
    spec = parse_spec(text, config)
    if spec["unclosed_fence_line"]:
        spec_report.add_warning(
            "unclosed-fence",
            "Unclosed code fence opened at line %d — everything below it is "
            "ignored, so any requirement, NFR or test-plan row after that "
            "line is invisible to the validator. Close the fence."
            % spec["unclosed_fence_line"],
            location,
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
        )


def _check_spec_status(spec, location, spec_report):
    """spec-status — the `**Status:**` line holds a value the grammar allows."""
    if spec["status_error"]:
        spec_report.add_error("spec-status", spec["status_error"], location)


def _check_spec_ids(spec, slug, location, spec_report):
    """Report duplicate, recycled and unrecognised relisted IDs in one spec."""
    for requirement_id in sorted(set(spec["duplicate_ids"])):
        spec_report.add_error(
            "dup-id",
            "ID %s defined more than once (active) in %s." % (requirement_id, slug),
            location,
        )
    recycled_ids = spec["removed_ids"] & set(spec["active_ids"])
    for requirement_id in sorted(recycled_ids):
        spec_report.add_error(
            "recycled-id",
            "ID %s is marked REMOVED but also appears active." % requirement_id,
            location,
        )
    for requirement_id in sorted(spec["relisted_nfrs"]):
        spec_report.add_info(
            "nfr-relisted",
            "%s is listed twice but under no recognised 'NFRs Validated "
            "Outside Code' heading, so it is NOT exempt from "
            "IMPLEMENTS:/COVERS:." % requirement_id,
            location,
        )
