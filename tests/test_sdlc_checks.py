#!/usr/bin/env python3
"""Unit tests for deterministic shape, declaration order, layout, rules audit, and ratchet checks."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-001, CLI:REQ-002, CLI:REQ-003, CLI:REQ-004, CLI:REQ-005, CLI:REQ-006, CLI:UT-001, CLI:UT-002, CLI:UT-003, CLI:UT-004, CLI:UT-005, CLI:UT-006

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS, EXIT_WARNINGS
from sdlc.checks.order import find_file_order_violations
from sdlc.checks.ratchet import write_ratchet_baseline
from sdlc.checks.runner import run_checks


def case_check_combines_traceability_shape_order_and_map_checkers():
    """Unified `run_checks` surfaces traceability, shape, AST order, and map checker results."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root)
        (root / ".sdlc" / "map").mkdir(parents=True)
        (root / ".sdlc" / "map" / "map.json").write_text(
            '{"checkers": []}\n', encoding="utf-8"
        )
        scripts_dir = root / ".sdlc" / "map" / "scripts"
        scripts_dir.mkdir()
        (scripts_dir / "run_checkers.py").write_text(
            "import sys\nprint('ok')\nsys.exit(0)\n", encoding="utf-8"
        )
        report = run_checks(root)
        assert report.get_exit_code(strict=True) == EXIT_CLEAN, report.findings
        gate_names = {g.name for g in report.command_gates}
        assert "map-checkers" in gate_names
        assert "map-checkers-self-test" in gate_names


