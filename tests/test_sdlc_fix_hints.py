#!/usr/bin/env python3
"""Tests for fix hints on findings: the field, the output, the anchors, the text."""

# SPEC: .sdlc/specs/fix-hints/spec.md
# COVERS: FIX:REQ-001, FIX:REQ-002, FIX:REQ-003, FIX:REQ-004, FIX:REQ-005,
#   FIX:REQ-006, FIX:REQ-007, FIX:REQ-008, FIX:REQ-009, FIX:REQ-010,
#   FIX:UT-001, FIX:UT-002, FIX:UT-003, FIX:UT-004, FIX:UT-005, FIX:UT-006,
#   FIX:UT-007, FIX:UT-008, FIX:UT-009, FIX:IT-001, FIX:IT-002

from __future__ import annotations

import ast
import contextlib
import io
import json
import re
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.checks.finding import CheckReport
from sdlc.cli.app import create_argument_parser, main
from sdlc.cli.formatters import format_check_report_text
from sdlc.traceability.base import Report, emit_text_report
from sdlc.workflow.review import run_review_workflow

SPEC = """# Feature Spec: Demo

**Feature Key:** DEMO
**Status:** approved 2026-12-20

## Requirements

- `REQ-001`: The system SHALL respond.
- `REQ-002`: When asked, the system should reply.

%s## Test Plan

| ID | Req | Test Name |
|----|-----|-----------|
| UT-001 | REQ-001 | test_a |
"""
LAYOUT = (
    "## Code Layout\n\n| Path | Purpose | Depends on |\n|------|---------|------------|\n"
    "| `app/orders/` | the handlers | stdlib |\n\n"
)
# Checks the spec's No-fix table exempts (plus the plain exit-failure ids of the
# same external tools, which carry the tool's own message).
NO_FIX_CHECKS = {
    "custom-checker",
    "config",
    "lizard",
    "lizard-complexity",
    "semgrep",
    "semgrep-test",
    "import-linter",
}
# Emitters of an ERROR/WARNING, as `name: (index of the check id, index of fix)`.
EMITTERS = {
    "add_error": (0, 3),
    "add_warning": (0, 3),
    "announce": (0, 3),
    "emit": (2, 5),
    "_emit": (2, 5),
    "_emit_finding": (2, 5),
}


def write(root, relative_path, text):
    path = Path(root) / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_project(layout=""):
    root = tempfile.mkdtemp()
    write(root, ".sdlc/config.json", "{}\n")
    write(root, ".sdlc/specs/demo/spec.md", SPEC % layout)
    return root


def run_cli(*arguments):
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
        code = main(list(arguments))
    return code, output.getvalue()


def get_findings(root):
    """Every finding of `sdlc validate --json`, as dictionaries."""
    _, text = run_cli("validate", "--root", str(root), "--json")
    return json.loads(text)["findings"]


def get_fix(findings, check, containing):
    matches = [
        item
        for item in findings
        if item["check"] == check and containing in item["message"]
    ]
    assert matches, (check, containing, [item["check"] for item in findings])
    return matches[0]


def case_finding_carries_fix():
    """UT-001: `fix` defaults to empty and add_error keeps what it is given."""
    for report in (Report(), CheckReport()):
        report.add_error("one", "msg", "a.py")
        report.add_warning("two", "msg", "a.py", fix="do this")
        report.add_error("three", "msg", "a.py", fix="and this")
    plain = CheckReport()
    plain.add_error("one", "msg", "a.py")
    plain.add_warning("two", "msg", "a.py", fix="do this")
    assert plain.findings[0].fix == "" and plain.findings[1].fix == "do this"
    tuples = Report()
    tuples.add_error("one", "msg", "a.py")
    tuples.add_warning("two", "msg", "a.py", fix="do this")
    assert tuples.findings[0].fix == "" and tuples.findings[1].fix == "do this"
    severity, check, message, location = tuples.findings[1]  # old unpacking holds
    assert (severity, check, location) == ("WARNING", "two", "a.py")


