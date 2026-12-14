"""Built-in complexity opinion gate: cyclomatic, cognitive, nesting, and parameters."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from __future__ import annotations

from typing import Dict, List

from sdlc.artifacts.symbols import FunctionSymbol, ParsedFileSymbols
from sdlc.checks.finding import CheckReport, ERROR, WARNING
from sdlc.checks.shape.exempt import find_shape_exemption
from sdlc.checks.shape.report import emit
from sdlc.config.schema import ComplexityOpinionConfig, EngineConfig


def check_complexity_limits(
    engine_config: EngineConfig,
    source_files: List[str],
    symbols_by_path: Dict[str, ParsedFileSymbols],
    report: CheckReport,
) -> None:
    """Enforce configurable complexity, nesting, parameter, and bool-param thresholds."""
    cfg = engine_config.opinions.complexity
    if not cfg.enabled:
        return
    severity = ERROR if cfg.severity == "error" else WARNING
    for relative in source_files:
        parsed = symbols_by_path.get(relative)
        if parsed is None or not parsed.functions:
            continue
        reason = find_shape_exemption(relative, cfg.allow)
        if reason is not None:
            report.add_info(
                "shape-exempt", "complexity suppressed: %s" % reason, relative
            )
            continue
        for symbol in parsed.functions:
            _check_symbol_complexity(relative, symbol, cfg, severity, report)


def _check_symbol_complexity(
    relative: str,
    symbol: FunctionSymbol,
    cfg: ComplexityOpinionConfig,
    severity: str,
    report: CheckReport,
) -> None:
    label = "%s.%s" % (symbol.owner, symbol.name) if symbol.owner else symbol.name
    location = "%s:%d" % (relative, symbol.start_line)
    _check_branch_complexity(label, location, symbol, cfg, severity, report)
    _check_parameter_complexity(label, location, symbol, cfg, severity, report)


def _check_branch_complexity(
    label: str,
    location: str,
    symbol: FunctionSymbol,
    cfg: ComplexityOpinionConfig,
    severity: str,
    report: CheckReport,
) -> None:
    if cfg.max_cyclomatic is not None and symbol.cyclomatic > cfg.max_cyclomatic:
        emit(
            report,
            severity,
            "complexity-cyclomatic",
            "Function '%s' has cyclomatic complexity %d (limit %d); extract focused helpers."
            % (label, symbol.cyclomatic, cfg.max_cyclomatic),
            location,
        )
    if cfg.max_cognitive is not None and symbol.cognitive > cfg.max_cognitive:
        emit(
            report,
            severity,
            "complexity-cognitive",
            "Function '%s' has cognitive complexity %d (limit %d); flatten branches with guard clauses."
            % (label, symbol.cognitive, cfg.max_cognitive),
            location,
        )
    if cfg.max_nesting_depth is not None and symbol.max_nesting > cfg.max_nesting_depth:
        emit(
            report,
            severity,
            "complexity-nesting",
            "Function '%s' nests %d levels deep (limit %d); invert conditions and return early."
            % (label, symbol.max_nesting, cfg.max_nesting_depth),
            location,
        )


def _check_parameter_complexity(
    label: str,
    location: str,
    symbol: FunctionSymbol,
    cfg: ComplexityOpinionConfig,
    severity: str,
    report: CheckReport,
) -> None:
    if cfg.max_parameters is not None and symbol.param_count > cfg.max_parameters:
        emit(
            report,
            severity,
            "complexity-params",
            "Function '%s' takes %d parameters (limit %d); group related fields into a record."
            % (label, symbol.param_count, cfg.max_parameters),
            location,
        )
    if cfg.forbid_bool_parameters and symbol.bool_param_count > 0:
        emit(
            report,
            severity,
            "complexity-bool-param",
            "Function '%s' takes %d boolean flag parameter(s); prefer two focused functions."
            % (label, symbol.bool_param_count),
            location,
        )
