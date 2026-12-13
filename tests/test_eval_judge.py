#!/usr/bin/env python3
"""Regression tests for evals/judge.py. Run directly: python3 tests/test_eval_judge.py"""

# SPEC: .sdlc/specs/eval-judge/spec.md
# COVERS: EVALJUDGE:REQ-001, EVALJUDGE:REQ-002, EVALJUDGE:REQ-003, EVALJUDGE:REQ-004, EVALJUDGE:REQ-005, EVALJUDGE:REQ-006, EVALJUDGE:NFR-001, EVALJUDGE:UT-001, EVALJUDGE:UT-002, EVALJUDGE:UT-003, EVALJUDGE:UT-004, EVALJUDGE:UT-005, EVALJUDGE:UT-006, EVALJUDGE:UT-007

import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile

from harness import run_cases

REPOSITORY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVALS_DIRECTORY = os.path.join(REPOSITORY_ROOT, "evals")


def case_judged_severity_decides_fail_or_partial():
    """A failed warning criterion makes the case PARTIAL, not FAIL."""
    judge = load_judge()
    verdicts = {"R1": (False, "spec.md:1 — quoted")}
    verdict, _ = judge.summarize_verdicts(
        [{"id": "R1", "statement": "The spec cites the brief", "severity": "error"}],
        verdicts,
    )
    assert verdict == "FAIL", verdict
    verdict, _ = judge.summarize_verdicts(
        [{"id": "R1", "statement": "The spec cites the brief", "severity": "warning"}],
        verdicts,
    )
    assert verdict == "PARTIAL", verdict


def case_judged_verdict_is_the_worst_of_both_layers():
    """A judged failure must not hide behind a green deterministic pass."""
    runner = load_runner()
    assert runner.combine_verdicts(["PASS", "FAIL"]) == "FAIL"
    assert runner.combine_verdicts(["PASS", "PARTIAL"]) == "PARTIAL"
    assert runner.combine_verdicts(["SKIP", "PASS"]) == "PASS"
    assert runner.combine_verdicts(["SKIP"]) == "SKIP"


def case_case_without_rubric_json_is_a_lint_problem():
    """A case with no judged criteria cannot be graded beyond its checks."""
    with temporary_directory() as case_directory:
        for name in ("input.md", "rubric.md"):
            open(os.path.join(case_directory, name), "w").close()
        problems = load_runner().get_case_problems(case_directory)
    assert "missing rubric.json" in problems, problems


def case_malformed_criteria_are_lint_problems():
    """A typo in a criterion silently drops the check it was meant to make."""
    runner = load_runner()
    for criterion, expected in (
        ({"id": "lower", "statement": "A sentence of criteria"}, "bad id"),
        ({"id": "R1", "statement": "short"}, "statement"),
        (
            {"id": "R1", "statement": "A sentence of criteria", "severity": "fatal"},
            "severity",
        ),
        ({"id": "R1", "statement": "A sentence of criteria", "files": "a.md"}, "files"),
        (
            {"id": "R1", "statement": "A sentence of criteria", "weight": 2},
            "unknown key",
        ),
    ):
        problems = runner.get_criterion_problems(criterion, 0, set())
        assert any(expected in problem for problem in problems), (criterion, problems)
    duplicate = {"id": "R1", "statement": "A sentence of criteria"}
    problems = runner.get_criterion_problems(duplicate, 1, {"R1"})
    assert any("duplicate id" in problem for problem in problems), problems


def case_judge_without_a_verdict_or_evidence_fails():
    """Silence from the judge is a FAIL, not a pass by omission."""
    judge = load_judge()
    criteria = [
        {
            "id": "R1",
            "statement": "The spec declares a Feature Key",
            "severity": "error",
        },
        {"id": "R2", "statement": "The spec cites the brief", "severity": "error"},
    ]
    verdicts = judge.parse_judge_reply(
        '```json\n{"criteria": [{"id": "R1", "verdict": "PASS", "evidence": "spec.md:1 — Feature Key"}]}\n```'
    )
    verdict, results = judge.summarize_verdicts(criteria, verdicts)
    assert verdict == "FAIL", verdict
    assert [is_passing for _, is_passing, _ in results] == [True, False], results

    verdicts = judge.parse_judge_reply(
        '{"criteria": [{"id": "R1", "verdict": "PASS", "evidence": ""}, '
        '{"id": "R2", "verdict": "FAIL", "evidence": ""}]}'
    )
    verdict, results = judge.summarize_verdicts(criteria, verdicts)
    assert verdict == "FAIL", verdict
    assert all(not is_passing for _, is_passing, _ in results), results


def case_judge_without_an_endpoint_exits_two():
    """A missing endpoint is a broken setup, not a failing case."""
    runner = load_runner()
    with temporary_directory() as actual, without_judge_environment():
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = runner.main(
                [
                    "--case",
                    "sdlc-spec/email-verification",
                    "--actual",
                    actual,
                    "--judge",
                ]
            )
    assert code == 2, code
    assert "SDLC_EVAL_JUDGE_URL" in output.getvalue(), output.getvalue()


def case_prompt_carries_the_case_and_the_output():
    """The judge grades what it is shown, so both halves must be in the prompt."""
    judge = load_judge()
    with temporary_directory() as case_directory, temporary_directory() as actual:
        write_text(case_directory, "input.md", "Add email verification to signup")
        write_text(case_directory, "rubric.md", "Every REQ cites an AC")
        write_text(
            actual,
            os.path.join(".sdlc", "specs", "x", "spec.md"),
            "REQ-001 (AC-001): SHALL",
        )
        prompt = judge.build_case_prompt(
            case_directory, actual, [{"id": "R1", "statement": "Every REQ cites an AC"}]
        )
    assert "Add email verification to signup" in prompt, prompt[:400]
    assert "Every REQ cites an AC" in prompt, prompt[:400]
    assert "REQ-001 (AC-001)" in prompt, prompt[:400]


# --------------------------------------------------------------------------
# Fixture helpers
# --------------------------------------------------------------------------
@contextlib.contextmanager
def without_judge_environment():
    """Yield with the judge environment variables removed, then restore them."""
    names = ("SDLC_EVAL_JUDGE_URL", "SDLC_EVAL_JUDGE_MODEL", "SDLC_EVAL_JUDGE_KEY")
    saved = {name: os.environ.pop(name, None) for name in names}
    try:
        yield
    finally:
        for name, value in saved.items():
            if value is not None:
                os.environ[name] = value


def write_text(directory, relative_path, text):
    """Write `text` into `relative_path` under `directory`."""
    path = os.path.join(directory, relative_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as file_handle:
        file_handle.write(text)


@contextlib.contextmanager
def temporary_directory():
    """Yield a fresh directory, removed afterwards."""
    path = tempfile.mkdtemp()
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def load_module(name, file_name):
    """Import a module from evals/ by file name."""
    sys.path.insert(0, EVALS_DIRECTORY)
    module_spec = importlib.util.spec_from_file_location(
        name, os.path.join(EVALS_DIRECTORY, file_name)
    )
    assert module_spec is not None and module_spec.loader is not None
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


def load_judge():
    """Import evals/judge.py by path."""
    return load_module("eval_judge", "judge.py")


def load_runner():
    """Import evals/run.py by path, with its sibling modules importable."""
    return load_module("eval_run", "run.py")


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
