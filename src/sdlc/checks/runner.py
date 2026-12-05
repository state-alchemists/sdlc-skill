"""Unified deterministic check runner combining all SDLC, shape, naming, and project gates."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-002, CLI:REQ-003, CLI:REQ-004, CLI:REQ-005, CLI:REQ-006, CLI:NFR-001, TOOL:REQ-001, TOOL:REQ-002

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

from sdlc.checks.comments import check_over_commenting
from sdlc.checks.excuses import check_excuse_comments
from sdlc.checks.finding import CheckReport, CommandGateResult
from sdlc.checks.layers import check_architecture_layers
from sdlc.checks.naming import check_naming_conventions
from sdlc.checks.order import check_declaration_order
from sdlc.checks.ratchet import apply_ratchet
from sdlc.checks.rules_audit import check_rules_enforcement
from sdlc.checks.shape import (
    check_code_shape,
    check_declared_layouts,
    collect_project_files,
)
from sdlc.artifacts.symbols import ParsedFileSymbols, parse_file_symbols
from sdlc.checks.traceability import run_traceability_check
from sdlc.config.loader import CONFIG_RELATIVE_PATH, load_engine_config
from sdlc.config.tooling import describe_lint_advice, describe_missing_program, get_tooling_recommendations


def run_checks(
    root: Path,
    only_feature: Optional[str] = None,
    with_tests: bool = False,
    with_map_checkers: bool = True,
    apply_ratchet_baseline: bool = True,
) -> CheckReport:
    """Execute all deterministic gates over `root` and return a unified CheckReport."""
    report = CheckReport()
    engine_config, config_errors = load_engine_config(root)
    for message in config_errors:
        report.add_error("config", message, CONFIG_RELATIVE_PATH)
    context = run_traceability_check(
        root, report, only_feature=only_feature, raw_config=engine_config.raw
    )
    scanned = collect_project_files(root, context)
    source_files = [rel for rel, role in scanned if role == "source"]
    symbols_by_path = _parse_source_symbols(root, source_files, engine_config)
    check_code_shape(
        root, engine_config, context, scanned, symbols_by_path, report, only_feature=only_feature
    )
    check_declared_layouts(
        root, engine_config, context, report, only_feature=only_feature
    )
    check_declaration_order(engine_config, source_files, symbols_by_path, report)
    check_naming_conventions(root, engine_config, source_files, symbols_by_path, report)
    check_over_commenting(root, engine_config, source_files, report)
    check_excuse_comments(root, engine_config, source_files, report)
    check_architecture_layers(
        root, engine_config, context, source_files, symbols_by_path, report, only_feature=only_feature
    )
    if only_feature is None:
        check_rules_enforcement(root, report)
        _report_lint_advice(root, engine_config.commands, report)
    if apply_ratchet_baseline and only_feature is None:
        apply_ratchet(root, report)
    if with_map_checkers:
        _run_map_checkers_if_present(root, report)
    if with_tests:
        _run_configured_command_gates(root, engine_config.commands, report)
    return report


def run_shell_gate(root: Path, name: str, command: str) -> CommandGateResult:
    """Run one configured shell command in `root` and capture its exit code and output."""
    completed = subprocess.run(
        command,
        cwd=str(root),
        shell=True,
        capture_output=True,
        text=True,
    )
    output = (completed.stdout + completed.stderr).strip()
    return CommandGateResult(
        name=name,
        command=command,
        exit_code=completed.returncode,
        output=output,
    )


def _parse_source_symbols(
    root: Path, source_files: List[str], engine_config: object
) -> Dict[str, ParsedFileSymbols]:
    shape = getattr(engine_config, "shape")
    naming = getattr(engine_config, "naming")
    needs_symbols = (
        naming.enabled
        or shape.max_function_lines is not None
        or shape.public_above_private
        or shape.caller_above_callee
        or shape.enforce_layout_dependencies
        or shape.check_import_cycles
    )
    if not needs_symbols:
        return {}
    return {rel: parse_file_symbols(root / rel) for rel in source_files}


def _run_map_checkers_if_present(root: Path, report: CheckReport) -> None:
    map_json = root / "map.json"
    runner_script = root / "scripts" / "run_checkers.py"
    if not (map_json.is_file() and runner_script.is_file()):
        return
    for name, extra_args in (
        ("map-checkers", ()),
        ("map-checkers-self-test", ("--self-test",)),
    ):
        cmd_parts = [sys.executable, str(runner_script)] + list(extra_args)
        completed = subprocess.run(
            cmd_parts,
            cwd=str(root),
            capture_output=True,
            text=True,
        )
        output = (completed.stdout + completed.stderr).strip()
        gate = CommandGateResult(
            name=name,
            command=" ".join(["python3", "scripts/run_checkers.py"] + list(extra_args)),
            exit_code=completed.returncode,
            output=output,
        )
        report.add_command_gate(gate)
        if not gate.is_passing():
            report.add_error(name, "%s exited %d." % (gate.command, gate.exit_code), "map.json")


def _run_configured_command_gates(
    root: Path, commands: object, report: CheckReport
) -> None:
    for attr_name, label in (
        ("test", "tests"),
        ("lint", "lint"),
        ("runtime_verify", "runtime-verify"),
    ):
        cmd = getattr(commands, attr_name, "")
        if not cmd:
            continue
        missing = describe_missing_program(cmd)
        if missing is not None:
            report.add_error("tool-missing", missing, label)
            continue
        gate = run_shell_gate(root, label, cmd)
        report.add_command_gate(gate)
        if not gate.is_passing():
            report.add_error(label, "Command '%s' exited %d." % (cmd, gate.exit_code))


def _report_lint_advice(root: Path, commands: object, report: CheckReport) -> None:
    """Name the linter a detected stack expects when nothing is wired for it."""
    if getattr(commands, "lint", ""):
        return
    for recommendation in get_tooling_recommendations(root):
        report.add_info("tooling", describe_lint_advice(recommendation), CONFIG_RELATIVE_PATH)