def case_shape_checks_flag_length_fanout_requirements_and_honor_allow():
    """Shape checks flag file length, dir fan-out, and spec size, and suppress allowed paths."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(
            root,
            shape_config={
                "max_file_lines": 10,
                "max_files_per_directory": 1,
                "max_requirements_per_file": 1,
                "max_requirements_per_spec": 1,
                "max_document_lines": 10,
                "max_spec_lines": 10,
                "public_above_private": True,
                "allow": {"app/exempt.py": "grandfathered fixture"},
            },
        )
        (root / "app" / "big.py").write_text(
            "# IMPLEMENTS: DEMO:REQ-001\n" + "\n".join("x = %d" % i for i in range(15)),
            encoding="utf-8",
        )
        (root / "app" / "exempt.py").write_text(
            "\n".join("y = %d" % i for i in range(15)), encoding="utf-8"
        )
        report = run_checks(root, with_map_checkers=False)
        checks = {f.check for f in report.findings if f.severity == "WARNING"}
        infos = {f.check for f in report.findings if f.severity == "INFO"}
        assert "file-length" in checks, checks
        assert "dir-fanout" in checks, checks
        assert "doc-length" in checks, checks
        assert "shape-exempt" in infos, infos
        assert report.get_exit_code(strict=True) == EXIT_WARNINGS


def case_python_ast_order_flags_public_after_private_in_module_and_class():
    """Python AST order flags public funcs/methods after `_private` helpers and passes clean files."""
    with tempfile.TemporaryDirectory() as tmp:
        bad_file = Path(tmp) / "bad.py"
        bad_file.write_text(
            "def _helper():\n    return 1\n\n"
            "def public_entry():\n    return _helper()\n\n"
            "class Service:\n"
            "    def __init__(self):\n        pass\n"
            "    def _internal(self):\n        pass\n"
            "    def run(self):\n        return self._internal()\n",
            encoding="utf-8",
        )
        good_file = Path(tmp) / "good.py"
        good_file.write_text(
            "def public_entry():\n    return _helper()\n\n"
            "def _helper():\n    return 1\n\n"
            "class Service:\n"
            "    def __init__(self):\n        pass\n"
            "    def run(self):\n        return self._internal()\n"
            "    def _internal(self):\n        pass\n",
            encoding="utf-8",
        )
        bad_hits = find_file_order_violations(bad_file)
        good_hits = find_file_order_violations(good_file)
        assert len(bad_hits) == 2, bad_hits
        assert any("public_entry" in msg for _, msg in bad_hits)
        assert any("Service.run" in msg for _, msg in bad_hits)
        assert good_hits == [], good_hits


def case_multilanguage_naming_order_comments_and_layers_are_configurable_gates():
    """Go, TypeScript, and Python enforce configurable naming, order, comments, and layers."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(
            root,
            shape_config={
                "enabled": True,
                "severity": "error",
                "max_function_lines": 5,
                "public_above_private": True,
                "caller_above_callee": True,
                "enforce_layout_dependencies": True,
                "check_import_cycles": True,
                "check_restating_comments": True,
            },
            layout_rows=("| `app/` | core | `low/` |\n" "| `low/` | leaf | stdlib |"),
            naming_config={
                "enabled": True,
                "severity": "error",
                "enforce_bool_prefix": True,
                "enforce_action_prefix": True,
                "forbid_context_duplication": True,
            },
        )
        (root / "low").mkdir()
        (root / "low" / "utils.ts").write_text(
            "// Return the value\n"
            "function helperFn(): number {\n  return 1;\n}\n"
            "export function onItmClk(): boolean {\n"
            "  const a = 1;\n  const b = 2;\n  const c = 3;\n  const d = 4;\n  return a + b + c + d > 0;\n"
            "}\n"
            "export class MenuItem {\n"
            "  private hide(): void {}\n"
            "  public handleMenuItemClick(): void {}\n"
            "}\n",
            encoding="utf-8",
        )
        (root / "low" / "worker.go").write_text(
            "package low\n"
            "func helper() int { return 1 }\n"
            "func ValidUser() bool { return true }\n",
            encoding="utf-8",
        )
        (root / "low" / "bad_layer.py").write_text(
            "import app.core\ndef get_item():\n    return 1\n",
            encoding="utf-8",
        )
        report = run_checks(root, with_map_checkers=False)
        error_checks = {f.check for f in report.findings if f.severity == "ERROR"}
        assert "naming-file-stem" in error_checks, error_checks
        assert "naming-contraction" in error_checks, error_checks
        assert "naming-bool-prefix" in error_checks, error_checks
        assert "naming-context-dup" in error_checks, error_checks
        assert "decl-order" in error_checks, error_checks
        assert "function-length" in error_checks, error_checks
        assert "comment-restating" in error_checks, error_checks
        assert "layout-dependency" in error_checks, error_checks
        assert report.get_exit_code(strict=False) == EXIT_ERRORS


def case_layout_check_flags_missing_and_undeclared_paths():
    """Declared Code Layout catches missing paths and tagged source files outside declared paths."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(
            root,
            layout_rows="| `app/` | core | stdlib |\n| `missing_dir/` | absent | stdlib |",
        )
        rogue = root / "rogue"
        rogue.mkdir()
        (rogue / "leak.py").write_text("# IMPLEMENTS: DEMO:REQ-001\n", encoding="utf-8")
        report = run_checks(root, with_map_checkers=False)
        warn_checks = {f.check for f in report.findings if f.severity == "WARNING"}
        assert "layout-missing" in warn_checks, warn_checks
        assert "layout-undeclared" in warn_checks, warn_checks


def case_rules_audit_flags_review_only_rules_and_skips_sentinel():
    """Rules audit emits `rule-prose-only` INFO only for non-sentinel review-only rules."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(root)
        (root / ".sdlc" / "rules.md").write_text(
            "# Rules\n\n"
            "### RULE-001 — Automated\n"
            "| Field | Value |\n|---|---|\n"
            "| Category | Quality Gates |\n"
            "| Statement | Always run pytest. |\n"
            "| Enforcement | CI runs `pytest`. |\n\n"
            "### RULE-002 — Manual\n"
            "| Field | Value |\n|---|---|\n"
            "| Category | Coding Standards |\n"
            "| Statement | Keep names tidy. |\n"
            "| Enforcement | Review checklist. |\n\n"
            "### Override Process — RULE-999\n"
            "| Field | Value |\n|---|---|\n"
            "| Category | Process |\n"
            "| Statement | Log overrides. |\n"
            "| Enforcement | Review. |\n",
            encoding="utf-8",
        )
        report = run_checks(root, with_map_checkers=False)
        prose_hits = [f for f in report.findings if f.check == "rule-prose-only"]
        assert len(prose_hits) == 1, prose_hits
        assert "RULE-002" in prose_hits[0].message
        assert prose_hits[0].severity == "INFO"
        assert report.get_exit_code(strict=True) == EXIT_CLEAN