def case_text_output_prints_fix_line():
    """UT-002: a fix prints on the next line, two spaces in; none, no extra line."""
    report = CheckReport()
    report.add_error("with-fix", "bad thing", "a.py:3", fix="do the thing")
    report.add_error("without", "other thing", "b.py")
    lines = format_check_report_text(report).splitlines()
    first = next(i for i, line in enumerate(lines) if "with-fix" in line)
    assert lines[first + 1] == "  fix: do the thing", lines
    second = next(i for i, line in enumerate(lines) if "without" in line)
    assert not lines[second + 1].startswith("  fix:"), lines
    tuples = Report()
    tuples.add_warning("x", "msg", "a.py", fix="try this")
    stream = io.StringIO()
    with contextlib.redirect_stdout(stream):
        emit_text_report(tuples)
    assert "\n  fix: try this" in stream.getvalue(), stream.getvalue()


def case_json_findings_have_fix_key():
    """IT-001: every finding object of `check --json` and `validate --json`."""
    root = make_project()
    for command in ("check", "validate"):
        _, text = run_cli(command, "--root", root, "--json")
        findings = json.loads(text)["findings"]
        assert findings, command
        assert all("fix" in item for item in findings), (command, findings)
        assert any(item["fix"] for item in findings), command


def case_spec_findings_anchor_at_line():
    """UT-003: spec findings report `<spec>:<line>` of the offending line."""
    root = make_project()
    findings = get_findings(root)
    spec = ".sdlc/specs/demo/spec.md"
    expected = [
        ("trace-code", "DEMO:REQ-001", 8),
        ("trace-test", "DEMO:REQ-002", 9),
        ("ears", "REQ-002", 9),
        ("plan-coverage", "REQ-002", 9),
    ]
    for check, text, line in expected:
        found = get_fix(findings, check, text)
        assert found["location"] == "%s:%d" % (spec, line), found
    write(root, ".sdlc/specs/demo/spec.md", SPEC.replace("approved", "bogus") % "")
    found = get_fix(get_findings(root), "spec-status", "")
    assert found["location"] == "%s:4" % spec, found
    write(root, ".sdlc/specs/demo/spec.md", SPEC.replace("DEMO", "demo") % "")
    found = get_fix(get_findings(root), "feature-key", "")
    assert re.match(r".*spec\.md:\d+$", found["location"]), found


def case_trace_fix_names_tag_and_layout():
    """UT-004: the `sdlc tag` command, plus Code Layout paths when the spec declares them."""
    with_layout = get_fix(get_findings(make_project(LAYOUT)), "trace-code", "REQ-001")
    assert "`sdlc tag <file> DEMO:REQ-001`" in with_layout["fix"], with_layout
    assert "app/orders/" in with_layout["fix"], with_layout
    bare = get_fix(get_findings(make_project()), "trace-code", "REQ-001")
    assert "`sdlc tag <file> DEMO:REQ-001`" in bare["fix"], bare
    assert "Code Layout" not in bare["fix"], bare
    covers = get_fix(get_findings(make_project()), "trace-test", "REQ-001")
    assert "`sdlc tag <file> DEMO:REQ-001 DEMO:UT-001`" in covers["fix"], covers


def case_draft_fix_names_spec_approve():
    """UT-008: the `draft-with-code` fix is the approve command, with the spec's slug."""
    root = make_project()
    spec = Path(root) / ".sdlc/specs/demo/spec.md"
    spec.write_text(
        spec.read_text(encoding="utf-8").replace("approved 2026-12-20", "draft"),
        encoding="utf-8",
    )
    write(root, "app/a.py", "# IMPLEMENTS: DEMO:REQ-001\nx = 1\n")
    found = get_fix(get_findings(root), "draft-with-code", "DEMO")
    assert "`sdlc spec approve demo`" in found["fix"], found
    assert "**Status:**" not in found["fix"], found
    assert "app/a.py" in found["fix"], "the other way out names the tagged file"


