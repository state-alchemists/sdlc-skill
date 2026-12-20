"""Requirement and test-plan coverage, and what a draft spec is still missing."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: SPECSTATUS:REQ-004, SPECSTATUS:REQ-005, SPECSTATUS:REQ-006,
#   VAL:REQ-001, VAL:REQ-002, VAL:REQ-003, VAL:REQ-024, FIX:REQ-004, FIX:REQ-005,
#   FIX:REQ-006

from __future__ import annotations

import os
import re

from sdlc.spec_status import STATUS_DRAFT
from sdlc.traceability.base import LINE_COMMENT_LEADERS_BY_EXTENSION, Report
from sdlc.traceability.files import get_next_id
from sdlc.traceability.patterns import REQUIREMENT_ID_PATTERN
from sdlc.traceability.tags import get_misplaced_hint, is_misplaced_tag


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
    leaders = _get_comment_leaders(tags)
    for slug, spec in specs_by_slug.items():
        location = os.path.relpath(spec_paths_by_slug[slug], root)
        # A draft's missing code is counted, not failed: its findings go to a
        # scratch report first.
        is_draft = spec["status"] == STATUS_DRAFT
        spec_report = Report() if is_draft else report
        _report_requirements(
            spec, location, counted_targets, misplaced_paths, spec_report, leaders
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


def _report_requirements(
    spec, location, counted_targets, misplaced_paths, report, leaders
):
    """Report exemptions, missing implementation/test tags, and plan rows per spec."""
    feature_key = spec["feature_key"]
    for requirement_id in sorted(spec["active_ids"]):
        line_location = "%s:%d" % (location, spec["active_ids"][requirement_id])
        if _report_exemption(feature_key, requirement_id, spec, line_location, report):
            continue
        _report_missing_tags(
            spec,
            requirement_id,
            counted_targets,
            misplaced_paths,
            line_location,
            report,
            leaders,
        )
        _report_plan_reference(requirement_id, spec, report, line_location)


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
            "move %s under `## Requirements With No In-Code Verification`, or "
            "write a test that COVERS it" % requirement_id,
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
    spec, requirement_id, counted_targets, misplaced_paths, location, report, leaders
):
    """Report each missing IMPLEMENTS/COVERS header, naming a misplaced tag."""
    feature_key = spec["feature_key"]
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
            _get_trace_fix(kind, spec, requirement_id, leaders[kind]),
        )


def _get_trace_fix(kind, spec, requirement_id, leader):
    """Name the exact tag line to add, and the Code Layout paths for source."""
    key = spec["feature_key"]
    if kind == "IMPLEMENTS":
        paths = ", ".join(spec["layout_paths"])
        where = " (declared in Code Layout: %s)" % paths if paths else ""
        return "add `%s IMPLEMENTS: %s:%s` to the source file that implements it%s" % (
            leader,
            key,
            requirement_id,
            where,
        )
    ids = [requirement_id] + _get_plan_ids_for(spec, requirement_id)
    tag = ", ".join("%s:%s" % (key, item) for item in ids)
    return "add `%s COVERS: %s` to the test that checks it" % (leader, tag)


def _get_plan_ids_for(spec, requirement_id):
    """Return the plan row IDs whose row cites `requirement_id`, sorted."""
    plan_lines = spec["test_plan_text"].splitlines()
    pattern = re.compile(r"\b%s\b" % re.escape(requirement_id))
    return sorted(
        test_id
        for test_id, line in spec["plan_lines"].items()
        if pattern.search(_get_plan_line(spec, plan_lines, line))
    )


def _get_plan_line(spec, plan_lines, line_number):
    """Return the text of the plan row at file line `line_number`, or ''."""
    index = line_number - spec["plan_first_line"]
    return plan_lines[index] if 0 <= index < len(plan_lines) else ""


def _get_comment_leaders(tags):
    """Return the line-comment leader of the first tagged file of each kind, else `#`."""
    leaders = {}
    for kind in ("IMPLEMENTS", "COVERS"):
        paths = sorted(tag.relative_path for tag in tags if tag.kind == kind)
        extension = os.path.splitext(paths[0])[1].lower() if paths else ""
        leaders[kind] = (LINE_COMMENT_LEADERS_BY_EXTENSION.get(extension) or ["#"])[0]
    return leaders


def _report_plan_reference(requirement_id, spec, report, location):
    """Warn when a requirement is absent from its spec's test plan."""
    test_plan_text = spec["test_plan_text"]
    is_planned = re.search(r"\b%s\b" % re.escape(requirement_id), test_plan_text)
    if requirement_id.startswith("REQ-") and test_plan_text and not is_planned:
        report.add_warning(
            "plan-coverage",
            "%s not referenced by any row in the test plan." % requirement_id,
            location,
            "add a row `| %s | %s | <test name> | <scenario> |` under `## Test Plan`"
            % (get_next_id(spec["test_ids"], "UT"), requirement_id),
        )


def _report_plan_rows(slug, spec, report):
    """Report test-plan rows that name a removed or undefined requirement."""
    test_plan_text = spec["test_plan_text"]
    plan_lines = test_plan_text.splitlines()
    for referenced_id in sorted(set(REQUIREMENT_ID_PATTERN.findall(test_plan_text))):
        pattern = re.compile(r"\b%s\b" % re.escape(referenced_id))
        row_line = next(
            (
                spec["plan_first_line"] + offset
                for offset, line in enumerate(plan_lines)
                if pattern.search(line)
            ),
            spec["plan_first_line"],
        )
        location = "%s:%d" % (spec["test_plan_location"], row_line)
        if referenced_id in spec["removed_ids"]:
            report.add_error(
                "plan-stale-row",
                "The test plan references %s, which is REMOVED. "
                "Delete the row — the requirement it planned is "
                "retired." % referenced_id,
                location,
                "delete the plan row on line %d: %s is retired"
                % (row_line, referenced_id),
            )
        elif referenced_id not in spec["active_ids"]:
            report.add_error(
                "plan-unknown-row",
                "The test plan references %s, which feature '%s' "
                "does not define." % (referenced_id, slug),
                location,
                "change the row on line %d to cite a requirement that %s defines, or "
                "delete it" % (row_line, slug),
            )


def _report_uncovered_tests(feature_key, spec, counted_targets, report):
    """Warn about a planned test id that no test file COVERS."""
    for test_id in sorted(spec["test_ids"]):
        if (feature_key, test_id) not in counted_targets["COVERS"]:
            row_line = spec["plan_lines"][test_id]
            report.add_warning(
                "plan-test-uncovered",
                "%s is planned in the test plan but no test file "
                "COVERS it." % test_id,
                "%s:%d" % (spec["test_plan_location"], row_line),
                "add `%s:%s` to the `COVERS:` header of the test that implements "
                "that row" % (feature_key, test_id),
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
            (
                "%s:%d" % (location, spec["status_line"])
                if spec["status_line"]
                else location
            ),
            "change line %d to `**Status:** approved`, or remove the tags from %s"
            % (spec["status_line"], tagged_paths[0]),
        )
