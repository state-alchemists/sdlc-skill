"""Case structure and `checks.json` linting for `evals/run.py`."""

# SPEC: .sdlc/specs/eval-runner/spec.md
# IMPLEMENTS: EVAL:REQ-001, EVAL:REQ-002

from __future__ import annotations

import json
import os
import re

CHECK_TYPES = {
    "file_exists",
    "file_absent",
    "glob_exists",
    "glob_contains_regex",
    "contains_regex",
    "absent_regex",
    "min_matches",
    "max_matches",
}
PATTERN_CHECK_TYPES = {
    "contains_regex",
    "absent_regex",
    "glob_contains_regex",
    "min_matches",
    "max_matches",
}
GLOB_CHECK_TYPES = {"glob_exists", "glob_contains_regex"}
KNOWN_CHECK_KEYS = {
    "id",
    "description",
    "type",
    "target_file",
    "pattern",
    "min_count",
    "max_count",
    "severity",
}
KNOWN_SEVERITIES = {"error", "warning"}
REQUIRED_CASE_FILES = ("input.md", "rubric.md")


def get_case_problems(case_directory):
    """Return a list of structural problems for one case (empty means clean)."""
    problems = []
    for required_file in REQUIRED_CASE_FILES:
        if not os.path.exists(os.path.join(case_directory, required_file)):
            problems.append("missing %s" % required_file)

    checks_path = os.path.join(case_directory, "checks.json")
    if not os.path.exists(checks_path):
        return problems
    try:
        with open(checks_path, encoding="utf-8") as file_handle:
            case_data = json.load(file_handle)
    except (ValueError, OSError) as error:
        problems.append("checks.json not valid JSON: %s" % error)
        return problems

    checks = case_data.get("checks")
    if not isinstance(checks, list):
        problems.append("checks.json has no 'checks' list")
        return problems
    for index, check in enumerate(checks):
        problems.extend(get_check_problems(check, index))
    return problems


def get_check_problems(check, index):
    """Return a list of problems with one check definition."""
    problems = []
    check_type = check.get("type")
    if check_type not in CHECK_TYPES:
        problems.append("check #%d: bad type %r" % (index, check_type))
    if not check.get("target_file"):
        problems.append("check #%d: missing target_file" % index)
    if check_type in PATTERN_CHECK_TYPES and not check.get("pattern"):
        problems.append("check #%d: missing pattern" % index)
    if check_type == "min_matches" and not isinstance(check.get("min_count"), int):
        problems.append("check #%d: min_matches needs integer min_count" % index)
    if check_type == "max_matches" and not isinstance(check.get("max_count"), int):
        problems.append("check #%d: max_matches needs integer max_count" % index)
    # An unknown key is usually a typo, which would silently drop a threshold.
    for key in sorted(set(check) - KNOWN_CHECK_KEYS):
        problems.append("check #%d: unknown key %r" % (index, key))
    severity = check.get("severity", "error")
    if severity not in KNOWN_SEVERITIES:
        problems.append("check #%d: bad severity %r" % (index, severity))
    # Compiled at lint time so an invalid pattern fails here, not at grading.
    if check.get("pattern"):
        try:
            re.compile(check["pattern"])
        except re.error as error:
            problems.append(
                "check #%d: bad regex %r (%s)" % (index, check["pattern"], error)
            )
    return problems