def case_uncovered_test_fix_names_the_one_covering_file():
    """UT-009: one test file covers the REQ → `sdlc tag <that file>`; else the old text."""
    root = make_project()
    write(root, "tests/test_one.py", "# COVERS: DEMO:REQ-001\nx = 1\n")
    found = get_fix(get_findings(root), "plan-test-uncovered", "UT-001")
    assert "`sdlc tag tests/test_one.py DEMO:UT-001`" in found["fix"], found
    write(root, "tests/test_two.py", "# COVERS: DEMO:REQ-001\nx = 1\n")
    found = get_fix(get_findings(root), "plan-test-uncovered", "UT-001")
    assert "sdlc tag" not in found["fix"], found
    assert "`DEMO:UT-001` to the `COVERS:` header" in found["fix"], found
    found = get_fix(get_findings(make_project()), "plan-test-uncovered", "UT-001")
    assert "`DEMO:UT-001` to the `COVERS:` header" in found["fix"], found
    misplaced = make_project()
    write(misplaced, "app/a.py", "# COVERS: DEMO:REQ-001\nx = 1\n")
    found = get_fix(get_findings(misplaced), "plan-test-uncovered", "UT-001")
    assert "app/a.py" not in found["fix"], "a source file is not a covering test"


def case_fix_building_is_offline():
    """UT-005: building fixes opens no socket and starts no process."""
    real_socket, real_popen = socket.socket, subprocess.Popen

    def refuse(*_args, **_kwargs):
        raise AssertionError("a fix must not need the network or a process")

    socket.socket = refuse
    subprocess.Popen = refuse
    try:
        root = make_project(LAYOUT)
        report = Report()
        report.add_error("x", "msg", "a", fix="y")
        findings = get_findings(root)
    finally:
        socket.socket, subprocess.Popen = real_socket, real_popen
    assert any(item["fix"] for item in findings)


def get_commands(fix):
    """The `sdlc …` command lines a fix names: backticked spans, or the whole fix."""
    spans = re.findall(r"`(sdlc [^`]+)`", fix)
    return spans or ([fix] if fix.startswith("sdlc ") else [])


def case_every_sdlc_command_in_a_fix_parses():
    """UT-006: each named `sdlc …` command parses with the real argument parser."""
    root = make_project(LAYOUT)
    write(root, "app/big.py", "x = 1\n" * 400)
    fixes = {item["fix"] for item in get_findings(root)}
    _, text = run_cli("check", "--root", root, "--json")
    fixes |= {item["fix"] for item in json.loads(text)["findings"]}
    fixes |= {fix for fix in get_source_fixes() if fix}
    commands = [command for fix in fixes for command in get_commands(fix)]
    assert commands, "no fix names an sdlc command; the test would prove nothing"
    parser = create_argument_parser()
    for command in commands:
        words = [
            re.sub(r"^<.*>$", "x", word.strip("'\"")) for word in command.split()[1:]
        ]
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                parser.parse_args(words)
        except SystemExit:
            raise AssertionError("fix names a command the parser rejects: %s" % command)


def get_source_fixes():
    """Fix text from the emitters, for commands no fixture triggers.

    Literals in a `fix` argument, and in any function named for building a fix
    or a hint (its docstring aside).
    """
    fixes = []
    for path in sorted((REPO_ROOT / "src" / "sdlc").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            parts = []
            if isinstance(node, ast.FunctionDef) and re.search(r"fix|hint", node.name):
                parts = node.body[1:] if ast.get_docstring(node) else node.body
            elif isinstance(node, ast.Call):
                parts = [k.value for k in node.keywords if k.arg == "fix"]
            for part in parts:
                fixes += [
                    n.value
                    for n in ast.walk(part)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)
                ]
    return fixes


