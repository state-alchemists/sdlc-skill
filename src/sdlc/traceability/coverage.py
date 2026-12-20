"""Requirement coverage, AC citations, and the skipped-test warning."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: SPECSTATUS:REQ-004, SPECSTATUS:REQ-005, SPECSTATUS:REQ-006,
#   VAL:REQ-001, VAL:REQ-002, VAL:REQ-003, VAL:REQ-024

from __future__ import annotations

import os
import re

from sdlc.spec_status import STATUS_DRAFT
from sdlc.traceability.base import ROLE_TEST, Report, read_file_text
from sdlc.traceability.files import get_skip_markers
from sdlc.traceability.patterns import REQUIREMENT_ID_PATTERN, SKIP_MARKER_ESCAPE
from sdlc.traceability.tags import get_misplaced_hint, is_misplaced_tag


def check_skipped_covers(root, tags, report):
    """skipped-cover — a COVERS: header in a file whose tests are switched off.

    The gate counts a header, and a header on a skipped test is a requirement
    that is tagged rather than tested. A WARNING, not an ERROR: a file may skip
    one case and run nine, and skip shapes differ by framework and by scope, so
    the finding prints what it saw and lets the reader judge. One finding per
    file, naming the first marker and the ids that file covers.
    """
    covered_ids_by_path = {}
    for tag in tags:
        if tag.kind != "COVERS" or not tag.feature_key or tag.role != ROLE_TEST:
            continue
        covered_ids_by_path.setdefault(tag.relative_path, set()).add(tag.requirement_id)

    for relative_path, covered_ids in sorted(covered_ids_by_path.items()):
        file_text = read_file_text(os.path.join(root, relative_path))
        if file_text is None:
            continue
        extension = os.path.splitext(relative_path)[1].lower()
        markers = get_skip_markers(file_text, extension)
        if not markers:
            continue
        line_number, marker = markers[0]
        report.add_warning(
            "skipped-cover",
            "%s carries a COVERS: header and switches a test off at line %d "
            "(%s). A requirement covered only by a skipped test is tagged, not "
            "tested: check that another file covers %s, or run it. Mark the "
            "line %s when the skip is deliberate and the other tests still run."
            % (
                relative_path,
                line_number,
                marker,
                ", ".join(sorted(covered_ids)),
                SKIP_MARKER_ESCAPE,
            ),
            relative_path,
        )


def check_requirement_coverage(
    root, specs_by_slug, spec_paths_by_slug, tags, report, is_enforcing_roles=True
):
    """trace-*, plan-* — every requirement is implemented, tested, and planned.

    A misplaced tag counts only when the role gate is relaxed; either way its
    path is recorded so the coverage error can name where it actually sits.
    """
    counted_targets, misplaced_paths = _collect_counted_targets(
        tags, is_enforcing_roles
    )
    for slug, spec in specs_by_slug.items():
        location = os.path.relpath(spec_paths_by_slug[slug], root)
        # A draft's missing code is counted, not failed: its findings go to a
        # scratch report first.
        is_draft = spec["status"] == STATUS_DRAFT
        spec_report = Report() if is_draft else report
        _report_requirements(
            spec, location, counted_targets, misplaced_paths, spec_report
        )
        _report_plan_rows(slug, spec, spec_report)
        _report_uncovered_tests(spec["feature_key"], spec, counted_targets, spec_report)
        if is_draft:
            _report_draft(spec, location, tags, spec_report, report)


def _collect_counted_targets(tags, is_enforcing_roles):
    """Return counted tags per kind, plus every misplaced tag's paths by target."""
    counted_targets = {"IMPLEMENTS": set(), "COVERS": set()}
    misplaced_paths_by_target = {}
    for tag in tags:
        if tag.kind not in counted_targets or not tag.feature_key:
            continue
        target = (tag.feature_key, tag.requirement_id)
        if is_misplaced_tag(tag):
            misplaced_paths_by_target.setdefault(target + (tag.kind,), []).append(
                tag.relative_path
            )
            if is_enforcing_roles:
                continue
        counted_targets[tag.kind].add(target)
    return counted_targets, misplaced_paths_by_target


def _report_requirements(spec, location, counted_targets, misplaced_paths, report):
    """Report exemptions, missing implementation/test tags, and plan rows per spec."""
    feature_key = spec["feature_key"]
    for requirement_id in sorted(spec["active_ids"]):
        if _report_exemption(feature_key, requirement_id, spec, location, report):
            continue
        _report_missing_tags(
            feature_key,
            requirement_id,
            counted_targets,
            misplaced_paths,
            location,
            report,
        )
        _report_plan_reference(requirement_id, spec, report)


