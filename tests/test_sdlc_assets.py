#!/usr/bin/env python3
"""Tests for `sdlc show`: reading the installed bundle without scaffolding."""

# SPEC: .sdlc/specs/assets/spec.md
# COVERS: ASSET:REQ-001, ASSET:REQ-002, ASSET:REQ-003, ASSET:UT-001, ASSET:UT-002, ASSET:UT-003

from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.cli.app import main


def case_show_prints_a_shipped_asset():
    """`sdlc show CONVENTIONS.md` prints the shipped file and exits 0."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = main(["show", "CONVENTIONS.md"])
    assert code == 0
    assert "## Artifact paths" in output.getvalue()


def case_show_refuses_unknown_and_escaping_paths():
    """An absent path, an absolute path, and `..` are all refused."""
    for asset in ("nope.md", "/etc/passwd", "../pyproject.toml"):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(
            io.StringIO()
        ):
            code = main(["show", asset])
        assert code == 2, asset
        assert "No shipped asset" in errors.getvalue(), asset


def case_show_json_carries_path_and_content():
    """`--json` wraps the path and the file's text."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = main(["show", "templates/spec.md", "--json"])
    assert code == 0
    payload = json.loads(output.getvalue())
    assert payload["ok"] is True
    assert payload["path"] == "templates/spec.md"
    assert "Feature Spec" in payload["content"]


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
