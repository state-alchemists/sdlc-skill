#!/usr/bin/env python3
"""What the gate does in a project that has no `.sdlc/config.json`."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-002, CLI:REQ-003, CLI:UT-014, CLI:UT-015, CLI:UT-016

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.checks.finding import EXIT_CLEAN, EXIT_WARNINGS
from sdlc.checks.runner import run_checks
from sdlc.config.loader import CONFIG_RELATIVE_PATH, load_engine_config

ASSET_CONFIG = json.loads(
    (REPO_ROOT / "src" / "sdlc" / "assets" / "config.json").read_text(encoding="utf-8")
)


def _seed(root: Path, files: dict) -> None:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _check(root: Path):
    return run_checks(
        root,
        with_map_checkers=False,
        apply_ratchet_baseline=False,
        with_external_gates=False,
    )


def case_shape_limits_apply_with_no_config_and_say_so():
    """A project with no config is measured, not excused: the shipped limits apply and the run says so."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed(
            root, {"app/big.py": "".join("item_%d = %d\n" % (i, i) for i in range(320))}
        )
        assert not (root / CONFIG_RELATIVE_PATH).exists()
        report = _check(root)
        lengths = [f for f in report.findings if f.check == "file-length"]
        assert [f.location for f in lengths] == ["app/big.py"], lengths
        assert "300" in lengths[0].message, lengths[0].message
        assert [f for f in report.findings if f.check == "no-config"], report.findings
        assert report.get_exit_code() == EXIT_CLEAN
        assert report.get_exit_code(strict=True) == EXIT_WARNINGS


def case_house_style_rules_stay_opt_in():
    """Size and comment rules measure a project unasked; naming and declaration order are its own taste."""
    with tempfile.TemporaryDirectory() as tmp:
        config, errors = load_engine_config(Path(tmp))
        assert not errors, errors
        assert config.shape.enabled is True
        assert config.naming.enabled is False
        shipped = ASSET_CONFIG["shape"]
        for key in (
            "max_file_lines",
            "max_function_lines",
            "max_requirements_per_file",
            "max_files_per_directory",
            "max_requirements_per_spec",
            "max_document_lines",
            "max_comment_ratio",
            "check_restating_comments",
            "check_excuse_comments",
        ):
            assert getattr(config.shape, key) == shipped[key], (key, shipped[key])
        for key in (
            "public_above_private",
            "caller_above_callee",
            "enforce_layout_dependencies",
            "check_import_cycles",
        ):
            assert getattr(config.shape, key) is False, key


def case_animation_and_model_files_are_not_measured():
    """An animation or a model is an asset, not a file to split: it is never a `file-length` finding."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed(
            root,
            {
                "app/idle.vrma": "frame\n" * 400,
                "app/body.glb": "mesh\n" * 400,
                "app/small.py": "value = 1\n",
            },
        )
        report = _check(root)
        assert not [
            f for f in report.findings if f.check == "file-length"
        ], report.findings


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