def _report_exemption(feature_key, requirement_id, spec, location, report):
    """Warn about a misplaced exemption and report a valid one; True when exempt."""
    if requirement_id in spec["misplaced_exemptions"]:
        report.add_warning(
            "exemption-heading",
            "%s:%s sits under the outside-code heading, which exempts "
            "NFR-* only. A functional requirement needs its own "
            "heading — '## Requirements With No In-Code Verification' — "
            "or a real test that COVERS it." % (feature_key, requirement_id),
            location,
        )
    if requirement_id in spec["outside_code_nfrs"]:
        exemption = "validated outside code"
    elif requirement_id in spec["outside_code_requirements"]:
        exemption = "declared to have no in-code verification"
    else:
        return False
    report.add_info(
        "outside-code",
        "%s:%s %s — exempt from IMPLEMENTS/COVERS."
        % (feature_key, requirement_id, exemption),
        location,
    )
    return True


def _report_missing_tags(
    feature_key,
    requirement_id,
    counted_targets,
    misplaced_paths,
    location,
    report,
):
    """Report each missing IMPLEMENTS/COVERS header, naming a misplaced tag."""
    for kind, check, file_kind in (
        ("IMPLEMENTS", "trace-code", "source"),
        ("COVERS", "trace-test", "test"),
    ):
        if (feature_key, requirement_id) in counted_targets[kind]:
            continue
        report.add_error(
            check,
            "%s:%s has no %s: header in any %s file.%s"
            % (
                feature_key,
                requirement_id,
                kind,
                file_kind,
                get_misplaced_hint(
                    misplaced_paths.get((feature_key, requirement_id, kind)),
                    kind,
                    file_kind,
                ),
            ),
            location,
        )


def _report_plan_reference(requirement_id, spec, report):
    """Warn when a requirement is absent from its spec's test plan."""
    test_plan_text = spec["test_plan_text"]
    is_planned = re.search(r"\b%s\b" % re.escape(requirement_id), test_plan_text)
    if requirement_id.startswith("REQ-") and test_plan_text and not is_planned:
        report.add_warning(
            "plan-coverage",
            "%s not referenced by any row in the test plan." % requirement_id,
            spec["test_plan_location"],
        )


def _report_plan_rows(slug, spec, report):
    """Report test-plan rows that name a removed or undefined requirement."""
    test_plan_text = spec["test_plan_text"]
    for referenced_id in sorted(set(REQUIREMENT_ID_PATTERN.findall(test_plan_text))):
        if referenced_id in spec["removed_ids"]:
            report.add_error(
                "plan-stale-row",
                "The test plan references %s, which is REMOVED. "
                "Delete the row — the requirement it planned is "
                "retired." % referenced_id,
                spec["test_plan_location"],
            )
        elif referenced_id not in spec["active_ids"]:
            report.add_error(
                "plan-unknown-row",
                "The test plan references %s, which feature '%s' "
                "does not define." % (referenced_id, slug),
                spec["test_plan_location"],
            )


def _report_uncovered_tests(feature_key, spec, counted_targets, report):
    """Warn about a planned test id that no test file COVERS."""
    for test_id in sorted(spec["test_ids"]):
        if (feature_key, test_id) not in counted_targets["COVERS"]:
            report.add_warning(
                "plan-test-uncovered",
                "%s is planned in the test plan but no test file "
                "COVERS it." % test_id,
                spec["test_plan_location"],
            )


def _report_draft(spec, location, tags, scratch, report):
    """trace-pending, draft-with-code — what a draft spec still lacks, and its code.

    Every finding of the scratch report passes through at its own severity,
    except the three about missing code and tests, which become one count.
    """
    pending = {"trace-code": 0, "trace-test": 0, "plan-test-uncovered": 0}
    for finding in scratch.findings:
        if finding[1] in pending:
            pending[finding[1]] += 1
        else:
            report.findings.append(finding)
    if any(pending.values()):
        report.add_info(
            "trace-pending",
            "%s is a draft with %d requirement%s with no IMPLEMENTS: header, "
            "%d with no COVERS: header and %d planned test%s that no test file "
            "COVERS. Approve it once its code exists."
            % (
                spec["feature_key"],
                pending["trace-code"],
                "" if pending["trace-code"] == 1 else "s",
                pending["trace-test"],
                pending["plan-test-uncovered"],
                "" if pending["plan-test-uncovered"] == 1 else "s",
            ),
            location,
        )
    tagged_paths = sorted(
        tag.relative_path
        for tag in tags
        if tag.feature_key == spec["feature_key"]
        and tag.kind in ("IMPLEMENTS", "COVERS")
    )
    if tagged_paths:
        report.add_warning(
            "draft-with-code",
            "%s is still a draft but %s already carries its tags. Change "
            "the spec's '**Status:**' line to approved, or drop the tags."
            % (spec["feature_key"], tagged_paths[0]),
            location,
        )
