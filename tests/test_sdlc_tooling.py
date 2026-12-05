#!/usr/bin/env python3
"""External tooling advice: what `sdlc check` says when a project's tool is missing."""

# SPEC: .sdlc/specs/cli-tooling/spec.md
# COVERS: TOOL:REQ-001, TOOL:NFR-001, TOOL:UT-001, TOOL:UT-002

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS
from sdlc.checks.runner import run_checks
from test_sdlc_checks import _seed_minimal_project


def case_a_missing_tool_is_named_with_its_install_line():
    """A configured command whose program is absent says what to install, not just exit 127."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(
            root, commands_config={"lint": "definitely-not-a-real-linter --check"}
        )
        report = run_checks(root, with_map_checkers=False, with_tests=True)
        missing = [f for f in report.findings if f.check == "tool-missing"]
        assert missing, report.findings
        message = missing[0].message
        assert "definitely-not-a-real-linter" in message, message
        assert "Install it with:" in message, message
        assert report.get_exit_code(strict=True) == EXIT_ERRORS


def case_a_detected_stack_without_a_lint_command_is_told_what_to_wire():
    """A Go or Rust project with no lint command is told which linter to wire and how to install it."""
    for manifest, linter, install_line in (
        ("go.mod", "golangci-lint", "go install"),
        ("Cargo.toml", "clippy", "rustup component add clippy"),
    ):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_minimal_project(root)
            (root / manifest).write_text("", encoding="utf-8")
            report = run_checks(root, with_map_checkers=False, with_tests=True)
            advice = [f for f in report.findings if f.check == "tooling"]
            assert advice, (manifest, report.findings)
            message = advice[0].message
            assert linter in message, message
            assert install_line in message, message
            assert report.get_exit_code(strict=True) == EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
