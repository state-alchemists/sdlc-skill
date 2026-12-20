#!/usr/bin/env python3
"""Tests for `check --only trace`, `init --minimal` and the plain `--help` texts."""

# SPEC: .sdlc/specs/cli-aliases/spec.md
# COVERS: ALIAS:REQ-001..004, ALIAS:NFR-001, ALIAS:UT-001..004

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.cli.app import main

SPEC = (
    "# Feature Spec: Demo\n\n**Feature Key:** DEMO\n\n## Requirements\n\n"
    "- `REQ-001`: The system SHALL do one.\n\n## Test Plan\n\n"
    "| ID | Req | Test Name |\n|----|-----|-----------|\n"
    "| UT-001 | REQ-001 | `case_one` |\n"
)


def run(*arguments):
    """Run the CLI; return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main([str(item) for item in arguments])
        except SystemExit as error:
            code = error.code
    return code, out.getvalue(), err.getvalue()


def make_project():
    root = Path(tempfile.mkdtemp())
    (root / ".sdlc" / "specs" / "demo").mkdir(parents=True)
    (root / ".sdlc" / "specs" / "demo" / "spec.md").write_text(SPEC, encoding="utf-8")
    (root / ".sdlc" / "config.json").write_text("{}\n", encoding="utf-8")
    return root


def case_check_only_trace_runs_what_validate_runs():
    """UT-001: same output and exit code as `validate`, which still works."""
    root = make_project()
    for extra in ([], ["--strict"], ["--json"], ["--feature", "demo", "--verbose"]):
        expected = run("validate", "--root", root, *extra)
        actual = run("check", "--only", "trace", "--root", root, *extra)
        assert actual == expected, (extra, actual, expected)
    assert run("validate", "--root", root, "--strict")[0] == 2, "no code, no test"
    gate = run("check", "--root", root, "--no-external", "--json")
    assert json.loads(gate[1])["summary"] is not None, "plain check is unchanged"


def case_check_only_trace_refuses_flags_validate_cannot_honour():
    """UT-002: `--diff`, `--paths`, `--with-tests`, `--no-map`, `--no-external`."""
    root = make_project()
    for flag in ("--diff", "--paths x", "--with-tests", "--no-map", "--no-external"):
        code, out, err = run("check", "--only", "trace", "--root", root, *flag.split())
        assert code == 2 and out == "", (flag, code, out)
        assert flag.split()[0] in err, (flag, err)


def case_init_minimal_is_config_only():
    """UT-003: both flags write the same `.sdlc/config.json` and nothing else."""
    written = []
    for flag in ("--minimal", "--config-only"):
        root = Path(tempfile.mkdtemp())
        (root / "go.mod").write_text("module demo\n", encoding="utf-8")
        code, out, err = run("init", flag, "--root", root)
        assert code == 0, (flag, out, err)
        files = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
        written.append(
            (files, (root / ".sdlc/config.json").read_text(encoding="utf-8"))
        )
    assert written[0] == written[1], written
    assert written[0][0] == [".sdlc/config.json", "go.mod"], written[0][0]


def case_help_of_implement_ratchet_and_weed_says_what_they_do():
    """UT-004: each help names what the command changes, in plain words."""
    expected = {
        ("implement",): ("approved spec", ".sdlc/", "retries", "draft"),
        ("ratchet",): ("baseline", ".sdlc/ratchet.json", "only go down"),
        ("ratchet", "update"): ("baseline", "errors"),
        ("weed",): ("recorded correction", ".sdlc/weeds.json", "sdlc check"),
        ("weed", "add"): ("where it was seen", "refused"),
        ("weed", "list"): ("open", "closed"),
        ("weed", "close"): ("closed", "old pattern"),
    }
    for command, phrases in expected.items():
        code, out, _ = run(*command, "--help")
        assert code == 0, command
        flat = " ".join(out.split())
        for phrase in phrases:
            assert phrase in flat, (command, phrase, flat)


raise SystemExit(run_cases(globals()))
