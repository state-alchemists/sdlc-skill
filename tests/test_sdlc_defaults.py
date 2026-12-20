#!/usr/bin/env python3
"""What the gate does in a project that has no `.sdlc/config.json`, or a partial/legacy one."""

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
from sdlc.config.schema import migrate_legacy_config_dict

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
    """Size and comment rules measure a project unasked; naming, order, and complexity are opt-in."""
    with tempfile.TemporaryDirectory() as tmp:
        config, errors = load_engine_config(Path(tmp))
        assert not errors, errors
        assert config.opinions.lines.enabled is True
        assert config.opinions.organization.enabled is True
        assert config.opinions.comments.enabled is True
        assert config.opinions.naming.enabled is False
        assert config.opinions.order.enabled is False
        assert config.opinions.complexity.enabled is False
        shipped = ASSET_CONFIG["opinions"]
        assert (
            config.opinions.lines.max_file_lines == shipped["lines"]["max_file_lines"]
        )
        assert (
            config.opinions.lines.max_function_lines
            == shipped["lines"]["max_function_lines"]
        )
        assert (
            config.opinions.lines.max_document_lines
            == shipped["lines"]["max_document_lines"]
        )
        assert (
            config.opinions.organization.max_files_per_directory
            == shipped["organization"]["max_files_per_directory"]
        )
        assert (
            config.opinions.comments.max_comment_ratio
            == shipped["comments"]["max_comment_ratio"]
        )
        assert config.shape.public_above_private is False
        assert config.shape.caller_above_callee is False
        assert config.shape.enforce_layout_dependencies is False
        assert config.shape.check_import_cycles is False


def case_partial_config_preserves_unspecified_defaults():
    """Tuning one threshold in `.sdlc/config.json` does not silently disable sibling checks."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed(
            root,
            {
                ".sdlc/config.json": json.dumps(
                    {"opinions": {"lines": {"max_file_lines": 400}}}
                )
            },
        )
        config, errors = load_engine_config(root)
        assert not errors, errors
        assert config.opinions.lines.max_file_lines == 400
        assert config.opinions.lines.max_function_lines == 50
        assert config.opinions.comments.check_excuse_comments is True
        assert config.opinions.organization.max_files_per_directory == 10


def case_legacy_shape_and_naming_config_migrates_cleanly():
    """Legacy `shape` and `naming` keys migrate into `opinions` without losing overrides."""
    legacy = {
        "shape": {
            "enabled": True,
            "severity": "error",
            "max_file_lines": 250,
            "public_above_private": True,
            "check_import_cycles": True,
            "allow": {"legacy.py": "grandfathered"},
        },
        "naming": {"enabled": True, "severity": "warning"},
    }
    migrated = migrate_legacy_config_dict(legacy)
    assert "shape" not in migrated and "naming" not in migrated
    assert migrated["opinions"]["lines"]["max_file_lines"] == 250
    assert migrated["opinions"]["order"]["public_above_private"] is True
    assert migrated["opinions"]["organization"]["check_import_cycles"] is True
    assert migrated["opinions"]["naming"]["enabled"] is True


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


def _assert_verb_is_an_action_prefix(verb: str) -> None:
    """A function named `<verb>_...` must not be flagged by `naming-action-prefix`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed(
            root,
            {
                ".sdlc/config.json": json.dumps(
                    {"opinions": {"naming": {"enabled": True}}}
                ),
                "app/work.py": "def %s_report():\n    return 1\n" % verb,
            },
        )
        flagged = [
            f for f in _check(root).findings if f.check == "naming-action-prefix"
        ]
        assert not flagged, "%r is a real verb but was flagged: %s" % (verb, flagged)


def case_naming_accepts_generate_as_an_action_verb():
    _assert_verb_is_an_action_prefix("generate")


def case_naming_accepts_persist_as_an_action_verb():
    _assert_verb_is_an_action_prefix("persist")


def case_naming_accepts_flush_as_an_action_verb():
    _assert_verb_is_an_action_prefix("flush")


def case_naming_accepts_setup_as_an_action_verb():
    _assert_verb_is_an_action_prefix("setup")


def case_naming_accepts_coerce_as_an_action_verb():
    _assert_verb_is_an_action_prefix("coerce")


def case_naming_accepts_wait_as_an_action_verb():
    _assert_verb_is_an_action_prefix("wait")


def case_naming_accepts_import_as_an_action_verb():
    _assert_verb_is_an_action_prefix("import")


def case_naming_still_flags_a_noun_prefix():
    """Widening the verb list must not turn the check off: a noun is still flagged."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed(
            root,
            {
                ".sdlc/config.json": json.dumps(
                    {"opinions": {"naming": {"enabled": True}}}
                ),
                "app/work.py": "def invoice_total():\n    return 1\n",
            },
        )
        flagged = [
            f for f in _check(root).findings if f.check == "naming-action-prefix"
        ]
        assert flagged, "a noun-first function name was not flagged"


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
