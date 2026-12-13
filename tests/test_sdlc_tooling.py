#!/usr/bin/env python3
"""External tooling advice: what `sdlc check` says when a project's tool is missing."""

# SPEC: .sdlc/specs/cli-tooling/spec.md
# COVERS: TOOL:REQ-001, TOOL:REQ-002, TOOL:REQ-003, TOOL:NFR-001, TOOL:UT-001, TOOL:UT-002, TOOL:UT-003, TOOL:UT-004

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
    """Every detected stack with no lint command is told what to wire, without --with-tests."""
    for files, language, linter, install_line in (
        (("go.mod",), "go", "golangci-lint", "go install"),
        (("Cargo.toml",), "rust", "clippy", "rustup component add clippy"),
        (("App.csproj",), "c#", "dotnet format", "https://dot.net"),
        (("src/Main.kt",), "kotlin", "detekt", "gradle detekt"),
        (("pom.xml",), "java", "checkstyle", "Checkstyle plugin"),
    ):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_minimal_project(root)
            for name in files:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("", encoding="utf-8")
            report = run_checks(root, with_map_checkers=False)
            advice = [f.message for f in report.findings if f.check == "tooling"]
            assert len(advice) == 1, (language, advice)
            message = advice[0]
            assert message.startswith(
                "No lint command configured for %s;" % language
            ), message
            assert linter in message, message
            assert install_line in message, message
            assert report.get_exit_code(strict=True) == EXIT_CLEAN


def case_with_tests_without_a_test_command_says_so():
    """`--with-tests` on a project with no test command reports that no tests ran."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root)
        asked = run_checks(root, with_tests=True)
        assert any(
            item.check == "tests-missing" and item.severity == "WARNING"
            for item in asked.findings
        ), asked.findings
        quiet = run_checks(root)
        assert not any(item.check == "tests-missing" for item in quiet.findings)


def case_a_kotlin_project_is_not_also_told_to_wire_a_java_linter():
    """A Kotlin source file turns a Gradle-Kotlin build into Kotlin advice, not Java advice."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root)
        (root / "build.gradle.kts").write_text("", encoding="utf-8")
        (root / "src").mkdir()
        (root / "src" / "Main.kt").write_text("class Main\n", encoding="utf-8")
        report = run_checks(root, with_map_checkers=False)
        messages = [f.message for f in report.findings if f.check == "tooling"]
        assert len(messages) == 1, messages
        assert "kotlin" in messages[0], messages[0]
        assert "java" not in messages[0], messages[0]


def case_a_command_relative_to_the_root_runs_from_any_working_directory():
    """`commands.test: bin/test.sh` resolves against the project root, not the caller's cwd."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root, commands_config={"test": "bin/test.sh"})
        script = root / "bin" / "test.sh"
        script.parent.mkdir()
        script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        script.chmod(0o755)
        report = run_checks(root, with_map_checkers=False, with_tests=True)
        missing = [f for f in report.findings if f.check == "tool-missing"]
        assert not missing, missing
        assert report.get_exit_code(strict=True) == EXIT_CLEAN, report.findings


def case_a_relative_command_missing_from_the_root_says_where_it_looked():
    """A path-style command that is not there is reported against the root, not against PATH."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root, commands_config={"test": "scripts/verify.sh"})
        report = run_checks(root, with_map_checkers=False, with_tests=True)
        missing = [f for f in report.findings if f.check == "tool-missing"]
        assert len(missing) == 1, report.findings
        assert "scripts/verify.sh" in missing[0].message, missing[0].message
        assert "not a file under" in missing[0].message, missing[0].message
        assert "not on PATH" not in missing[0].message, missing[0].message


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