def get_unfixed_emitters():
    """`(file:line, check)` of every ERROR/WARNING emitter that passes no `fix`."""
    missing = []
    source = REPO_ROOT / "src"
    for path in sorted((source / "sdlc").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            function = node.func
            name = getattr(function, "attr", None) or getattr(function, "id", None)
            if name not in EMITTERS:
                continue
            check_index, fix_index = EMITTERS[name]
            if len(node.args) <= check_index:
                continue
            argument = node.args[check_index]
            check = argument.value if isinstance(argument, ast.Constant) else "?"
            if check in NO_FIX_CHECKS:
                continue
            has_fix = len(node.args) > fix_index or any(
                keyword.arg == "fix" for keyword in node.keywords
            )
            if not has_fix:
                missing.append(
                    "%s:%d %s" % (path.relative_to(source), node.lineno, check)
                )
    return missing


def case_every_error_and_warning_check_has_a_fix():
    """UT-007: every emitter of an ERROR/WARNING gives a fix, bar the No-fix table.

    Static, not trigger fixtures: a check added later that forgets its fix fails
    here, wherever it sits. A new exemption has to be added to NO_FIX_CHECKS.
    """
    missing = get_unfixed_emitters()
    assert not missing, "emitters without a fix: %s" % missing
    scanned = sum(1 for _ in (REPO_ROOT / "src" / "sdlc").rglob("*.py"))
    assert scanned > 50


def case_plan_row_fix_matches_the_spec_table_columns():
    """A five-column test plan gets a five-cell row; a four-column one, four."""
    five = SPEC.replace(
        "| ID | Req | Test Name |\n|----|-----|-----------|\n| UT-001 | REQ-001 | test_a |",
        "| ID | Req | Test Name | Input | Expected |\n|--|--|--|--|--|\n"
        "| UT-001 | REQ-001 | test_a | x | y |",
    )
    root = make_project()
    write(root, ".sdlc/specs/demo/spec.md", five % "")
    fix = get_fix(get_findings(root), "plan-coverage", "REQ-002")["fix"]
    assert "`| UT-002 | REQ-002 | <test name> | <input> | <expected> |`" in fix, fix
    fix = get_fix(get_findings(make_project()), "plan-coverage", "REQ-002")["fix"]
    assert "`| UT-002 | REQ-002 | <test name> |`" in fix, fix


def case_dup_id_is_anchored_at_the_second_definition():
    root = make_project()
    duplicate = SPEC.replace("- `REQ-002`: When asked", "- `REQ-001`: When asked")
    write(root, ".sdlc/specs/demo/spec.md", duplicate % "")
    found = get_fix(get_findings(root), "dup-id", "REQ-001")
    assert found["location"] == ".sdlc/specs/demo/spec.md:9", found
    assert "second definition" in found["fix"], found


def case_review_report_rows_show_fix():
    """IT-002: `sdlc review --deterministic-only` shows `tests-missing`'s fix."""
    root = Path(tempfile.mkdtemp())
    write(root, ".sdlc/config.json", '{"gate": {"enforce_tag_roles": true}}\n')
    write(root, ".sdlc/specs/demo/spec.md", SPEC % "")
    write(root, "app/core.py", "# IMPLEMENTS: DEMO:REQ-001\ndef run():\n    return 1\n")
    write(root, "tests/test_core.py", "# COVERS: DEMO:REQ-001, DEMO:UT-001\n")
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(git + ["init", "-q"], cwd=root, check=True)
    subprocess.run(git + ["add", "-A"], cwd=root, check=True)
    subprocess.run(git + ["commit", "-q", "-m", "seed"], cwd=root, check=True)
    result = run_review_workflow(
        root, "demo", deterministic_only=True, write_report=False
    )
    rows = [
        line
        for line in result.report_markdown.splitlines()
        if line.startswith("|") and "tests-missing" in line
    ]
    assert rows, result.report_markdown
    assert "Fix:" in rows[0] and "commands.test" in rows[0], rows[0]


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