def case_ratchet_suppresses_baseline_and_errors_on_regression():
    """Ratchet holds baseline warnings silent and exits 2 with `ratchet-regression` on growth."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _seed_minimal_project(
            root,
            shape_config={"max_file_lines": 5, "public_above_private": False},
        )
        (root / "app" / "core.py").write_text(
            "# IMPLEMENTS: DEMO:REQ-001\n" + "\n".join("a = %d" % i for i in range(10)),
            encoding="utf-8",
        )
        baseline_report = run_checks(
            root, apply_ratchet_baseline=False, with_map_checkers=False
        )
        counts = write_ratchet_baseline(root, baseline_report)
        assert counts.get("file-length") == 1, counts

        held_report = run_checks(root, with_map_checkers=False)
        assert (
            held_report.get_exit_code(strict=True) == EXIT_CLEAN
        ), held_report.findings

        (root / "app" / "extra.py").write_text(
            "\n".join("b = %d" % i for i in range(10)), encoding="utf-8"
        )
        regressed = run_checks(root, with_map_checkers=False)
        assert regressed.get_exit_code(strict=True) == EXIT_ERRORS
        assert any(f.check == "ratchet-regression" for f in regressed.findings)


def _seed_minimal_project(
    root: Path,
    shape_config: dict | None = None,
    layout_rows: str = "| `app/` | core logic | stdlib |",
    naming_config: dict | None = None,
    commands_config: dict | None = None,
) -> None:
    (root / ".sdlc" / "specs" / "demo").mkdir(parents=True)
    (root / "app").mkdir(exist_ok=True)
    (root / "tests").mkdir(exist_ok=True)
    config = {"gate": {"enforce_tag_roles": True}}
    if shape_config is not None:
        config["shape"] = shape_config
    if naming_config is not None:
        config["naming"] = naming_config
    if commands_config is not None:
        config["commands"] = commands_config
    (root / ".sdlc" / "config.json").write_text(
        json.dumps(config, indent=2) + "\n", encoding="utf-8"
    )
    (root / ".sdlc" / "specs" / "demo" / "spec.md").write_text(
        "# Feature Spec: Demo\n\n"
        "**Feature Key:** DEMO\n\n"
        "## Requirements\n"
        "- `REQ-001`: The system SHALL respond cleanly.\n\n"
        "## Code Layout\n"
        "| Path | Owns | Depends on |\n"
        "|------|------|------------|\n" + layout_rows + "\n\n"
        "## Test Plan\n"
        "### Unit Tests\n"
        "| ID | Req | Test Name | Input | Expected |\n"
        "|----|-----|-----------|-------|----------|\n"
        "| UT-001 | REQ-001 | test_demo | x | ok |\n",
        encoding="utf-8",
    )
    (root / "app" / "core.py").write_text(
        "# SPEC: .sdlc/specs/demo/spec.md\n# IMPLEMENTS: DEMO:REQ-001\ndef run():\n    return True\n",
        encoding="utf-8",
    )
    (root / "tests" / "test_core.py").write_text(
        "# COVERS: DEMO:REQ-001, DEMO:UT-001\ndef test_demo():\n    assert True\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
