#!/usr/bin/env python3
"""A build artifact left in the tree is never scanned as the project's own source."""

# SPEC: .sdlc/specs/validator/spec.md
# COVERS: VAL:REQ-025, VAL:UT-024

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


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
