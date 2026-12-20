#!/usr/bin/env python3
"""Tests for the spec status line: draft specs are not enforced for code yet."""

# SPEC: .sdlc/specs/spec-status/spec.md
# COVERS: SPECSTATUS:REQ-001, SPECSTATUS:REQ-002, SPECSTATUS:REQ-003, SPECSTATUS:REQ-004,
#   SPECSTATUS:REQ-005, SPECSTATUS:REQ-006, SPECSTATUS:REQ-007, SPECSTATUS:REQ-008,
#   SPECSTATUS:REQ-009,
#   SPECSTATUS:UT-001, SPECSTATUS:UT-002, SPECSTATUS:UT-003, SPECSTATUS:UT-004,
#   SPECSTATUS:UT-005, SPECSTATUS:UT-006, SPECSTATUS:UT-007, SPECSTATUS:UT-008,
#   SPECSTATUS:UT-009, SPECSTATUS:IT-001, SPECSTATUS:IT-002

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.cli.app import main
from sdlc.traceability import parse_spec
from sdlc.workflow.implement import run_implement_workflow

BRIEF = "- [ ] `AC-001` (US-001): The system does a thing.\n"
EARS_LINES = (
    "- `REQ-001` (AC-001): The system SHALL do one.\n"
    "- `REQ-002` (AC-001): The system SHALL do two.\n"
    "- `REQ-003` (AC-001): The system SHALL do three.\n"
)
PLAN = (
    "## Test Plan\n\n### Unit Tests\n| ID | Req |\n|----|-----|\n"
    "| UT-001 | REQ-001, REQ-002, REQ-003 |\n"
)


def get_spec_text(status_line, requirements=EARS_LINES):
    """Return a spec whose status line is `status_line` ('' for none)."""
    status = status_line + "\n" if status_line else ""
    return (
        "# Feature Spec: Demo\n\n**Feature Key:** DEMO\n%s\n## Requirements\n\n%s\n%s"
        % (status, requirements, PLAN)
    )


def write_project(root, spec_text, source=None, test=None):
    """Write a one-spec project; the optional source and test files carry tags."""
    files = {
        ".sdlc/specs/demo/spec.md": spec_text,
        ".sdlc/requirements/problem-brief.md": BRIEF,
    }
    if source:
        files["src/app.py"] = source
    if test:
        files["tests/test_app.py"] = test
    for relative_path, content in files.items():
        path = Path(root) / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def run_cli(arguments):
    """Run the CLI in-process; return (exit code, stdout)."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
        code = main(arguments)
    return code, output.getvalue()


def get_findings(spec_text, source=None, test=None):
    """Return (findings as (severity, check, message), strict exit code)."""
    with tempfile.TemporaryDirectory() as root:
        write_project(root, spec_text, source, test)
        code, text = run_cli(["validate", "--root", root, "--strict", "--json"])
    payload = json.loads(text)
    return [
        (f["severity"], f["check"], f["message"]) for f in payload["findings"]
    ], code


def get_checks(findings):
    return [check for _, check, _ in findings]


def case_status_line_parsed_with_and_without_date():
    """UT-001: `draft`, `approved` and `approved <date>` give status and date."""
    cases = {
        "**Status:** draft": ("draft", None),
        "**Status:** approved": ("approved", None),
        "**Status:** approved 2026-12-20": ("approved", "2026-12-20"),
    }
    for line, (status, approved_on) in cases.items():
        spec = parse_spec(get_spec_text(line))
        assert (spec["status"], spec["approved_on"]) == (status, approved_on), line
        assert spec["status_error"] is None, line


def case_status_line_inside_fence_ignored():
    """UT-002: an example status line in a fenced block leaves the spec approved."""
    text = get_spec_text("") + "\n```\n**Status:** draft\n```\n"
    assert parse_spec(text)["status"] == "approved"
    text = get_spec_text("**Status:** draft") + "\n**Status:** approved\n"
    assert parse_spec(text)["status"] == "draft", "only the first line counts"


def case_missing_status_means_approved():
    """UT-003: a spec with no status line still fails on missing code."""
    findings, code = get_findings(get_spec_text(""))
    assert get_checks(findings).count("trace-code") == 3, findings
    assert get_checks(findings).count("trace-test") == 3, findings
    assert "trace-pending" not in get_checks(findings), findings
    assert code == 2


def case_bad_status_value_is_error():
    """UT-004: an unknown value or a malformed date is a `spec-status` ERROR."""
    for line in (
        "**Status:** done",
        "**Status:** approved 20-12-2026",
        "**Status:** approved 2026-13-45",
        "**Status:** draft 2026-12-20",
        "**Status:** Draft",
    ):
        findings, code = get_findings(get_spec_text(line))
        errors = [f for f in findings if f[:2] == ("ERROR", "spec-status")]
        assert len(errors) == 1, (line, findings)
        assert "draft" in errors[0][2] and "approved" in errors[0][2], errors
        assert code == 2, line


def case_draft_reports_trace_pending():
    """UT-005: a draft with no code is one `trace-pending` INFO and exits 0."""
    findings, code = get_findings(get_spec_text("**Status:** draft"))
    pending = [f for f in findings if f[1] == "trace-pending"]
    assert len(pending) == 1 and pending[0][0] == "INFO", findings
    for count in ("3 requirements", "no IMPLEMENTS"):
        assert count in pending[0][2], pending
    assert "trace-code" not in get_checks(findings), findings
    assert "trace-test" not in get_checks(findings), findings
    assert code == 0, findings


def case_trace_pending_agrees_in_number():
    """UT-005: a count of one reads "1 requirement", not "1 requirements"."""
    spec = get_spec_text("**Status:** draft", EARS_LINES.splitlines(True)[0])
    findings, _ = get_findings(spec)
    message = [f for f in findings if f[1] == "trace-pending"][0][2]
    assert "1 requirement with no IMPLEMENTS" in message, message
    assert "1 planned test that" in message, message
    assert "requirements" not in message and "planned tests" not in message, message


def case_draft_suppresses_plan_test_uncovered():
    """UT-006: a draft's planned test with no covering file is not a WARNING."""
    findings, _ = get_findings(get_spec_text("**Status:** draft"))
    assert "plan-test-uncovered" not in get_checks(findings), findings
    pending = [f for f in findings if f[1] == "trace-pending"]
    assert "1 planned test" in pending[0][2], pending
    findings, _ = get_findings(get_spec_text(""))
    assert "plan-test-uncovered" in get_checks(findings), "approved still warns"


