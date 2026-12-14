#!/usr/bin/env python3
"""Unit and integration tests for `sdlc` CLI JSON output and installed-package layout."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-006, CLI:REQ-010, CLI:NFR-001, CLI:UT-010, CLI:UT-011, CLI:UT-013, CLI:IT-001

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.checks.finding import CheckReport
from sdlc.cli.app import main
from sdlc.cli.formatters import format_check_report_text
from sdlc.traceability.base import Report as TraceabilityReport
from sdlc.traceability.base import emit_text_report


def case_cli_json_output_runs_with_stdlib_only():
    """CLI emits valid JSON and imports zero third-party or framework packages."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    completed = subprocess.run(
        [sys.executable, "-m", "sdlc", "check", "--root", str(REPO_ROOT), "--json"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    payload = json.loads(completed.stdout)
    assert "summary" in payload and "findings" in payload
    assert payload["summary"]["errors"] == 0

    stdlib_check = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, sdlc.cli.app, sdlc.agents.any_runner, sdlc.workflow.review; "
            "assert 'zrb' not in sys.modules",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert stdlib_check.returncode == 0, stdlib_check.stderr


def case_cli_reports_its_version():
    """`sdlc --version` answers with the package name, installed or run from the source tree."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    completed = subprocess.run(
        [sys.executable, "-m", "sdlc", "--version"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert completed.stdout.startswith("zrb-sdlc-skill "), completed.stdout


def case_installed_layout_scaffolds_with_bundled_assets():
    """A package copied to site-packages carries its assets: `init` needs no source tree."""
    with tempfile.TemporaryDirectory() as tmp:
        site, project = _simulate_installed_package(tmp)
        completed = _run_sdlc(site, project, "init", "--root", str(project), "--json")
        assert completed.returncode == 0, completed.stdout + completed.stderr
        result = json.loads(completed.stdout)
        assert ".sdlc/config.json" in result["copied"], result
        assert (project / ".sdlc" / "config.json").is_file()
        assert (project / ".sdlc" / "templates" / "spec.md").is_file()
        assert (project / ".sdlc" / "CONVENTIONS.md").is_file()
        assert not (
            project / ".sdlc" / "tools"
        ).exists(), "the engine must not be copied into the project"
        map_init = _run_sdlc(
            site, project, "map", "init", "--root", str(project), "--json"
        )
        assert map_init.returncode == 0, map_init.stdout + map_init.stderr
        assert (project / ".sdlc" / "map" / "MAP.md").is_file()
        assert (project / ".sdlc" / "map" / "scripts" / "run_checkers.py").is_file()


def case_installed_layout_checks_without_a_project_validator():
    """`check` and `validate` run from the installed package, not a project copy."""
    with tempfile.TemporaryDirectory() as tmp:
        site, project = _simulate_installed_package(tmp)
        _run_sdlc(site, project, "init", "--root", str(project))
        completed = _run_sdlc(
            site, project, "check", "--root", str(project), "--strict", "--json"
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        payload = json.loads(completed.stdout)
        assert any(item["check"] == "no-specs" for item in payload["findings"]), payload
        validated = _run_sdlc(
            site, project, "validate", "--root", str(project), "--json"
        )
        assert validated.returncode == 0, validated.stdout + validated.stderr
        assert "summary" in json.loads(validated.stdout)
        assert not (project / ".sdlc" / "tools").exists()


def case_wheel_packages_the_asset_bundle():
    """The build metadata must ship `assets/`, or a wheel installs an engine that cannot scaffold."""
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "[tool.setuptools.package-data]" in pyproject, pyproject
    assert "assets/templates/*.md" in pyproject, pyproject
    assert "assets/*.json" in pyproject, pyproject


def case_check_text_groups_info_findings_until_verbose():
    """Repeated INFO checks collapse to one line; --verbose restores each."""
    report = CheckReport()
    report.add_info("outside-code", "first", "a.md")
    report.add_info("outside-code", "second", "b.md")
    report.add_info("tooling", "solo", "config.json")
    text = format_check_report_text(report)
    assert "outside-code — 2 findings" in text
    assert "first" not in text and "solo" in text
    verbose = format_check_report_text(report, verbose=True)
    assert "first" in verbose and "second" in verbose


def case_validate_text_groups_info_findings_until_verbose():
    """The traceability-only command groups its INFO findings the same way."""
    report = TraceabilityReport()
    report.add_info("outside-code", "first", "a.md")
    report.add_info("outside-code", "second", "b.md")
    grouped = io.StringIO()
    with contextlib.redirect_stdout(grouped):
        emit_text_report(report)
    assert "outside-code — 2 findings" in grouped.getvalue()
    verbose = io.StringIO()
    with contextlib.redirect_stdout(verbose):
        emit_text_report(report, verbose=True)
    assert "first" in verbose.getvalue() and "second" in verbose.getvalue()


def case_ratchet_refuses_when_errors_remain():
    """A baseline is for inherited warnings, not for an untraced requirement."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        spec = root / ".sdlc" / "specs" / "demo" / "spec.md"
        spec.parent.mkdir(parents=True)
        spec.write_text(
            "# Feature Spec: Demo\n\n**Feature Key:** DEMO\n\n## Requirements\n"
            "- `REQ-001`: The system SHALL respond cleanly.\n\n## Test Plan\n"
            "### Unit Tests\n| ID | Req | Test Name | Input | Expected |\n"
            "|----|-----|-----------|-------|----------|\n"
            "| UT-001 | REQ-001 | test_demo | x | ok |\n",
            encoding="utf-8",
        )
        code = main(["ratchet", "update", "--root", str(root)])
        assert code == 2
        assert not (root / ".sdlc" / "ratchet.json").exists()


def case_feature_check_honors_ratchet_baseline_and_catches_regression():
    """`--feature` applies `.sdlc/ratchet.json` so brownfield warnings stay held and growth fails."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / ".sdlc" / "specs" / "demo").mkdir(parents=True)
        (root / "app").mkdir()
        (root / "tests").mkdir()
        (root / ".sdlc" / "config.json").write_text(
            json.dumps(
                {
                    "gate": {"enforce_tag_roles": True},
                    "shape": {"max_file_lines": 5, "public_above_private": False},
                }
            )
            + "\n",
            encoding="utf-8",
        )
        (root / ".sdlc" / "specs" / "demo" / "spec.md").write_text(
            "# Feature Spec: Demo\n\n**Feature Key:** DEMO\n\n## Requirements\n"
            "- `REQ-001`: The system SHALL respond cleanly.\n\n## Test Plan\n"
            "### Unit Tests\n| ID | Req | Test Name | Input | Expected |\n"
            "|----|-----|-----------|-------|----------|\n"
            "| UT-001 | REQ-001 | test_demo | x | ok |\n",
            encoding="utf-8",
        )
        (root / "app" / "core.py").write_text(
            "# SPEC: .sdlc/specs/demo/spec.md\n# IMPLEMENTS: DEMO:REQ-001\ndef run():\n    return 1\n",
            encoding="utf-8",
        )
        (root / "app" / "legacy.py").write_text(
            "\n".join("value_%d = %d" % (idx, idx) for idx in range(8)) + "\n",
            encoding="utf-8",
        )
        (root / "tests" / "test_core.py").write_text(
            "# COVERS: DEMO:REQ-001, DEMO:UT-001\ndef test_demo():\n    assert True\n",
            encoding="utf-8",
        )
        assert main(["ratchet", "update", "--root", str(root)]) == 0
        assert (
            main(["check", "--root", str(root), "--feature", "demo", "--strict"]) == 0
        )
        (root / "app" / "added.py").write_text(
            "\n".join("extra_%d = %d" % (idx, idx) for idx in range(8)) + "\n",
            encoding="utf-8",
        )
        assert (
            main(["check", "--root", str(root), "--feature", "demo", "--strict"]) == 2
        )


def case_validate_rejects_unsupported_diff_and_paths_flags():
    """`sdlc validate` rejects `--diff` and `--paths` instead of silently ignoring them."""
    for flag_args in (["validate", "--diff", "HEAD"], ["validate", "--paths", "src/"]):
        stderr = io.StringIO()
        try:
            with contextlib.redirect_stderr(stderr):
                main(flag_args)
            raise AssertionError("expected SystemExit(2) for %r" % (flag_args,))
        except SystemExit as exc:
            assert exc.code == 2, (flag_args, exc.code, stderr.getvalue())


def _simulate_installed_package(tmp):
    """Return `(site_dir, project_dir)` for a copy of `src/sdlc` with no repo around it."""
    site = Path(tmp) / "site-packages"
    project = Path(tmp) / "project"
    shutil.copytree(str(REPO_ROOT / "src" / "sdlc"), str(site / "sdlc"))
    project.mkdir()
    return site, project


def _run_sdlc(site, project, *arguments):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(site)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "sdlc"] + list(arguments),
        cwd=str(project),
        env=env,
        capture_output=True,
        text=True,
    )


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
