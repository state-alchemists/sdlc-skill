"""Case structure and `checks.json` linting for `evals/run.py`."""

# SPEC: .sdlc/specs/eval-runner/spec.md
# IMPLEMENTS: EVAL:REQ-001, EVAL:REQ-002, EVALJUDGE:REQ-003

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
RUBRIC_KEYS = {"case", "criteria"}
KNOWN_CRITERION_KEYS = {
    "id",
    "description",
    "statement",
    "files",
    "severity",
    "guidance",
}
CRITERION_ID_PATTERN = re.compile(r"^[A-Z][A-Z0-9_-]*$")


def get_case_problems(case_directory):
    """Return a list of structural problems for one case (empty means clean)."""
    problems = []
    for required_file in REQUIRED_CASE_FILES:
        if not os.path.exists(os.path.join(case_directory, required_file)):
            problems.append("missing %s" % required_file)
    problems.extend(get_rubric_problems(case_directory))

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


def get_rubric_problems(case_directory):
    """Return a list of problems with one case's judged criteria."""
    rubric_path = os.path.join(case_directory, "rubric.json")
    if not os.path.exists(rubric_path):
        return ["missing rubric.json"]
    try:
        with open(rubric_path, encoding="utf-8") as file_handle:
            rubric_data = json.load(file_handle)
    except (ValueError, OSError) as error:
        return ["rubric.json not valid JSON: %s" % error]

    problems = []
    for key in sorted(set(rubric_data) - RUBRIC_KEYS):
        problems.append("rubric.json: unknown key %r" % key)
    criteria = rubric_data.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        return problems + ["rubric.json has no non-empty 'criteria' list"]
    seen_ids = set()
    for index, criterion in enumerate(criteria):
        problems.extend(get_criterion_problems(criterion, index, seen_ids))
    return problems


def get_criterion_problems(criterion, index, seen_ids):
    """Return a list of problems with one judged criterion."""
    if not isinstance(criterion, dict):
        return ["criterion #%d: not an object" % index]
    problems = []
    criterion_id = criterion.get("id")
    if not isinstance(criterion_id, str) or not CRITERION_ID_PATTERN.match(
        criterion_id
    ):
        problems.append("criterion #%d: bad id %r" % (index, criterion_id))
    elif criterion_id in seen_ids:
        problems.append("criterion #%d: duplicate id %r" % (index, criterion_id))
    else:
        seen_ids.add(criterion_id)
    statement = criterion.get("statement")
    if not isinstance(statement, str) or len(statement.strip()) < 10:
        problems.append("criterion #%d: statement must be a sentence" % index)
    files_value = criterion.get("files")
    if files_value is not None and (
        not isinstance(files_value, list)
        or not all(isinstance(item, str) for item in files_value)
    ):
        problems.append("criterion #%d: files must be a list of globs" % index)
    severity = criterion.get("severity", "error")
    if severity not in KNOWN_SEVERITIES:
        problems.append("criterion #%d: bad severity %r" % (index, severity))
    if "guidance" in criterion and not isinstance(criterion["guidance"], str):
        problems.append("criterion #%d: guidance must be a string" % index)
    for key in sorted(set(criterion) - KNOWN_CRITERION_KEYS):
        problems.append("criterion #%d: unknown key %r" % (index, key))
    return problems
