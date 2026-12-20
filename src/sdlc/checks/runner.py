"""Unified deterministic check runner combining all SDLC, opinion, and project gates."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-002, CLI:REQ-003, CLI:REQ-004, CLI:REQ-005, CLI:REQ-006, CLI:NFR-001, TOOL:REQ-001, TOOL:REQ-002, TOOL:REQ-003

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from sdlc.artifacts.symbols import ParsedFileSymbols, parse_file_symbols
from sdlc.checks.comments import check_excuse_comments, check_over_commenting
from sdlc.checks.external import run_external_gates
from sdlc.checks.finding import CheckReport, CommandGateResult
from sdlc.checks.glossary import check_glossary_names
from sdlc.checks.layers import build_internal_import_graph, check_architecture_layers
from sdlc.checks.naming import check_naming_conventions
from sdlc.checks.opinions import check_complexity_limits, check_organization_proximity
from sdlc.checks.order import check_declaration_order
from sdlc.checks.ratchet import apply_ratchet
from sdlc.checks.rules_audit import check_rules_enforcement
from sdlc.checks.shape import (
    check_code_shape,
    check_declared_layouts,
    collect_project_files,
    filter_scanned_files,
    resolve_changed_files,
)
from sdlc.checks.traceability import run_traceability_check
from sdlc.config.loader import CONFIG_RELATIVE_PATH, load_engine_config
from sdlc.config.tooling import (
    describe_ast_backend_advice,
    describe_lint_advice,
    describe_missing_program,
    get_test_command_example,
    get_tooling_recommendations,
)

MAP_CONFIG_RELATIVE_PATH = ".sdlc/map/map.json"
MAP_RUNNER_RELATIVE_PATH = ".sdlc/map/scripts/run_checkers.py"
MAP_COMMANDS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("map-checkers", ()),
    ("map-checkers-self-test", ("--self-test",)),
)


def run_checks(
    root: Path,
    only_feature: Optional[str] = None,
    with_tests: bool = False,
    with_map_checkers: bool = True,
    apply_ratchet_baseline: bool = True,
    with_external_gates: bool = True,
    diff_ref: Optional[str] = None,
    only_paths: Optional[Sequence[str]] = None,
) -> CheckReport:
    """Execute all deterministic gates over `root` and return a unified CheckReport."""
    report = CheckReport()
    engine_config = _load_and_report_config(root, report)
    changed_files, scope_failed = _resolve_diff_scope(root, diff_ref, report)
    if scope_failed:
        return report
    is_scoped = diff_ref is not None or bool(only_paths)
    context = run_traceability_check(
        root, report, only_feature=only_feature, raw_config=engine_config.raw
    )
    all_scanned = collect_project_files(root, context)
    scanned, scope_set = _apply_file_scope(all_scanned, changed_files, only_paths)
    symbols_by_path = _parse_source_symbols(root, scanned, all_scanned, engine_config)
    _run_opinion_gates(
        root,
        engine_config,
        context,
        scanned,
        all_scanned,
        symbols_by_path,
        report,
        only_feature,
        is_scoped,
        scope_set,
    )
    _run_post_gates(
        root,
        engine_config,
        context,
        symbols_by_path,
        report,
        only_feature,
        is_scoped,
        scope_set,
        with_external_gates,
        apply_ratchet_baseline,
        with_map_checkers,
        with_tests,
    )
    return report


def run_shell_gate(root: Path, name: str, command: str) -> CommandGateResult:
    """Run one configured shell command in `root` and capture its exit code and output."""
    completed = subprocess.run(
        command, cwd=str(root), shell=True, capture_output=True, text=True
    )
    return CommandGateResult(
        name=name,
        command=command,
        exit_code=completed.returncode,
        output=(completed.stdout + completed.stderr).strip(),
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
    for name, extra in MAP_COMMANDS:
        cmd = " ".join(["python3", MAP_RUNNER_RELATIVE_PATH] + list(extra))
        completed = subprocess.run(
            [sys.executable, str(runner)] + list(extra),
            cwd=str(root),
            capture_output=True,
            text=True,
        )
        gates.append(
            CommandGateResult(
                name=name,
                command=cmd,
                exit_code=completed.returncode,
                output=(completed.stdout + completed.stderr).strip(),
            )
        )
    return gates


def _run_opinion_gates(
    root: Path,
    engine_config: object,
    context: object,
    scanned: List[Tuple[str, str]],
    all_scanned: List[Tuple[str, str]],
    symbols_by_path: Dict[str, ParsedFileSymbols],
    report: CheckReport,
    only_feature: Optional[str],
    is_scoped: bool,
    scope_set: Optional[Set[str]],
) -> None:
    source_files = [rel for rel, role in scanned if role == "source"]
    all_sources = [rel for rel, role in all_scanned if role == "source"]
    check_code_shape(
        root,
        engine_config,
        context,
        scanned,
        symbols_by_path,
        report,
        only_feature=only_feature,
        skip_documents=is_scoped,
    )
    if not is_scoped:
        check_declared_layouts(
            root, engine_config, context, report, only_feature=only_feature
        )
    check_declaration_order(engine_config, source_files, symbols_by_path, report)
    check_naming_conventions(root, engine_config, source_files, symbols_by_path, report)
    check_glossary_names(root, engine_config, source_files, symbols_by_path, report)
    check_over_commenting(root, engine_config, source_files, report)
    check_excuse_comments(root, engine_config, source_files, report)
    check_complexity_limits(engine_config, source_files, symbols_by_path, report)
    check_architecture_layers(
        root,
        engine_config,
        context,
        all_sources,
        symbols_by_path,
        report,
        only_feature=only_feature,
        scope_files=scope_set,
    )
    org = getattr(engine_config, "opinions").organization
    graph = (
        build_internal_import_graph(all_sources, symbols_by_path)
        if org.enabled and org.check_import_proximity
        else {}
    )
    check_organization_proximity(
        root, engine_config, all_scanned, graph, scope_set, report
    )


def _run_post_gates(
    root: Path,
    engine_config: object,
    context: object,
    symbols_by_path: Dict[str, ParsedFileSymbols],
    report: CheckReport,
    only_feature: Optional[str],
    is_scoped: bool,
    scope_set: Optional[Set[str]],
    with_external_gates: bool,
    apply_ratchet_baseline: bool,
    with_map_checkers: bool,
    with_tests: bool,
) -> None:
    if only_feature is None and not is_scoped:
        check_rules_enforcement(root, report)
        _report_lint_advice(root, getattr(engine_config, "commands"), report)
        _report_ast_backend_advice(symbols_by_path, report)
    if with_external_gates:
        run_external_gates(root, engine_config, context, report, scope_files=scope_set)
    if apply_ratchet_baseline and not is_scoped:
        partial = frozenset({"spec-size", "doc-length"}) if only_feature else None
        apply_ratchet(
            root,
            report,
            partial_checks=partial,
            tight=getattr(engine_config, "ratchet").tight,
        )
    if with_map_checkers and not is_scoped:
        _run_map_checkers_if_present(root, report)
    if with_tests:
        _run_configured_command_gates(root, getattr(engine_config, "commands"), report)


def _resolve_diff_scope(
    root: Path, diff_ref: Optional[str], report: CheckReport
) -> Tuple[Optional[Set[str]], bool]:
    if diff_ref is None:
        return None, False
    changed_files, scope_error = resolve_changed_files(root, diff_ref)
    if scope_error is not None:
        report.add_error(
            "diff-scope",
            scope_error,
            "",
            "pass a ref that exists, for example `sdlc check --diff HEAD`, or "
            "drop --diff",
        )
        return None, True
    return changed_files, False


def _apply_file_scope(
    all_scanned: List[Tuple[str, str]],
    changed_files: Optional[Set[str]],
    only_paths: Optional[Sequence[str]],
) -> Tuple[List[Tuple[str, str]], Optional[Set[str]]]:
    if changed_files is None and not only_paths:
        return all_scanned, None
    scoped = filter_scanned_files(
        all_scanned, changed_files=changed_files, path_globs=only_paths
    )
    return scoped, {rel for rel, _ in scoped}


def _load_and_report_config(root: Path, report: CheckReport) -> object:
    engine_config, config_errors = load_engine_config(root)
    for message in config_errors:
        report.add_error("config", message, CONFIG_RELATIVE_PATH)
    _report_config_status(root, engine_config, report)
    return engine_config


def _report_config_status(
    root: Path, engine_config: object, report: CheckReport
) -> None:
    if not (root / CONFIG_RELATIVE_PATH).exists():
        report.add_info(
            "no-config",
            "No .sdlc/config.json; the shipped defaults applied, so no finding here is ratified by this project.",
            CONFIG_RELATIVE_PATH,
        )
    elif getattr(engine_config, "is_legacy_schema", False):
        report.add_info(
            "config-legacy",
            "Legacy `shape`/`naming` config detected; run `sdlc config migrate` to upgrade to `opinions`.",
            CONFIG_RELATIVE_PATH,
        )


def _parse_source_symbols(
    root: Path,
    scanned: List[Tuple[str, str]],
    all_scanned: List[Tuple[str, str]],
    engine_config: object,
) -> Dict[str, ParsedFileSymbols]:
    opinions = getattr(engine_config, "opinions")
    full = _needs_full_graph(engine_config)
    needs = (
        opinions.naming.enabled
        or (opinions.lines.enabled and opinions.lines.max_function_lines is not None)
        or opinions.order.enabled
        or opinions.complexity.enabled
        or full
    )
    if not needs:
        return {}
    targets = [
        rel for rel, role in (all_scanned if full else scanned) if role == "source"
    ]
    scope_nested = opinions.complexity.scope_nested_functions
    return {
        rel: parse_file_symbols(root / rel, scope_nested=scope_nested)
        for rel in targets
    }


def _needs_full_graph(engine_config: object) -> bool:
    org = getattr(engine_config, "opinions").organization
    return org.enabled and (
        org.check_import_cycles
        or org.enforce_layout_dependencies
        or org.check_import_proximity
        or bool(org.layers)
    )


def _run_map_checkers_if_present(root: Path, report: CheckReport) -> None:
    for gate in run_map_checkers(root):
        report.add_command_gate(gate)
        if not gate.is_passing():
            report.add_error(
                gate.name,
                "%s exited %d." % (gate.command, gate.exit_code),
                ".sdlc/map/",
                "run `%s` and fix what it prints" % gate.command,
            )


def _run_configured_command_gates(
    root: Path, commands: object, report: CheckReport
) -> None:
    if not getattr(commands, "test", ""):
        report.add_warning(
            "tests-missing",
            "No commands.test configured; `--with-tests` ran no tests.",
            CONFIG_RELATIVE_PATH,
            'set commands.test in .sdlc/config.json, for example "%s"'
            % get_test_command_example(root),
        )
    for attr, label in (
        ("test", "tests"),
        ("lint", "lint"),
        ("typecheck", "typecheck"),
        ("format_check", "format-check"),
        ("runtime_verify", "runtime-verify"),
    ):
        cmd = getattr(commands, attr, "")
        if not cmd:
            continue
        missing = describe_missing_program(cmd, root)
        if missing is not None:
            report.add_error(
                "tool-missing",
                missing,
                label,
                "install the program the message names, or point commands.%s in "
                ".sdlc/config.json at one that runs here" % attr,
            )
            continue
        gate = run_shell_gate(root, label, cmd)
        report.add_command_gate(gate)
        if not gate.is_passing():
            report.add_error(
                label,
                "Command '%s' exited %d." % (cmd, gate.exit_code),
                "",
                "run `%s` and fix the failures it prints" % cmd,
            )


def _report_lint_advice(root: Path, commands: object, report: CheckReport) -> None:
    if getattr(commands, "lint", ""):
        return
    for rec in get_tooling_recommendations(root):
        report.add_info("tooling", describe_lint_advice(rec), CONFIG_RELATIVE_PATH)


def _report_ast_backend_advice(
    symbols_by_path: Dict[str, ParsedFileSymbols], report: CheckReport
) -> None:
    langs = sorted(
        {
            p.language
            for p in symbols_by_path.values()
            if p.parser_backend == "heuristic"
            and p.language not in ("python", "other", "unknown")
        }
    )
    if langs:
        report.add_info(
            "ast-backend", describe_ast_backend_advice(langs), CONFIG_RELATIVE_PATH
        )
