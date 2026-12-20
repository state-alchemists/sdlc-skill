"""The sentences that tell a reader how to clear a coverage finding."""

# SPEC: .sdlc/specs/fix-hints/spec.md
# IMPLEMENTS: FIX:REQ-005, FIX:REQ-006, FIX:REQ-010

from __future__ import annotations

import re
from typing import Dict, Iterable, List


def get_trace_fix(kind: str, spec: Dict, requirement_id: str) -> str:
    """Name the `sdlc tag` command to run, and the Code Layout paths for source."""
    key = spec["feature_key"]
    if kind == "IMPLEMENTS":
        paths = ", ".join(spec["layout_paths"])
        where = " (declared in Code Layout: %s)" % paths if paths else ""
        return "run `sdlc tag <file> %s:%s` on the source file that implements it%s" % (
            key,
            requirement_id,
            where,
        )
    ids = [requirement_id] + get_plan_ids_for(spec, requirement_id)
    tag = " ".join("%s:%s" % (key, item) for item in ids)
    return "run `sdlc tag <file> %s` on the test that checks it" % tag


def get_uncovered_test_fix(
    spec: Dict, test_id: str, covering_paths: Iterable[str]
) -> str:
    """Name `sdlc tag <test file>` when one file already covers the row's requirement."""
    key = spec["feature_key"]
    paths = sorted(set(covering_paths))
    if len(paths) == 1:
        return "run `sdlc tag %s %s:%s`, the test file that already covers it" % (
            paths[0],
            key,
            test_id,
        )
    return (
        "add `%s:%s` to the `COVERS:` header of the test that implements that row"
        % (
            key,
            test_id,
        )
    )


def get_draft_fix(slug: str, tagged_path: str) -> str:
    """Name the approve command for a draft spec whose code already carries its tags."""
    return "run `sdlc spec approve %s`, or remove the tags from %s" % (
        slug,
        tagged_path,
    )


def get_plan_row_requirements(spec: Dict, test_id: str) -> List[str]:
    """Return the requirement IDs the plan row `test_id` cites, sorted."""
    row = get_plan_row(spec, spec["plan_lines"][test_id])
    return sorted(set(re.findall(r"\b(?:REQ|NFR)-\d+\b", row)))


def get_plan_ids_for(spec: Dict, requirement_id: str) -> List[str]:
    """Return the plan row IDs whose row cites `requirement_id`, sorted."""
    pattern = re.compile(r"\b%s\b" % re.escape(requirement_id))
    return sorted(
        test_id
        for test_id, line in spec["plan_lines"].items()
        if pattern.search(get_plan_row(spec, line))
    )


def get_plan_row(spec: Dict, line_number: int) -> str:
    """Return the text of the plan row at file line `line_number`, or ''."""
    plan_lines = spec["test_plan_text"].splitlines()
    index = line_number - spec["plan_first_line"]
    return plan_lines[index] if 0 <= index < len(plan_lines) else ""