def case_draft_keeps_structural_findings():
    """UT-007: a draft's EARS and AC-citation findings keep their severity."""
    requirements = (
        "- `REQ-001` (AC-001): The system SHALL do one.\n"
        "- `REQ-002` (AC-099): The system does two.\n"
    )
    draft_text = get_spec_text("**Status:** draft", requirements)
    assert parse_spec(draft_text)["status"] == "draft"
    draft, _ = get_findings(draft_text)
    approved, _ = get_findings(get_spec_text("", requirements))
    for check in ("ears", "ac-citation"):
        assert check in get_checks(draft), (check, draft)
        found = [f[0] for f in draft if f[1] == check]
        assert found == [f[0] for f in approved if f[1] == check], check


def case_draft_with_code_warns():
    """UT-008: a tag naming a draft spec's key is one WARNING, exit 1 on strict."""
    source = "# SPEC: .sdlc/specs/demo/spec.md\n# IMPLEMENTS: DEMO:REQ-001\n"
    findings, code = get_findings(get_spec_text("**Status:** draft"), source=source)
    warned = [f for f in findings if f[1] == "draft-with-code"]
    assert len(warned) == 1 and warned[0][0] == "WARNING", findings
    assert "src/app.py" in warned[0][2], warned
    assert code == 1, findings
    findings, _ = get_findings(get_spec_text("**Status:** approved"), source=source)
    assert "draft-with-code" not in get_checks(findings), findings


def case_implement_refuses_draft_spec():
    """IT-001: `sdlc implement` on a draft exits 2 and never starts a runner."""
    calls = []

    class Runner:
        name = "recorder"

        def run(self, request):
            calls.append(request)
            raise AssertionError("a runner must not start for a draft spec")

    with tempfile.TemporaryDirectory() as root:
        write_project(root, get_spec_text("**Status:** draft"))
        result = run_implement_workflow(Path(root), "demo", runner=Runner())
    assert result.exit_code == 2, result.to_dict()
    assert "**Status:**" in result.message, result.message
    assert result.attempts == 0 and not calls


def case_check_json_lists_spec_status():
    """IT-002: `check --json` and `validate --json` list every spec's status."""
    with tempfile.TemporaryDirectory() as root:
        write_project(root, get_spec_text("**Status:** approved 2026-12-20"))
        other = Path(root) / ".sdlc/specs/other/spec.md"
        other.parent.mkdir(parents=True)
        other.write_text(
            get_spec_text("**Status:** draft").replace("DEMO", "OTHER"),
            encoding="utf-8",
        )
        expected = [
            {
                "slug": "demo",
                "key": "DEMO",
                "status": "approved",
                "approved_on": "2026-12-20",
            },
            {"slug": "other", "key": "OTHER", "status": "draft", "approved_on": None},
        ]
        for command in (["check", "--no-map", "--no-external"], ["validate"]):
            _, text = run_cli(command + ["--root", root, "--json"])
            assert json.loads(text)["specs"] == expected, (command, text)


def case_template_has_draft_status_line():
    """UT-009: the shipped spec template starts as a draft."""
    template = REPO_ROOT / "src/sdlc/assets/templates/spec.md"
    lines = template.read_text(encoding="utf-8").splitlines()
    index = next(i for i, line in enumerate(lines) if line.startswith("**Feature Key"))
    assert lines[index + 1] == "**Status:** draft", lines[index : index + 2]


if __name__ == "__main__":
    os.chdir(REPO_ROOT)
    sys.exit(run_cases(globals()))
