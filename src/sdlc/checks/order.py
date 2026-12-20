"""Multi-language declaration-order GATE: public above private & caller above callee."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003, CLI:NFR-001

from __future__ import annotations

import collections
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sdlc.checks.finding import CheckReport, ERROR, INFO, get_finding_severity
from sdlc.checks.shape import find_shape_exemption
from sdlc.artifacts.symbols import FunctionSymbol, ParsedFileSymbols, parse_file_symbols
from sdlc.config.schema import EngineConfig


def check_declaration_order(
    engine_config: EngineConfig,
    source_files: List[str],
    symbols_by_path: Dict[str, ParsedFileSymbols],
    report: CheckReport,
) -> None:
    """Enforce public-above-private and optional caller-above-callee across languages."""
    order = engine_config.opinions.order
    if not order.enabled or not (
        order.public_above_private or order.caller_above_callee
    ):
        return
    severity = get_finding_severity(order.severity)
    for rel in source_files:
        parsed = symbols_by_path.get(rel)
        if parsed is None or not parsed.functions:
            continue
        violations = find_order_violations(
            parsed,
            check_visibility=order.public_above_private,
            check_call_order=order.caller_above_callee,
        )
        if not violations:
            continue
        reason = find_shape_exemption(rel, order.allow)
        if reason is not None:
            report.add_info(
                "shape-exempt",
                "decl-order suppressed (%d hit(s)): %s" % (len(violations), reason),
                rel,
            )
            continue
        for line_number, message in violations:
            _emit(
                report,
                severity,
                "decl-order",
                message,
                "%s:%d" % (rel, line_number),
                "move the function so its caller sits above it and public functions "
                'sit above private ones, or add "%s" to opinions.order.allow in '
                ".sdlc/config.json with the reason" % rel,
            )


def find_file_order_violations(
    file_path: Path,
    check_visibility: bool = True,
    check_call_order: bool = False,
) -> List[Tuple[int, str]]:
    """Convenience helper parsing one file and returning `(line_number, message)` hits."""
    return find_order_violations(
        parse_file_symbols(file_path),
        check_visibility=check_visibility,
        check_call_order=check_call_order,
    )


def find_order_violations(
    parsed: ParsedFileSymbols,
    check_visibility: bool = True,
    check_call_order: bool = False,
) -> List[Tuple[int, str]]:
    """Return `(line_number, message)` violations for one parsed file."""
    violations: List[Tuple[int, str]] = []
    groups = _group_symbols_by_scope(parsed.functions)
    if check_visibility:
        for owner, items in groups.items():
            _check_scope_visibility(owner, items, violations)
    if check_call_order and "" in groups:
        _check_caller_above_callee(groups[""], violations)
    return violations


def _group_symbols_by_scope(
    functions: List[FunctionSymbol],
) -> Dict[str, List[FunctionSymbol]]:
    groups: Dict[str, List[FunctionSymbol]] = collections.defaultdict(list)
    for symbol in functions:
        if _is_dunder(symbol.name):
            continue
        groups[symbol.owner].append(symbol)
    return groups


def _check_scope_visibility(
    owner: str,
    items: List[FunctionSymbol],
    violations: List[Tuple[int, str]],
) -> None:
    first_private: Optional[FunctionSymbol] = None
    for item in items:
        if not item.is_public:
            if first_private is None:
                first_private = item
        elif first_private is not None:
            label = "%s.%s" % (owner, item.name) if owner else item.name
            violations.append(
                (
                    item.start_line,
                    "Public %s '%s' appears after private helper '%s' (line %d)."
                    % (item.kind, label, first_private.name, first_private.start_line),
                )
            )


def _check_caller_above_callee(
    top_level: List[FunctionSymbol], violations: List[Tuple[int, str]]
) -> None:
    by_name = {item.name: item for item in top_level}
    for caller in top_level:
        for callee_name in caller.calls:
            if callee_name == caller.name or callee_name not in by_name:
                continue
            callee = by_name[callee_name]
            # Mutual recursion is symmetric; skip if callee also calls caller.
            if caller.name in callee.calls:
                continue
            # Only flag private helpers placed above their caller, or public helpers above `main`.
            if callee.start_line < caller.start_line and (
                not callee.is_public or caller.name == "main"
            ):
                violations.append(
                    (
                        caller.start_line,
                        "Caller '%s' appears below helper '%s' (line %d); place callers above helpers."
                        % (caller.name, callee.name, callee.start_line),
                    )
                )
                break


def _is_dunder(name: str) -> bool:
    return name.startswith("__") and name.endswith("__") and len(name) > 4


def _emit(
    report: CheckReport,
    severity: str,
    check: str,
    message: str,
    location: str,
    fix: str = "",
) -> None:
    if severity == ERROR:
        report.add_error(check, message, location, fix)
    elif severity == INFO:
        report.add_info(check, message, location, fix)
    else:
        report.add_warning(check, message, location, fix)
