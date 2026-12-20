"""`sdlc validate` orchestration: run every check and emit the report."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: VAL:REQ-004, VAL:REQ-005, VAL:REQ-007, VAL:NFR-001

from __future__ import annotations

import argparse
import os

from sdlc.spec_status import get_spec_summaries
from sdlc.traceability.base import (
    CONFIG_RELATIVE_PATH,
    EXIT_CLEAN,
    EXIT_ERRORS,
    EXIT_WARNINGS,
    Report,
    emit_json_report,
    emit_text_report,
)
from sdlc.traceability.config import check_legacy_layout, load_config
from sdlc.traceability.coverage import (
    check_requirement_coverage,
    check_skipped_covers,
)
from sdlc.traceability.spec_key import check_spec_hygiene
from sdlc.traceability.spec_parse import check_ac_citations, get_spec_paths_by_slug
from sdlc.traceability.tags import (
    check_tag_roles,
    check_tag_targets,
    collect_traceability_tags,
    get_valid_tag_targets,
)


def main(argv=None):
    """Parse arguments, validate the project, emit the report, return an exit code."""
    parser = argparse.ArgumentParser(
        description="Validate SDLC traceability, EARS, and ID hygiene."
    )
    parser.add_argument("--root", default=".", help="project root (default: .)")
    parser.add_argument("--feature", default=None, help="restrict to one feature slug")
    parser.add_argument(
        "--strict", action="store_true", help="warnings exit non-zero too"
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument(
        "--verbose", action="store_true", help="print every INFO finding, not a summary"
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="skip files matching this glob when scanning for tags (repeatable)",
    )
    parser.add_argument(
        "--relax-tag-roles",
        action="store_true",
        help="migration ramp: count IMPLEMENTS:/COVERS: from any file and report "
        "a misplaced tag as a WARNING (same as gate.enforce_tag_roles: false)",
    )
    arguments = parser.parse_args(argv)

    root = os.path.abspath(arguments.root)
    report = validate_project(
        root,
        only_feature=arguments.feature,
        excluded_patterns=arguments.exclude,
        relax_tag_roles=arguments.relax_tag_roles,
    )

    if arguments.json:
        emit_json_report(report)
    else:
        emit_text_report(report, verbose=arguments.verbose)

    error_count, warning_count, _ = report.count_by_severity()
    if error_count:
        return EXIT_ERRORS
    if warning_count and arguments.strict:
        return EXIT_WARNINGS
    return EXIT_CLEAN


def validate_project(
    root,
    only_feature=None,
    report=None,
    excluded_patterns=(),
    config=None,
    relax_tag_roles=False,
):
    """Run every check over the project at `root` and return the filled Report.

    `only_feature` narrows what is REPORTED, not what is parsed, so the keys
    and ids of the other features stay resolvable.
    """
    report = report or Report()
    config = load_config(root, report) if config is None else config
    is_enforcing_roles = _resolve_tag_role_enforcement(config, report, relax_tag_roles)
    check_legacy_layout(root, report, config)
    specs = _collect_specs(root, only_feature, report, config)
    if specs is None:
        return report
    specs_by_slug, spec_paths_by_slug, slug_by_key, reported_slugs = specs
    tags = _run_tag_checks(
        root,
        config,
        report,
        specs_by_slug,
        slug_by_key,
        reported_slugs,
        excluded_patterns,
        only_feature,
        is_enforcing_roles,
    )
    _run_coverage_checks(
        root,
        specs_by_slug,
        spec_paths_by_slug,
        reported_slugs,
        tags,
        report,
        is_enforcing_roles,
        only_feature,
    )
    return report


def _resolve_tag_role_enforcement(config, report, relax_tag_roles):
    """Apply the role setting and make a relaxed gate a visible WARNING."""
    if relax_tag_roles:
        config["gate"]["enforce_tag_roles"] = False
    is_enforcing_roles = config["gate"]["enforce_tag_roles"]
    if not is_enforcing_roles:
        # A WARNING so the ramp stays visible and fails --strict, rather than
        # quietly becoming the permanent setting.
        report.add_warning(
            "gate-relaxed",
            "Tag-role enforcement is OFF: IMPLEMENTS:/COVERS: count "
            "from any file, so one file can satisfy both. This is the "
            "pre-migration behaviour, meant for the first pass over an "
            "existing project. Turn it back on by dropping "
            "--relax-tag-roles, or by setting gate.enforce_tag_roles "
            "to true in %s." % CONFIG_RELATIVE_PATH,
        )
    return is_enforcing_roles


def _collect_specs(root, only_feature, report, config):
    """Resolve every spec; return `(specs, paths, key index, reported slugs)` or None."""
    spec_paths_by_slug = get_spec_paths_by_slug(root)
    if not spec_paths_by_slug:
        report.add_info(
            "no-specs", "No SDLC specs found (looked in .sdlc/specs/ and specs/)."
        )
        return None
    if only_feature and only_feature not in spec_paths_by_slug:
        # An ERROR: /sdlc-review maps a clean run to APPROVE, so a mistyped slug
        # must not pass.
        report.add_error(
            "unknown-feature",
            "No spec found for feature '%s' (looked in .sdlc/specs/ "
            "and specs/). Known features: %s."
            % (only_feature, ", ".join(sorted(spec_paths_by_slug)) or "none"),
        )
        return None
    reported_slugs = {only_feature} if only_feature else set(spec_paths_by_slug)
    specs_by_slug, slug_by_key = check_spec_hygiene(
        root, spec_paths_by_slug, report, reported_slugs, config
    )
    report.specs = get_spec_summaries(specs_by_slug)
    return specs_by_slug, spec_paths_by_slug, slug_by_key, reported_slugs


def _run_tag_checks(
    root,
    config,
    report,
    specs_by_slug,
    slug_by_key,
    reported_slugs,
    excluded_patterns,
    only_feature,
    is_enforcing_roles,
):
    """Collect tags, narrow them to the reported feature, and run the tag gates."""
    tags = collect_traceability_tags(root, config, report, excluded_patterns)
    valid_targets = get_valid_tag_targets(specs_by_slug)
    reported_keys = {
        specs_by_slug[slug]["feature_key"]
        for slug in reported_slugs
        if slug in specs_by_slug
    }
    if only_feature:
        # Unkeyed tags survive the filter: they belong to no feature by
        # definition, and dropping them would report the requirement they meant
        # to cover as untraced without the warning that explains why.
        tags = [
            tag
            for tag in tags
            if tag.feature_key is None or tag.feature_key in reported_keys
        ]
    check_tag_targets(tags, valid_targets, slug_by_key, report)
    check_tag_roles(tags, report, is_enforcing_roles)
    check_skipped_covers(root, tags, report)
    return tags


def _run_coverage_checks(
    root,
    specs_by_slug,
    spec_paths_by_slug,
    reported_slugs,
    tags,
    report,
    is_enforcing_roles,
    only_feature,
):
    """Run requirement coverage and AC citations over the reported specs."""
    reported_specs = {
        slug: spec for slug, spec in specs_by_slug.items() if slug in reported_slugs
    }
    check_requirement_coverage(
        root, reported_specs, spec_paths_by_slug, tags, report, is_enforcing_roles
    )
    check_ac_citations(
        root, reported_specs, spec_paths_by_slug, report, not only_feature
    )
