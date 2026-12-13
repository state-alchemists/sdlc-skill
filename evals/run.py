#!/usr/bin/env python3
"""run.py — eval runner for the sdlc-* skills.

Rule-based, deterministic, stdlib only. Each golden case under evals/golden/
may carry a `checks.json` of machine-checkable assertions. Point the runner at
a directory of actual skill output and it grades each check PASS/FAIL.

USAGE
    python3 evals/run.py --list                       # list all cases
    python3 evals/run.py                              # lint: validate case structure
    python3 evals/run.py --actual DIR                 # grade all cases against DIR
    python3 evals/run.py --actual DIR --judge         # also grade the judged criteria
    python3 evals/run.py --skill sdlc-spec --actual DIR
    python3 evals/run.py --case sdlc-spec/email-verification --actual DIR

Case layout and the checks.json / rubric.json schemas are documented once,
in evals/README.md. `--judge` needs SDLC_EVAL_JUDGE_URL and
SDLC_EVAL_JUDGE_MODEL, and nothing else in CI does.

EXIT CODES
    0  all graded cases PASS (or lint clean)
    1  one or more cases FAIL, or a structural problem
    2  --judge was asked for but no endpoint is configured or it failed
"""

# SPEC: .sdlc/specs/eval-runner/spec.md
# IMPLEMENTS: EVAL:REQ-003, EVAL:REQ-004, EVAL:REQ-005, EVAL:REQ-006, EVAL:REQ-007, EVAL:NFR-001, EVALJUDGE:REQ-001, EVALJUDGE:REQ-002, EVALJUDGE:REQ-006

import argparse
import glob
import json
import os
import re
import sys

import judge
from case_definition import (
    GLOB_CHECK_TYPES,
    get_case_problems,
    get_check_problems,
    get_criterion_problems,
)

EXIT_PASS, EXIT_FAIL, EXIT_UNAVAILABLE = 0, 1, 2
VERDICT_RANK = {"SKIP": 0, "PASS": 1, "PARTIAL": 2, "FAIL": 3}

GOLDEN_DIRECTORY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden")


def main(argv=None):
    """Parse arguments, then list, lint, or grade the selected cases."""
    parser = argparse.ArgumentParser(description="Eval runner for sdlc-* skills.")
    parser.add_argument("--list", action="store_true", help="list cases and exit")
    parser.add_argument("--skill", help="restrict to one skill (e.g. sdlc-spec)")
    parser.add_argument("--case", help="restrict to one case (skill/case-name)")
    parser.add_argument("--actual", help="directory of skill output to grade")
    parser.add_argument(
        "--judge", action="store_true", help="also grade rubric.json criteria"
    )
    arguments = parser.parse_args(argv)

    cases = get_selected_cases(arguments.skill, arguments.case)
    if not cases:
        print("No matching cases.")
        return EXIT_FAIL

    if arguments.list:
        return list_cases(cases)
    if not arguments.actual:
        return lint_cases(cases)

    judge_config = None
    if arguments.judge:
        judge_config = judge.read_judge_config()
        if judge_config is None:
            print(
                "Judge unavailable: set %s and %s to grade the judged criteria."
                % (judge.JUDGE_URL_VARIABLE, judge.JUDGE_MODEL_VARIABLE)
            )
            return EXIT_UNAVAILABLE
    try:
        return grade_cases(cases, os.path.abspath(arguments.actual), judge_config)
    except judge.JudgeUnavailable as error:
        print("Judge unavailable: %s" % error)
        return EXIT_UNAVAILABLE


def get_selected_cases(skill_filter, case_filter):
    """Return the golden cases matching the filters, as (skill, name, path)."""
    cases = get_golden_cases()
    if skill_filter:
        cases = [case for case in cases if case[0] == skill_filter]
    if case_filter:
        cases = [case for case in cases if "%s/%s" % (case[0], case[1]) == case_filter]
    return cases


def get_golden_cases():
    """Return every (skill, case_name, case_directory) under evals/golden/."""
    cases = []
    if not os.path.isdir(GOLDEN_DIRECTORY):
        return cases
    for skill in sorted(os.listdir(GOLDEN_DIRECTORY)):
        skill_directory = os.path.join(GOLDEN_DIRECTORY, skill)
        if not os.path.isdir(skill_directory):
            continue
        for case_name in sorted(os.listdir(skill_directory)):
            case_directory = os.path.join(skill_directory, case_name)
            if os.path.isdir(case_directory):
                cases.append((skill, case_name, case_directory))
    return cases


def list_cases(cases):
    """Print each case and which grading layers it carries."""
    for skill, case_name, case_directory in cases:
        has_checks = os.path.exists(os.path.join(case_directory, "checks.json"))
        has_rubric = os.path.exists(os.path.join(case_directory, "rubric.json"))
        print(
            "%s/%s  [%s]"
            % (skill, case_name, describe_grading_layers(has_checks, has_rubric))
        )
    return EXIT_PASS


def describe_grading_layers(has_checks, has_rubric):
    """Name the grading layers a case carries."""
    if has_checks and has_rubric:
        return "checks.json + rubric.json"
    if has_checks:
        return "checks.json"
    return "rubric.json" if has_rubric else "nothing to grade"


