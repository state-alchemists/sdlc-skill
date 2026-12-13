"""Parsing a `spec.md` into IDs, texts, citations, and its test plan."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: VAL:REQ-010, VAL:REQ-011, VAL:REQ-020

from __future__ import annotations

import os
import re

from sdlc.traceability.base import read_file_text
from sdlc.traceability.config import get_default_config
from sdlc.traceability.files import (
    get_declared_heading_match,
    get_heading_title,
    scan_code_fences,
)
from sdlc.traceability.patterns import (
    AC_CITATION_PATTERN,
    AC_DEFINITION_PATTERN,
    CITATION_PATTERN,
    FEATURE_KEY_LINE_PATTERN,
    FEATURE_KEY_PATTERN,
    FUNCTIONAL_OUTSIDE_CODE_HEADING_PATTERN,
    OUTSIDE_CODE_HEADING_PATTERN,
    REMOVED_MARKER_PATTERN,
    REQUIREMENT_LINE_PATTERN,
    TEST_ID_PATTERN,
    TEST_PLAN_HEADING_PATTERN,
)


def is_matching_heading(heading, pattern, extra_headings):
    """True when a heading matches the built-in pattern or a project-declared one."""
    title = get_heading_title(heading)
    return bool(pattern.search(heading)) or any(
        title == get_heading_title(declared) for declared in extra_headings
    )


def parse_spec(text, config=None):
    """Parse a spec.md into its feature key, requirement IDs, texts, and test plan.

    Fenced blocks are blanked first (preserving line count), so an example of
    the REMOVED form inside a fence is not read as a definition.
    """
    text, unclosed_fence_line = scan_code_fences(text)
    headings = (config or get_default_config())["headings"]
    collected = _collect_spec_definitions(text, headings)
    feature_key_match = FEATURE_KEY_PATTERN.search(text)
    declared_key_match = FEATURE_KEY_LINE_PATTERN.search(text)
    test_plan_text = get_test_plan_section(text, headings["test_plan"])
    return {
        "feature_key": feature_key_match.group(1) if feature_key_match else None,
        "declared_feature_key_token": (
            declared_key_match.group(1) if declared_key_match else None
        ),
        "ac_citations": collected["ac_citations"],
        "active_ids": collected["active_ids"],
        "duplicate_ids": collected["duplicate_ids"],
        "removed_ids": collected["removed_ids"],
        "requirement_texts": collected["requirement_texts"],
        "outside_code_nfrs": collected["outside_code_nfrs"],
        "outside_code_requirements": collected["outside_code_requirements"],
        "misplaced_exemptions": collected["misplaced_exemptions"],
        "relisted_nfrs": collected["relisted_nfrs"] - collected["outside_code_nfrs"],
        "test_plan_text": test_plan_text,
        "test_ids": set(TEST_ID_PATTERN.findall(test_plan_text)),
        "unclosed_fence_line": unclosed_fence_line,
    }


def get_requirement_text(remainder):
    """Return the requirement prose that follows the ID and its optional citation.

    Positional, not split on a colon: `SHALL set Retry-After: 30` keeps its 30.
    """
    return CITATION_PATTERN.sub("", remainder, count=1).lstrip(" \t:\u2014-").strip()


def get_requirement_citation(remainder):
    """Return the `(AC-NNN)` citation that precedes the requirement prose, or ''.

    Read positionally, so a citation with no colon after it is still checked.
    """
    citation_match = CITATION_PATTERN.match(remainder)
    return citation_match.group(1) if citation_match else ""


def get_test_plan_section(text, extra_headings=()):
    """Return the text under the spec's test-plan heading, or '' if absent."""
    heading_match = TEST_PLAN_HEADING_PATTERN.search(text)
    if not heading_match:
        heading_match = get_declared_heading_match(text, extra_headings)
    if not heading_match:
        return ""
    section_start = heading_match.end()
    heading_level = len(heading_match.group(0).split()[0])
    next_heading = re.compile(r"^#{1,%d}\s+" % heading_level, re.M)
    next_match = next_heading.search(text, section_start)
    return (
        text[section_start : next_match.start()] if next_match else text[section_start:]
    )


def get_spec_paths_by_slug(root):
    """Return {slug: spec_path} across the canonical and legacy spec locations."""
    spec_paths_by_slug = {}
    for base in (os.path.join(root, ".sdlc", "specs"), os.path.join(root, "specs")):
        if not os.path.isdir(base):
            continue
        for slug in sorted(os.listdir(base)):
            spec_path = os.path.join(base, slug, "spec.md")
            if os.path.exists(spec_path) and slug not in spec_paths_by_slug:
                spec_paths_by_slug[slug] = spec_path
    return spec_paths_by_slug


def find_first_existing_path(*paths):
    """Return the first path that exists, else None."""
    for path in paths:
        if path and os.path.exists(path):
            return path
    return None


def check_ac_citations(
    root, specs_by_slug, spec_paths_by_slug, report, is_whole_project=True
):
    """ac-citation, ac-uncited — requirements and the brief's ACs agree.

    Every `AC-*` a requirement cites must exist in the brief (catches an AC
    renumbered upstream). On a whole-project run, every AC no active
    requirement cites is reported as INFO: usually unspecified backlog, so it
    must not fail --strict. Skipped when there is no brief.
    """
    brief = _load_brief(root, report)
    if brief is None:
        return
    brief_location, defined_ac_ids = brief
    _report_undefined_ac_citations(
        root, specs_by_slug, spec_paths_by_slug, defined_ac_ids, brief_location, report
    )
    if not is_whole_project:
        return
    _report_uncited_acs(specs_by_slug, defined_ac_ids, brief_location, report)


