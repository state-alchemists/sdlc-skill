#!/usr/bin/env python3
"""What the gate scans, and what it does with files it cannot parse."""

# SPEC: .sdlc/specs/validator/spec.md
# COVERS: VAL:REQ-025, VAL:UT-024, CLI:UT-012

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.checks.finding import EXIT_CLEAN
from sdlc.checks.runner import run_checks
from test_sdlc_checks import _seed_minimal_project


def case_a_package_build_artifact_is_not_scanned_as_source():
    """`pip install .` leaves `src/demo.egg-info`; its PKG-INFO must not count as a tagged source file."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root)
        egg_info = root / "src" / "demo.egg-info"
        egg_info.mkdir(parents=True)
        (egg_info / "PKG-INFO").write_text(
            "# IMPLEMENTS: GHOST:REQ-001\n# COVERS: GHOST:REQ-001\n", encoding="utf-8"
        )
        report = run_checks(root, with_map_checkers=False)
        offenders = [f for f in report.findings if "egg-info" in f.location]
        assert not offenders, offenders
        assert report.get_exit_code(strict=True) == EXIT_CLEAN


def case_a_file_with_a_nul_byte_is_skipped_not_fatal():
    """`ast.parse` raises ValueError on a NUL byte; the gate must still return a documented exit code."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root, shape_config={"enabled": True, "max_function_lines": 500})
        (root / "binary.py").write_bytes(b"def f():\n    pass\n\x00\n")
        report = run_checks(root, with_map_checkers=False)
        assert report.get_exit_code(strict=True) == EXIT_CLEAN, report.findings


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