def lint_cases(cases):
    """Validate every case's structure without grading anything."""
    problem_count = 0
    for skill, case_name, case_directory in cases:
        problems = get_case_problems(case_directory)
        if problems:
            problem_count += 1
            print("LINT FAIL %s/%s: %s" % (skill, case_name, "; ".join(problems)))
        else:
            print("LINT OK   %s/%s" % (skill, case_name))
    print("\n%d case(s), %d with problems" % (len(cases), problem_count))
    return EXIT_FAIL if problem_count else EXIT_PASS


def grade_cases(cases, actual_directory, judge_config=None):
    """Grade every case against the produced output and print the results."""
    has_failure = False
    for skill, case_name, case_directory in cases:
        verdict, results = grade_case(case_directory, actual_directory, judge_config)
        print("\n=== %s/%s: %s ===" % (skill, case_name, verdict))
        for check_id, is_passing, detail in results:
            print(
                "  [%s] %s  %s" % ("PASS" if is_passing else "FAIL", check_id, detail)
            )
        if verdict == "FAIL":
            has_failure = True
    print("\nOverall: %s" % ("FAIL" if has_failure else "PASS"))
    return EXIT_FAIL if has_failure else EXIT_PASS


def grade_case(case_directory, actual_directory, judge_config=None):
    """Grade one case, returning (verdict, results) with verdict PASS/FAIL/PARTIAL/SKIP."""
    verdict, results = grade_deterministic_checks(case_directory, actual_directory)
    verdicts = [verdict]
    if judge_config is not None:
        judged_verdict, judged_results = judge.run_judge_on_case(
            case_directory, actual_directory, judge_config
        )
        verdicts.append(judged_verdict)
        results.extend(judged_results)
    return (combine_verdicts(verdicts), results)


def combine_verdicts(verdicts):
    """Return the worst verdict in `verdicts`."""
    return max(verdicts, key=lambda verdict: VERDICT_RANK[verdict])


def grade_deterministic_checks(case_directory, actual_directory):
    """Grade one case's checks.json, returning (verdict, results)."""
    checks_path = os.path.join(case_directory, "checks.json")
    if not os.path.exists(checks_path):
        return ("SKIP", [("—", True, "no checks.json (judged criteria only)")])

    with open(checks_path, encoding="utf-8") as file_handle:
        case_data = json.load(file_handle)

    results = []
    has_blocking_failure = False
    has_warning_failure = False
    for check in case_data.get("checks", []):
        is_passing, detail = grade_check(check, actual_directory)
        if not is_passing:
            if check.get("severity", "error") == "warning":
                has_warning_failure = True
            else:
                has_blocking_failure = True
        results.append(
            (
                check.get("id", "?"),
                is_passing,
                "%s — %s" % (check.get("description", check["type"]), detail),
            )
        )

    if has_blocking_failure:
        return ("FAIL", results)
    return ("PARTIAL" if has_warning_failure else "PASS", results)


def grade_check(check, actual_directory):
    """Grade one check against the produced output, returning (is_passing, detail)."""
    target_path = os.path.join(actual_directory, check["target_file"])
    check_type = check["type"]
    if check_type in GLOB_CHECK_TYPES:
        return grade_glob_check(check, actual_directory)
    is_present = os.path.exists(target_path)

    if check_type == "file_exists":
        return (is_present, "exists" if is_present else "missing")

    if check_type == "file_absent":
        return (not is_present, "absent" if not is_present else "unexpectedly present")

    if check_type == "absent_regex":
        # A missing target fails: absence of the file is a different assertion,
        # and `file_absent` is the check that makes it.
        if not is_present:
            return (
                False,
                "file missing — absent_regex requires the target to "
                "exist; use file_absent to assert absence",
            )
        match = re.search(check["pattern"], read_file_text(target_path))
        if match:
            return (False, "found forbidden %r" % check["pattern"])
        return (True, "pattern absent")

    if not is_present:
        return (False, "file missing")
    text = read_file_text(target_path)

    if check_type in ("contains_regex", "min_matches", "max_matches"):
        return check_text_pattern(check, text)

    return (False, "unknown check type")


def check_text_pattern(check, text):
    """Return the verdict for a contains/min/max regex check on one file."""
    match_count = len(re.findall(check["pattern"], text))
    if check["type"] == "contains_regex":
        return (
            match_count > 0,
            "found" if match_count else "pattern %r not found" % check["pattern"],
        )
    if check["type"] == "min_matches":
        return (
            match_count >= check["min_count"],
            "%d matches (need %d)" % (match_count, check["min_count"]),
        )
    return (
        match_count <= check["max_count"],
        "%d matches (allow %d)" % (match_count, check["max_count"]),
    )


def read_file_text(path):
    """Return a file's text, replacing undecodable bytes."""
    with open(path, encoding="utf-8", errors="replace") as file_handle:
        return file_handle.read()


def grade_glob_check(check, actual_directory):
    """Grade a check whose target is a glob, over every matching file."""
    pattern = os.path.join(actual_directory, check["target_file"])
    matches = sorted(
        path for path in glob.glob(pattern, recursive=True) if os.path.isfile(path)
    )
    if check["type"] == "glob_exists":
        return (bool(matches), "%d matching file(s)" % len(matches))
    for path in matches:
        if re.search(check["pattern"], read_file_text(path)):
            return (True, "found in %s" % os.path.relpath(path, actual_directory))
    return (
        False,
        "pattern %r not found in %d matching file(s)"
        % (check["pattern"], len(matches)),
    )


if __name__ == "__main__":
    sys.exit(main())
