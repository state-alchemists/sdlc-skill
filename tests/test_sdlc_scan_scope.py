#!/usr/bin/env python3
"""What the gate scans, and what it does with files it cannot parse."""

# SPEC: .sdlc/specs/validator/spec.md
# COVERS: VAL:REQ-025, VAL:UT-024, CLI:UT-012

from __future__ import annotations

import subprocess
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
        _seed_minimal_project(
            root, shape_config={"enabled": True, "max_function_lines": 500}
        )
        (root / "binary.py").write_bytes(b"def f():\n    pass\n\x00\n")
        report = run_checks(root, with_map_checkers=False)
        assert report.get_exit_code(strict=True) == EXIT_CLEAN, report.findings


def case_vendored_and_third_party_directories_are_skipped_by_default():
    """`vendor/`, `third_party/`, and IDE/build caches match ANNOTATION.md and are not scanned."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root, shape_config={"enabled": True, "max_file_lines": 5})
        for directory in ("vendor", "third_party", ".terraform", ".vscode"):
            folder = root / directory
            folder.mkdir(parents=True)
            (folder / "lib.py").write_text(
                "# IMPLEMENTS: GHOST:REQ-001\n"
                + "\n".join("item_%d = %d" % (idx, idx) for idx in range(10))
                + "\n",
                encoding="utf-8",
            )
        report = run_checks(root, with_map_checkers=False)
        assert report.get_exit_code(strict=True) == EXIT_CLEAN, report.findings


def case_a_tool_cache_is_not_scanned_as_source():
    """`ruff` writes `.ruff_cache/<hash>` files: extensionless data, not source.

    A repo with a warm ruff cache reported hundreds of file-length and
    comment findings against cache blobs, which no project can settle.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root, shape_config={"enabled": True, "max_file_lines": 5})
        cache = root / ".ruff_cache" / "0.5.7"
        cache.mkdir(parents=True)
        (cache / "13806820629571674749").write_text(
            "\n".join("item_%d = %d" % (idx, idx) for idx in range(12)) + "\n",
            encoding="utf-8",
        )
        report = run_checks(root, with_map_checkers=False)
        offenders = [f for f in report.findings if ".ruff_cache" in f.location]
        assert not offenders, offenders
        assert report.get_exit_code(strict=True) == EXIT_CLEAN, report.findings


def case_invalid_diff_ref_reports_error_instead_of_scanning_full_repo():
    """Invalid `--diff` ref or missing `.git` reports `diff-scope` error without scanning repo."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root, shape_config={"enabled": True, "max_file_lines": 5})
        (root / "oversized.py").write_text("value = 1\n" * 10, encoding="utf-8")

        no_git = run_checks(
            root,
            diff_ref="HEAD",
            with_map_checkers=False,
            with_external_gates=False,
        )
        assert no_git.get_exit_code(strict=False) == EXIT_ERRORS, no_git.findings
        assert any(f.check == "diff-scope" for f in no_git.findings), no_git.findings
        assert not [f for f in no_git.findings if f.check == "file-length"]

        subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
        subprocess.run(
            ["git", "config", "user.email", "t@e.com"], cwd=str(root), check=True
        )
        subprocess.run(["git", "config", "user.name", "T"], cwd=str(root), check=True)
        subprocess.run(["git", "add", "."], cwd=str(root), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(root), check=True)

        bad_ref = run_checks(
            root,
            diff_ref="does-not-exist",
            with_map_checkers=False,
            with_external_gates=False,
        )
        assert bad_ref.get_exit_code(strict=False) == EXIT_ERRORS, bad_ref.findings
        assert any(
            f.check == "diff-scope" and "does-not-exist" in f.message
            for f in bad_ref.findings
        ), bad_ref.findings
        assert not [f for f in bad_ref.findings if f.check == "file-length"]


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
