"""Unified deterministic check runner combining all SDLC, shape, naming, and project gates."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-002, CLI:REQ-003, CLI:REQ-004, CLI:REQ-005, CLI:REQ-006, CLI:NFR-001, TOOL:REQ-001, TOOL:REQ-002, TOOL:REQ-003

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

from sdlc.checks.comments import check_excuse_comments, check_over_commenting
from sdlc.checks.external import run_external_gates
from sdlc.checks.finding import CheckReport, CommandGateResult
from sdlc.checks.glossary import check_glossary_names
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
from sdlc.config.tooling import (
    describe_ast_backend_advice,
    describe_lint_advice,
    describe_missing_program,
    get_tooling_recommendations,
)


def run_checks(
    root: Path,
    only_feature: Optional[str] = None,
    with_tests: bool = False,
    with_map_checkers: bool = True,
    apply_ratchet_baseline: bool = True,
    with_external_gates: bool = True,
) -> CheckReport:
    """Execute all deterministic gates over `root` and return a unified CheckReport."""
    report = CheckReport()
    engine_config, config_errors = load_engine_config(root)
    for message in config_errors:
        report.add_error("config", message, CONFIG_RELATIVE_PATH)
    _report_missing_config(root, report)
    context = run_traceability_check(
        root, report, only_feature=only_feature, raw_config=engine_config.raw
    )
    scanned = collect_project_files(root, context)
    source_files = [rel for rel, role in scanned if role == "source"]
    symbols_by_path = _parse_source_symbols(root, source_files, engine_config)
    check_code_shape(
        root,
        engine_config,
        context,
        scanned,
        symbols_by_path,
        report,
        only_feature=only_feature,
    )
    check_declared_layouts(
        root, engine_config, context, report, only_feature=only_feature
    )
    check_declaration_order(engine_config, source_files, symbols_by_path, report)
    check_naming_conventions(root, engine_config, source_files, symbols_by_path, report)
    check_glossary_names(root, engine_config, source_files, symbols_by_path, report)
    check_over_commenting(root, engine_config, source_files, report)
    check_excuse_comments(root, engine_config, source_files, report)
    check_architecture_layers(
        root,
        engine_config,
        context,
        source_files,
        symbols_by_path,
        report,
        only_feature=only_feature,
    )
    if only_feature is None:
        check_rules_enforcement(root, report)
        _report_lint_advice(root, engine_config.commands, report)
        _report_ast_backend_advice(symbols_by_path, report)
    if with_external_gates:
        run_external_gates(root, engine_config, context, report)
    if apply_ratchet_baseline:
        partial_checks = (
            frozenset({"spec-size", "doc-length"}) if only_feature is not None else None
        )
        apply_ratchet(root, report, partial_checks=partial_checks)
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


MAP_CONFIG_RELATIVE_PATH = ".sdlc/map/map.json"
MAP_RUNNER_RELATIVE_PATH = ".sdlc/map/scripts/run_checkers.py"
MAP_COMMANDS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("map-checkers", ()),
    ("map-checkers-self-test", ("--self-test",)),
)


def has_installed_map(root: Path) -> bool:
    """Whether the project carries an installed map bundle."""
    return (Path(root) / MAP_CONFIG_RELATIVE_PATH).is_file() and (
        Path(root) / MAP_RUNNER_RELATIVE_PATH
    ).is_file()


def run_map_checkers(root: Path) -> List[CommandGateResult]:
    """Run the map runner and its self-test; return one gate per command."""
    root = Path(root)
    if not has_installed_map(root):
        return []
    runner = root / MAP_RUNNER_RELATIVE_PATH
    gates: List[CommandGateResult] = []
    for name, extra_arguments in MAP_COMMANDS:
        command = " ".join(
            ["python3", MAP_RUNNER_RELATIVE_PATH] + list(extra_arguments)
        )
        completed = subprocess.run(
            [sys.executable, str(runner)] + list(extra_arguments),
            cwd=str(root),
            capture_output=True,
            text=True,
        )
        gates.append(
            CommandGateResult(
                name=name,
                command=command,
                exit_code=completed.returncode,
                output=(completed.stdout + completed.stderr).strip(),
            )
        )
    return gates


def _report_missing_config(root: Path, report: CheckReport) -> None:
    """Say that the defaults ran, so `exit 0` is not mistaken for a verdict on this project."""
    if not (root / CONFIG_RELATIVE_PATH).exists():
        report.add_info(
            "no-config",
            "No .sdlc/config.json; the shipped defaults applied, so no finding here is ratified by this project.",
            CONFIG_RELATIVE_PATH,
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
    for gate in run_map_checkers(root):
        report.add_command_gate(gate)
        if not gate.is_passing():
            report.add_error(
                gate.name,
                "%s exited %d." % (gate.command, gate.exit_code),
                ".sdlc/map/",
            )


def _run_configured_command_gates(
    root: Path, commands: object, report: CheckReport
) -> None:
    if not getattr(commands, "test", ""):
        report.add_warning(
            "tests-missing",
            "No commands.test configured; `--with-tests` ran no tests.",
            CONFIG_RELATIVE_PATH,
        )
    for attr_name, label in (
        ("test", "tests"),
        ("lint", "lint"),
        ("runtime_verify", "runtime-verify"),
    ):
        cmd = getattr(commands, attr_name, "")
        if not cmd:
            continue
        missing = describe_missing_program(cmd, root)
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
        report.add_info(
            "tooling", describe_lint_advice(recommendation), CONFIG_RELATIVE_PATH
        )


def _report_ast_backend_advice(
    symbols_by_path: Dict[str, ParsedFileSymbols], report: CheckReport
) -> None:
    """Recommend `zrb-sdlc-skill[ast]` once when non-Python files fall back to heuristics."""
    heuristic_languages = sorted(
        {
            parsed.language
            for parsed in symbols_by_path.values()
            if parsed.parser_backend == "heuristic"
            and parsed.language not in ("python", "other", "unknown")
        }
    )
    if heuristic_languages:
        report.add_info(
            "ast-backend",
            describe_ast_backend_advice(heuristic_languages),
            CONFIG_RELATIVE_PATH,
        )
