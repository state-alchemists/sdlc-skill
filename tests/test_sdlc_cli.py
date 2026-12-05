#!/usr/bin/env python3
"""Unit and integration tests for `sdlc` CLI JSON output, lazy zrb plugin, and zipapp."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-010, CLI:NFR-001, CLI:UT-010, CLI:UT-011, CLI:IT-001

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipapp
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases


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
    assert completed.stdout.startswith("sdlc-skill "), completed.stdout


def case_zipapp_bundle_runs_standalone_checks():
    """A stdlib zipapp built from `src/sdlc` runs `check --json` with empty PYTHONPATH."""
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "stage"
        shutil.copytree(str(REPO_ROOT / "src" / "sdlc"), str(stage / "sdlc"))
        (stage / "__main__.py").write_text(
            "import sys\nfrom sdlc.cli.app import main\nsys.exit(main())\n",
            encoding="utf-8",
        )
        bundle = Path(tmp) / "sdlc.pyz"
        zipapp.create_archive(str(stage), target=str(bundle))
        env = dict(os.environ)
        env["PYTHONPATH"] = ""
        completed = subprocess.run(
            [sys.executable, str(bundle), "check", "--root", str(REPO_ROOT), "--strict", "--json"],
            env=env,
            capture_output=True,
            text=True,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        payload = json.loads(completed.stdout)
        assert payload["summary"]["errors"] == 0
        assert payload["summary"]["warnings"] == 0


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