def _collect_spec_definitions(text, headings):
    """Walk the spec once, recording active, removed, duplicate and exempt IDs."""
    state = {
        "active_ids": {},
        "headings_by_id": {},
        "duplicate_ids": [],
        "removed_ids": set(),
        "relisted_nfrs": set(),
        "requirement_texts": {},
        "ac_citations": {},
        "outside_code_nfrs": set(),
        "outside_code_requirements": set(),
        "misplaced_exemptions": set(),
        "current_heading": "",
        "is_outside_code_section": False,
        "is_functional_exemption_section": False,
    }
    for line_number, line in enumerate(text.splitlines(), 1):
        _read_spec_line(line, line_number, headings, state)
    return state


def _read_spec_line(line, line_number, headings, state):
    """Update `state` from one spec line: a heading or a requirement definition."""
    stripped_line = line.strip()
    if stripped_line.startswith("#"):
        state["current_heading"] = stripped_line
        state["is_outside_code_section"] = is_matching_heading(
            stripped_line, OUTSIDE_CODE_HEADING_PATTERN, headings["outside_code"]
        )
        state["is_functional_exemption_section"] = is_matching_heading(
            stripped_line,
            FUNCTIONAL_OUTSIDE_CODE_HEADING_PATTERN,
            headings["outside_code_functional"],
        )
    definition_match = REQUIREMENT_LINE_PATTERN.match(line)
    if not definition_match:
        return
    requirement_id, remainder = definition_match.group(1), definition_match.group(2)
    if REMOVED_MARKER_PATTERN.match(get_requirement_text(remainder)):
        state["removed_ids"].add(requirement_id)
        return
    if state["is_outside_code_section"] and requirement_id.startswith("NFR-"):
        state["outside_code_nfrs"].add(requirement_id)
    if state["is_outside_code_section"] and requirement_id.startswith("REQ-"):
        state["misplaced_exemptions"].add(requirement_id)
    if state["is_functional_exemption_section"]:
        state["outside_code_requirements"].add(requirement_id)
        state["misplaced_exemptions"].discard(requirement_id)
    if requirement_id in state["active_ids"]:
        _mark_repeated_id(requirement_id, state)
        return
    state["active_ids"][requirement_id] = line_number
    state["headings_by_id"][requirement_id] = state["current_heading"]
    if requirement_id.startswith("REQ-"):
        state["requirement_texts"][requirement_id] = get_requirement_text(remainder)
        state["ac_citations"][requirement_id] = set(
            AC_CITATION_PATTERN.findall(get_requirement_citation(remainder))
        )


def _mark_repeated_id(requirement_id, state):
    """Classify a repeated definition as a duplicate, a relisted NFR, or benign."""
    if state["headings_by_id"].get(requirement_id) == state["current_heading"]:
        state["duplicate_ids"].append(requirement_id)
    elif (
        requirement_id.startswith("NFR-")
        and requirement_id not in state["outside_code_nfrs"]
    ):
        state["relisted_nfrs"].add(requirement_id)


def _load_brief(root, report):
    """Read the problem brief and return `(location, defined AC ids)`, or None."""
    brief_path = find_first_existing_path(
        os.path.join(root, ".sdlc", "requirements", "problem-brief.md"),
        os.path.join(root, "requirements", "problem-brief.md"),
    )
    if not brief_path:
        return None
    brief_location = os.path.relpath(brief_path, root)
    brief_text, unclosed_fence_line = scan_code_fences(read_file_text(brief_path) or "")
    if unclosed_fence_line:
        report.add_warning(
            "unclosed-fence",
            "Unclosed code fence opened at line %d — every AC defined "
            "below it is invisible, so a requirement citing one reports "
            "as citing an AC the brief does not define." % unclosed_fence_line,
            brief_location,
        )
    defined_ac_ids = set(AC_DEFINITION_PATTERN.findall(brief_text))
    if not defined_ac_ids:
        return None
    return brief_location, defined_ac_ids


def _report_undefined_ac_citations(
    root, specs_by_slug, spec_paths_by_slug, defined_ac_ids, brief_location, report
):
    """Report each cited AC the brief does not define."""
    for slug, spec in sorted(specs_by_slug.items()):
        location = os.path.relpath(spec_paths_by_slug[slug], root)
        for requirement_id, cited_ac_ids in sorted(spec["ac_citations"].items()):
            for ac_id in sorted(cited_ac_ids - defined_ac_ids):
                report.add_error(
                    "ac-citation",
                    "%s cites %s, which %s does not define."
                    % (requirement_id, ac_id, brief_location),
                    location,
                )


def _report_uncited_acs(specs_by_slug, defined_ac_ids, brief_location, report):
    """Report each brief AC no active requirement cites."""
    cited_ac_ids = set()
    for spec in specs_by_slug.values():
        for ac_ids in spec["ac_citations"].values():
            cited_ac_ids |= ac_ids
    for ac_id in sorted(defined_ac_ids - cited_ac_ids):
        report.add_info(
            "ac-uncited",
            "%s is cited by no active requirement — not yet specified, or "
            "dropped from every spec." % ac_id,
            brief_location,
        )
