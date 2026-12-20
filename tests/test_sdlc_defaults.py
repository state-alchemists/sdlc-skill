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
from sdlc.config.presets import VALID_PRESETS, build_preset_opinions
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


def _write_lines(root: Path, relative: str, count: int) -> None:
    """Write a markdown file of exactly `count` lines."""
    _seed(root, {relative: "".join("line %d\n" % n for n in range(count))})


def _get_doc_length_findings(root: Path) -> dict:
    """Return {location: finding} for every `doc-length` finding of a check run."""
    report = _check(root)
    return {f.location: f for f in report.findings if f.check == "doc-length"}


def case_a_450_line_spec_passes_and_a_longer_one_warns():
    """A spec carries its test plan, so it gets 450 lines; a steering document keeps 250."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_lines(root, ".sdlc/specs/long/spec.md", 300)
        _write_lines(root, ".sdlc/specs/huge/spec.md", 460)
        _write_lines(root, ".sdlc/docs/product.md", 260)
        found = _get_doc_length_findings(root)
        assert ".sdlc/specs/long/spec.md" not in found, "a 300-line spec was flagged"
        assert "limit 450" in found[".sdlc/specs/huge/spec.md"].message, found
        assert "limit 250" in found[".sdlc/docs/product.md"].message, found


def case_max_spec_lines_is_configurable_migrated_and_validated():
    """`max_spec_lines` is a real option: tunable, migrated from legacy `shape`, checked."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed(
            root,
            {
                ".sdlc/config.json": json.dumps(
                    {"opinions": {"lines": {"max_spec_lines": 100}}}
                )
            },
        )
        _write_lines(root, ".sdlc/specs/mid/spec.md", 120)
        found = _get_doc_length_findings(root)
        assert "limit 100" in found[".sdlc/specs/mid/spec.md"].message, found

    config, errors = load_engine_config(Path(tempfile.mkdtemp()))
    assert not errors, errors
    assert config.opinions.lines.max_spec_lines == 450
    assert config.opinions.lines.max_document_lines == 250
    assert ASSET_CONFIG["opinions"]["lines"]["max_spec_lines"] == 450
    migrated = migrate_legacy_config_dict({"shape": {"max_spec_lines": 600}})
    assert migrated["opinions"]["lines"]["max_spec_lines"] == 600, migrated

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed(
            root,
            {
                ".sdlc/config.json": json.dumps(
                    {"opinions": {"lines": {"max_spec_lines": "many"}}}
                )
            },
        )
        _, errors = load_engine_config(root)
        assert any("max_spec_lines" in message for message in errors), errors


def case_every_preset_writes_the_spec_limit():
    """`sdlc config init` writes the limit, so a fresh project is told about it."""
    for preset in VALID_PRESETS:
        lines = build_preset_opinions(preset)["lines"]
        assert lines["max_spec_lines"] == 450, (preset, lines)
        assert lines["max_document_lines"] == 250, (preset, lines)


def _check_with_opinion(root: Path, group: str, options: dict, files: dict):
    """Run the gate over `files` with `opinions.<group>` set to `options`."""
    _seed(
        root, {**files, ".sdlc/config.json": json.dumps({"opinions": {group: options}})}
    )
    return _check(root)


def case_info_severity_is_reported_and_never_fails_strict():
    """`info` is reported but cannot fail `--strict`; `warning` still exits 1."""
    cases = (
        (
            "naming",
            {"enabled": True},
            {"app/w.py": "def invoice_total():\n    return 1\n"},
        ),
        ("lines", {"max_file_lines": 3}, {"app/w.py": "a = 1\nb = 2\nc = 3\nd = 4\n"}),
        (
            "order",
            {"enabled": True, "public_above_private": True},
            {
                "app/w.py": "def _help():\n    return 1\n\n\ndef run():\n    return _help()\n"
            },
        ),
    )
    for group, options, files in cases:
        with tempfile.TemporaryDirectory() as tmp:
            info = _check_with_opinion(
                Path(tmp), group, {**options, "severity": "info"}, files
            )
            reported = [
                f
                for f in info.findings
                if f.check.startswith(("naming", "file-length", "decl-order"))
            ]
            assert reported, "%s: an info finding was not reported at all" % group
            assert all(f.severity == "INFO" for f in reported), (group, reported)
            assert info.get_exit_code(strict=True) == EXIT_CLEAN, (group, info.findings)
        with tempfile.TemporaryDirectory() as tmp:
            warned = _check_with_opinion(
                Path(tmp), group, {**options, "severity": "warning"}, files
            )
            assert warned.get_exit_code(strict=True) == EXIT_WARNINGS, (
                group,
                warned.findings,
            )


def case_an_unknown_severity_names_the_three_allowed_values():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed(
            root,
            {
                ".sdlc/config.json": json.dumps(
                    {"opinions": {"naming": {"severity": "loud"}}}
                )
            },
        )
        _, errors = load_engine_config(root)
        assert any(
            "opinions.naming.severity" in e and "info" in e for e in errors
        ), errors


def case_standard_preset_makes_naming_advisory_and_strict_keeps_errors():
    """Naming is where the false positives are: advisory by default, opt in to enforce."""
    assert build_preset_opinions("standard")["naming"]["severity"] == "info"
    assert build_preset_opinions("strict")["naming"]["severity"] == "error"
    assert build_preset_opinions("minimal")["naming"]["severity"] == "warning"
    assert ASSET_CONFIG["opinions"]["naming"]["severity"] == "info"
    assert ASSET_CONFIG["opinions"]["lines"]["severity"] == "warning"


def case_a_project_config_keeps_its_own_naming_severity():
    """Existing configs are project-owned: a declared `warning` stays `warning`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed(
            root,
            {
                ".sdlc/config.json": json.dumps(
                    {"opinions": {"naming": {"severity": "warning"}}}
                )
            },
        )
        config, errors = load_engine_config(root)
        assert not errors, errors
        assert config.opinions.naming.severity == "warning"


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
